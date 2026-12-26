import asyncio
import logging
import random
import uuid
from datetime import datetime, timedelta, timezone
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from cricket import TEAMS, new_game, next_delivery
from db import db
from hub import hub

logger = logging.getLogger(__name__)

DEMO_ID = "demo"
BALL_INTERVAL = 2.0
LEASE_SECONDS = 10
PUBLIC_PROJECTION = {"_id": 0, "state": 0}


def public_ball(doc: dict) -> dict:
    return {k: v for k, v in doc.items() if k not in PUBLIC_PROJECTION}


async def ensure_demo_match() -> None:
    await db.matches.update_one({"_id": DEMO_ID}, {"$setOnInsert": {
        "title": "India vs Australia", "format": "T20", "overs": 20, "paused": False,
        "teams": [{"code": c, "name": t["name"]} for c, t in TEAMS.items()],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }}, upsert=True)


class Simulator:
    """Single writer for a match: a Mongo lease ensures one running simulator across processes,
    and the unique (match_id, seq) index makes a duplicate seq impossible even if two ever race."""

    def __init__(self, match_id: str = DEMO_ID):
        self.match_id = match_id
        self.owner = uuid.uuid4().hex
        self.rng = random.Random()
        self.lock = asyncio.Lock()
        self.task: asyncio.Task | None = None

    async def acquire_lease(self) -> bool:
        now = datetime.now(timezone.utc)
        try:
            doc = await db.locks.find_one_and_update(
                {"_id": f"sim:{self.match_id}", "$or": [{"owner": self.owner}, {"expires_at": {"$lt": now}}]},
                {"$set": {"owner": self.owner, "expires_at": now + timedelta(seconds=LEASE_SECONDS)}},
                upsert=True, return_document=ReturnDocument.AFTER)
        except DuplicateKeyError:
            return False
        return doc["owner"] == self.owner

    async def release_lease(self) -> None:
        await db.locks.update_one({"_id": f"sim:{self.match_id}", "owner": self.owner},
                                  {"$set": {"expires_at": datetime.now(timezone.utc)}})

    async def step(self) -> dict:
        async with self.lock:
            for _ in range(3):
                last = await db.balls.find_one({"match_id": self.match_id}, sort=[("seq", -1)])
                state = last["state"] if last else new_game(1)
                ball, nxt = next_delivery(state, self.rng)
                doc = {"type": "ball", "seq": (last["seq"] + 1) if last else 1, "match_id": self.match_id,
                       **ball, "ts": datetime.now(timezone.utc).isoformat(), "state": nxt}
                try:
                    await db.balls.insert_one(doc)
                except DuplicateKeyError:
                    continue
                out = public_ball(doc)
                hub.publish(self.match_id, out)
                return out
            raise RuntimeError("could not allocate seq")

    async def paused(self) -> bool:
        m = await db.matches.find_one({"_id": self.match_id}, {"paused": 1})
        return bool(m and m.get("paused"))

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        next_at = loop.time()
        while True:
            try:
                if await self.acquire_lease() and not await self.paused():
                    await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("simulator tick failed")
            next_at = max(next_at + BALL_INTERVAL, loop.time())
            await asyncio.sleep(next_at - loop.time())

    def start(self) -> None:
        if not self.task:
            self.task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        await self.release_lease()


simulator = Simulator()

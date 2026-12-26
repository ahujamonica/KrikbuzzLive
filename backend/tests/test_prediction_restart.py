"""Restart before prediction scoring: an over finishes, the process dies before settlement, and the next
startup must score it exactly once (points never awarded twice). Runs against an isolated test database."""
import asyncio
import os
import random
import uuid
from motor.motor_asyncio import AsyncIOMotorClient
import predictions
import simulator as sim_module
from cricket import new_game, next_delivery

RNG = random.Random(11)


def _balls(match_id: str, rolls: list, state: dict, start_seq: int = 1) -> tuple[list[dict], dict]:
    out = []
    for i, roll in enumerate(rolls):
        b, state = next_delivery(state, RNG, roll=roll)
        out.append({"type": "ball", "seq": start_seq + i, "match_id": match_id, **b, "state": state,
                    "commentary": "x", "commentary_source": "template", "ts": "2026-12-26T00:00:00+00:00"})
    return out, state


def _pred(match_id, user, over, bucket, innings=1):
    return {"match_id": match_id, "user_id": user, "name": user, "game": 1, "innings": innings, "over": over,
            "bucket": bucket, "status": "open", "created_at": "2026-12-26T00:00:00+00:00"}


async def _scenario():
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    tdb = client[f"{os.environ['DB_NAME']}_settle_test"]
    match_id = f"settle-{uuid.uuid4().hex[:8]}"
    orig_pred_db, orig_sim_db = predictions.db, sim_module.db
    predictions.db = sim_module.db = tdb
    try:
        # over 1 = 4, 1, wide, 0, 6, 2, 0 -> 14 runs (bucket 11+); the 6th legal ball is in the DB,
        # but the process "crashed" before settle ran, so all predictions are still open.
        over1 = [(None, 4, False), (None, 1, False), ("wide", 0, False), (None, 0, False), (None, 6, False),
                 (None, 2, False), (None, 0, False)]
        balls, state = _balls(match_id, over1, new_game(1))
        await tdb.balls.insert_many(balls)
        await tdb.predictions.insert_many([_pred(match_id, "exact", 1, "11+"), _pred(match_id, "adjacent", 1, "6-10"),
                                           _pred(match_id, "miss", 1, "0-5"), _pred(match_id, "later", 2, "0-5")])
        await tdb.matches.insert_one({"_id": match_id, "paused": True})  # startup must not bowl in this test

        sim = sim_module.Simulator(match_id)  # "restart": a fresh simulator process starts its loop
        task = asyncio.create_task(sim.run())
        await asyncio.sleep(1.0)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

        got = {p["user_id"]: p async for p in tdb.predictions.find({"match_id": match_id})}
        assert (got["exact"]["status"], got["exact"]["points"], got["exact"]["actual_runs"]) == ("scored", 10, 14)
        assert (got["adjacent"]["status"], got["adjacent"]["points"]) == ("scored", 3)
        assert (got["miss"]["status"], got["miss"]["points"]) == ("scored", 0)
        assert got["later"]["status"] == "open"  # over 2 not bowled yet: untouched
        first_scored_at = got["exact"]["scored_at"]

        # settlement runs again after every ball and on every restart: nothing may be re-scored
        assert await predictions.settle_open(match_id) is False
        sim2 = sim_module.Simulator(match_id)
        task = asyncio.create_task(sim2.run())
        await asyncio.sleep(1.0)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        again = {p["user_id"]: p async for p in tdb.predictions.find({"match_id": match_id})}
        assert again["exact"]["points"] == 10 and again["exact"]["scored_at"] == first_scored_at
        total = sum(p.get("points") or 0 for p in again.values())
        assert total == 13  # 10 + 3 + 0, awarded once

        # innings ends (all out) in over 2 before it completes -> over 2 prediction is voided, not scored
        all_out = {**state, "wickets": 9}
        end_balls, _ = _balls(match_id, [(None, 0, True)], all_out, start_seq=len(balls) + 1)
        assert end_balls[0]["innings_complete"] and end_balls[0]["over"] == 2
        await tdb.balls.insert_many(end_balls)
        assert await predictions.settle_open(match_id) is True
        later = await tdb.predictions.find_one({"match_id": match_id, "user_id": "later"})
        assert (later["status"], later["points"]) == ("void", 0)
        assert await predictions.settle_open(match_id) is False
    finally:
        predictions.db, sim_module.db = orig_pred_db, orig_sim_db
        for coll in ("balls", "predictions", "matches"):
            await tdb[coll].delete_many({"match_id": match_id} if coll != "matches" else {"_id": match_id})
        await tdb.locks.delete_many({"_id": f"sim:{match_id}"})
        client.close()


def test_restart_before_scoring_settles_once():
    asyncio.run(_scenario())

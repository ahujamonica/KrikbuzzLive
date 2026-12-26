"""Per-ball commentary: template lines instantly, AI lines in background batches while fans are watching."""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
import llm
from db import db
from hub import hub

logger = logging.getLogger(__name__)

BATCH_INTERVAL = 20.0  # one AI call per 20 s covers the ~10 balls bowled in that window
MAX_BATCH = 12
PENDING_TIMEOUT = timedelta(seconds=60)  # a ball still without AI text after this gets its template line
MAX_LINE = 160

PHRASES = {
    "W": ["{b} gets {d}! {k} and a big wicket for the fielding side.", "Gone! {d} has to walk back, {k}."],
    6: ["{bat} launches {b} for SIX!", "That's huge! {bat} clears the rope off {b}, SIX!"],
    4: ["{bat} finds the gap, FOUR runs.", "Cracking shot by {bat}, that races away for FOUR."],
    0: ["{b} to {bat}, dot ball. Tight bowling.", "{bat} defends, no run."],
    1: ["{bat} works it away for a single.", "Easy single taken by {bat}."],
    2: ["{bat} pushes into the gap and they come back for two.", "Good running, two runs for {bat}."],
    3: ["{bat} places it well, they run three.", "Three runs, sharp running by {bat}."],
    "wide": ["{b} strays down the leg side, wide called.", "Wide from {b}, an extra run."],
    "noball": ["No ball from {b}! {bat} gets a free hit chance.", "{b} oversteps, no ball called."],
}


def template_line(b: dict) -> str:
    key = "W" if b["wicket"] else (b["extra_type"] or b["runs_bat"])
    options = PHRASES[key]
    return options[b["seq"] % len(options)].format(b=b["bowler"], bat=b["batter"], d=b["dismissed"],
                                                   k=(b["wicket_kind"] or "").capitalize())


def ball_facts(b: dict) -> dict:
    return {"seq": b["seq"], "over_ball": f"{b['over'] - 1}.{b['ball_in_over'] if b['legal'] else b['ball_in_over'] + 1}",
            "bowler": b["bowler"], "batter": b["batter"], "runs_off_bat": b["runs_bat"], "extra": b["extra_type"],
            "wicket": b["wicket"], "dismissal": b["wicket_kind"], "dismissed": b["dismissed"]}


SYSTEM = (
    "You are a lively cricket TV commentator. For EACH ball in the input write exactly one line of commentary "
    f"(max 20 words, under {MAX_LINE} characters), English with optional light Hinglish flavour. "
    "Use ONLY the facts of that ball: bowler, batter, runs off bat, extra, wicket, dismissal. "
    "Do not mention scores, totals, run rates, field positions, shot types you cannot know, or any number other "
    "than the runs of that ball. Return JSON: {\"lines\": [{\"seq\": <seq>, \"text\": \"...\"}]}."
)


def valid_line(text: object, b: dict) -> bool:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_LINE:
        return False
    allowed = {str(b["runs_bat"]), str(b["runs"])} | ({"4"} if b["runs_bat"] == 4 else set()) | (
        {"6"} if b["runs_bat"] == 6 else set())
    return llm.numbers_in(text) <= allowed


async def set_commentary(match_id: str, seq: int, text: str, source: str) -> None:
    res = await db.balls.update_one({"match_id": match_id, "seq": seq, "commentary": None},
                                    {"$set": {"commentary": text, "commentary_source": source}})
    if res.modified_count:
        hub.publish(match_id, {"type": "commentary", "ball_seq": seq, "text": text, "source": source})


async def run_batch(match_id: str) -> None:
    pending = await db.balls.find({"match_id": match_id, "commentary": None}, {"_id": 0, "state": 0}) \
        .sort("seq", -1).to_list(200)
    if not pending:
        return
    now = datetime.now(timezone.utc)
    fresh = [b for b in pending if now - datetime.fromisoformat(b["ts"]) < PENDING_TIMEOUT][:MAX_BATCH]
    stale = [b for b in pending if b not in fresh]
    for b in stale:
        await set_commentary(match_id, b["seq"], template_line(b), "template")
    if not fresh:
        return
    fresh.sort(key=lambda b: b["seq"])
    out = await llm.complete_json("commentary", SYSTEM, json.dumps([ball_facts(b) for b in fresh]), max_tokens=60 * len(fresh))
    lines = {}
    if out and isinstance(out.get("lines"), list):
        lines = {x.get("seq"): x.get("text") for x in out["lines"] if isinstance(x, dict)}
    if not out:
        return  # budget/rate limit/error: keep pending; the timeout above turns them into templates
    for b in fresh:
        text = lines.get(b["seq"])
        ok = valid_line(text, b)
        await set_commentary(match_id, b["seq"], text.strip() if ok else template_line(b), "ai" if ok else "template")


async def worker(match_id: str, is_leader) -> None:
    while True:
        try:
            if is_leader():
                if hub.count(match_id) > 0:
                    await run_batch(match_id)
                else:
                    await flush_templates(match_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("commentary batch failed")
        await asyncio.sleep(BATCH_INTERVAL)


async def flush_templates(match_id: str) -> None:
    async for b in db.balls.find({"match_id": match_id, "commentary": None}, {"_id": 0, "state": 0}):
        await set_commentary(match_id, b["seq"], template_line(b), "template")

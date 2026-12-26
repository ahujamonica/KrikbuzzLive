"""Per-ball commentary: template line within a second, AI lines replace it in batches while fans watch."""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
import llm
from db import db
from hub import hub
logger = logging.getLogger(__name__)
TICK = 1.0              # how often new balls get their template line
BATCH_INTERVAL = 15.0   # one AI call per 15 s
MAX_BATCH = 12
RECENT = 50
AI_WINDOW = timedelta(seconds=30)  # older balls keep their template
MAX_LINE = 160
_done: dict = {}  # match_id -> last seq already sent to the AI
PHRASES = {
    "W": ["{b} gets {d}! {k} and a big wicket for the fielding side.", "Gone! {d} has to walk back, {k}."],
    6: ["{bat} hits {b} for SIX!", "SIX runs to {bat} off {b}."],
    4: ["{bat} hits {b} for FOUR.", "FOUR runs to {bat} off {b}."],
    0: ["{b} to {bat}, dot ball.", "No run for {bat} off {b}."],
    1: ["{bat} takes a single off {b}.", "One run for {bat}."],
    2: ["{bat} takes two off {b}.", "Two runs for {bat}."],
    3: ["{bat} takes three off {b}.", "Three runs for {bat}."],
    "wide": ["Wide from {b}, an extra run.", "{b} bowls a wide."],
    "noball": ["No ball from {b} to {bat}.", "{b} oversteps, no ball called."],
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
    # An AI line may replace a template; a template only fills an empty ball.
    condition = {"commentary_source": "template"} if source == "ai" else {"commentary": None}
    res = await db.balls.update_one({"match_id": match_id, "seq": seq, **condition},
                                    {"$set": {"commentary": text, "commentary_source": source}})
    if res.modified_count:
        hub.publish(match_id, {"type": "commentary", "ball_seq": seq, "text": text, "source": source})
async def latest_balls(match_id: str, limit: int) -> list:
    return await db.balls.find({"match_id": match_id}, {"_id": 0, "state": 0}) \
        .sort("seq", -1).to_list(limit)
async def fill_recent(match_id: str) -> None:
    for b in reversed(await latest_balls(match_id, RECENT)):
        if b.get("commentary") is None:
            await set_commentary(match_id, b["seq"], template_line(b), "template")
async def flush_templates(match_id: str) -> None:
    async for b in db.balls.find({"match_id": match_id, "commentary": None}, {"_id": 0, "state": 0}):
        await set_commentary(match_id, b["seq"], template_line(b), "template")
async def run_batch(match_id: str) -> None:
    await fill_recent(match_id)
    now = datetime.now(timezone.utc)
    fresh = [b for b in await latest_balls(match_id, MAX_BATCH)
             if b.get("commentary_source") == "template" and b["seq"] > _done.get(match_id, 0)
             and now - datetime.fromisoformat(b["ts"]) < AI_WINDOW]
    if not fresh:
        return
    fresh.sort(key=lambda b: b["seq"])
    _done[match_id] = fresh[-1]["seq"]
    out = await llm.complete_json("commentary", SYSTEM, json.dumps([ball_facts(b) for b in fresh]),
                                  max_tokens=60 * len(fresh))
    if not out or not isinstance(out.get("lines"), list):
        return  # templates stay
    lines = {x.get("seq"): x.get("text") for x in out["lines"] if isinstance(x, dict)}
    for b in fresh:
        text = lines.get(b["seq"])
        if valid_line(text, b):
            await set_commentary(match_id, b["seq"], text.strip(), "ai")
def _log_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception():
        logger.error("commentary batch failed", exc_info=task.exception())
async def worker(match_id: str, is_leader) -> None:
    ai_task = None
    next_ai = 0.0
    backfilled = False
    loop = asyncio.get_running_loop()
    while True:
        try:
            if is_leader():
                if not backfilled:
                    await flush_templates(match_id)
                    backfilled = True
                await fill_recent(match_id)
                if hub.count(match_id) > 0 and loop.time() >= next_ai and (ai_task is None or ai_task.done()):
                    next_ai = loop.time() + BATCH_INTERVAL
                    ai_task = asyncio.create_task(run_batch(match_id))
                    ai_task.add_done_callback(_log_failure)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("commentary worker failed")
        await asyncio.sleep(TICK)

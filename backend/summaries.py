"""Innings summary: 3 highlights computed in code, worded by AI once per innings in the background, plain fallback."""
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pymongo.errors import DuplicateKeyError
import llm
from db import db
from hub import hub
from stats import _innings_stats, _top

logger = logging.getLogger(__name__)
MAX_TEXT = 180

SYSTEM = (
    "You are a cricket TV presenter. Rewrite the given innings facts as JSON "
    "{\"headline\": \"one sentence\", \"highlights\": [\"...\", \"...\", \"...\"]} with exactly 3 highlights, "
    f"each under {MAX_TEXT} characters, in the same order as the HIGHLIGHT facts. Use ONLY the facts; copy every "
    "number exactly; never add, compute or estimate a number; no opinions about players."
)


def compute(balls: list[dict]) -> dict:
    st = _innings_stats(balls)
    sc = st["score"]
    names, best = _top(st["batters"], lambda s: s["runs"])
    top = names[0]
    bat = st["batters"][top]
    bowlers = st["bowlers"]
    bw = max(bowlers, key=lambda n: (bowlers[n]["wickets"], -bowlers[n]["runs"]))
    overs = defaultdict(lambda: {"runs": 0, "bowler": None})
    for b in balls:
        overs[b["over"]]["runs"] += b["runs"]
        overs[b["over"]]["bowler"] = b["bowler"]
    big = max(overs, key=lambda o: overs[o]["runs"])
    result = st["result"]
    tail = f" {result}." if result else (f" Target {sc['runs'] + 1}." if balls[-1]["innings"] == 1 else "")
    headline = f"{st['team']} {sc['runs']}/{sc['wickets']} in {sc['overs']} overs (run rate {sc['run_rate']:.2f}).{tail}"
    highlights = [
        f"Top scorer: {top} {bat['runs']} off {bat['balls']} balls ({bat['fours']} fours, {bat['sixes']} sixes).",
        f"Best bowling: {bw} {bowlers[bw]['wickets']}/{bowlers[bw]['runs']}.",
        f"Biggest over: over {big}, bowled by {overs[big]['bowler']}, went for {overs[big]['runs']} runs.",
    ]
    return {"team": st["team"], "score": sc, "result": result, "headline": headline, "highlights": highlights}


def _grounded(texts: list, facts_text: str) -> bool:
    allowed = llm.numbers_in(facts_text)
    return all(isinstance(t, str) and t.strip() and len(t) <= MAX_TEXT and llm.numbers_in(t) <= allowed for t in texts)


async def generate(match_id: str, game: int, innings: int) -> None:
    key = f"{match_id}:{game}:{innings}"
    now = datetime.now(timezone.utc).isoformat()
    try:
        await db.innings_summaries.insert_one({"_id": key, "match_id": match_id, "game": game, "innings": innings,
                                               "status": "pending", "created_at": now})
    except DuplicateKeyError:
        doc = await db.innings_summaries.find_one({"_id": key}, {"status": 1})
        if doc and doc["status"] != "pending":
            return  # generated once already
    balls = await db.balls.find({"match_id": match_id, "game": game, "innings": innings}, {"_id": 0, "state": 0}) \
        .sort("seq", 1).to_list(400)
    if not balls or not balls[-1]["innings_complete"]:
        return
    s = compute(balls)
    facts = "\n".join([f"HEADLINE: {s['headline']}"] + [f"HIGHLIGHT {i + 1}: {h}" for i, h in enumerate(s["highlights"])])
    out = await llm.complete_json("summary", SYSTEM, facts, max_tokens=300, wait=10, retry=True)
    source = "fallback"
    if out and isinstance(out.get("highlights"), list) and len(out["highlights"]) == 3 \
            and _grounded([out.get("headline")] + out["highlights"], facts):
        s["headline"], s["highlights"], source = out["headline"].strip(), [h.strip() for h in out["highlights"]], "ai"
    doc = {**s, "status": "ready", "source": source, "ready_at": datetime.now(timezone.utc).isoformat()}
    await db.innings_summaries.update_one({"_id": key}, {"$set": doc})
    hub.publish(match_id, {"type": "innings_summary", **summary_out({"_id": key, "match_id": match_id, "game": game,
                                                                     "innings": innings, **doc})})


def summary_out(d: dict) -> dict:
    return {"id": d["_id"], "match_id": d["match_id"], "game": d["game"], "innings": d["innings"], "team": d["team"],
            "score": d["score"], "result": d.get("result"), "headline": d["headline"], "highlights": d["highlights"],
            "source": d["source"], "ready_at": d["ready_at"]}


async def catch_up(match_id: str) -> None:
    """Startup: finish pending summaries and create one for the latest completed innings if it was missed."""
    async for d in db.innings_summaries.find({"match_id": match_id, "status": "pending"}):
        await generate(match_id, d["game"], d["innings"])
    last = await db.balls.find_one({"match_id": match_id, "innings_complete": True}, {"game": 1, "innings": 1},
                                   sort=[("seq", -1)])
    if last:
        await generate(match_id, last["game"], last["innings"])


def log_failure(task) -> None:
    if not task.cancelled() and task.exception():
        logger.error("innings summary failed", exc_info=task.exception())

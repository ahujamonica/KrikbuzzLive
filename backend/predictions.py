"""Over-runs predictions: open for the next over until its first delivery, one per user per over per game, scored once."""
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError
from auth import get_current_user
from db import db
from models import UserDoc

router = APIRouter(prefix="/matches", tags=["predictions"])
BUCKETS = ["0-5", "6-10", "11+"]
Bucket = Literal["0-5", "6-10", "11+"]
OVERS = 20


class PredictionIn(BaseModel):
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1, le=OVERS)
    bucket: Bucket


def bucket_for(runs: int) -> str:
    return "0-5" if runs <= 5 else "6-10" if runs <= 10 else "11+"


def points_for(bucket: str, runs: int) -> int:
    diff = abs(BUCKETS.index(bucket) - BUCKETS.index(bucket_for(runs)))
    return 10 if diff == 0 else 3 if diff == 1 else 0


def upcoming_over(last: dict | None) -> dict:
    """The one over open for predictions: the next over that has not had a delivery yet."""
    if not last:
        return {"game": 1, "innings": 1, "over": 1}
    s = last["state"]
    nxt = s["legal_balls"] // 6 + 1
    started = (last["game"], last["innings"], last["over"]) == (s["game"], s["innings"], nxt)
    if not started:
        return {"game": s["game"], "innings": s["innings"], "over": nxt}
    if nxt < OVERS:
        return {"game": s["game"], "innings": s["innings"], "over": nxt + 1}
    if s["innings"] == 1:
        return {"game": s["game"], "innings": 2, "over": 1}
    return {"game": s["game"] + 1, "innings": 1, "over": 1}


def pred_out(d: dict) -> dict:
    return {"id": str(d["_id"]), "game": d["game"], "innings": d["innings"], "over": d["over"], "bucket": d["bucket"],
            "status": d["status"], "points": d.get("points"), "actual_runs": d.get("actual_runs"), "created_at": d["created_at"]}


async def _score_over(key: dict, over: int, runs: int) -> bool:
    changed = False
    for bucket in BUCKETS:  # status "open" filter: a prediction can only ever be scored once
        res = await db.predictions.update_many(
            {**key, "over": over, "bucket": bucket, "status": "open"},
            {"$set": {"status": "scored", "points": points_for(bucket, runs), "actual_runs": runs,
                      "scored_at": datetime.now(timezone.utc).isoformat()}})
        changed |= res.modified_count > 0
    return changed


async def settle_open(match_id: str) -> bool:
    """Scores or voids every still-open prediction whose over is finished. Run after each ball and at startup,
    so an over completed just before a restart is still settled. Returns True if anything changed."""
    groups = await db.predictions.aggregate([
        {"$match": {"match_id": match_id, "status": "open"}},
        {"$group": {"_id": {"game": "$game", "innings": "$innings", "over": "$over"}}},
    ]).to_list(100)
    changed = False
    for g in groups:
        key = {"match_id": match_id, "game": g["_id"]["game"], "innings": g["_id"]["innings"]}
        over = g["_id"]["over"]
        balls = await db.balls.find({**key, "over": over}, {"runs": 1, "legal": 1, "ball_in_over": 1}).to_list(60)
        if any(b["legal"] and b["ball_in_over"] == 6 for b in balls):
            changed |= await _score_over(key, over, sum(b["runs"] for b in balls))
            continue
        ended = await db.balls.find_one({**key, "innings_complete": True}, {"over": 1})
        if ended and ended["over"] <= over:  # innings ended before this over could be completed
            res = await db.predictions.update_many({**key, "over": over, "status": "open"},
                                                   {"$set": {"status": "void", "points": 0}})
            changed |= res.modified_count > 0
    return changed


async def _last_ball(match_id: str) -> dict | None:
    return await db.balls.find_one({"match_id": match_id}, {"_id": 0, "game": 1, "innings": 1, "over": 1, "state": 1},
                                   sort=[("seq", -1)])


async def _match_exists(match_id: str) -> None:
    if not await db.matches.find_one({"_id": match_id}, {"_id": 1}):
        raise HTTPException(404, "Match not found")


@router.post("/{match_id}/predictions", status_code=201)
async def predict(match_id: str, body: PredictionIn, user: UserDoc = Depends(get_current_user)):
    from simulator import simulator  # its lock serialises us with ball inserts, so locking can't race
    await _match_exists(match_id)
    async with simulator.lock:
        open_over = upcoming_over(await _last_ball(match_id))
        if (body.innings, body.over) != (open_over["innings"], open_over["over"]):
            raise HTTPException(409, f"Predictions are open only for innings {open_over['innings']} over {open_over['over']}")
        doc = {"match_id": match_id, "user_id": user.id, "name": user.name, **open_over, "bucket": body.bucket,
               "status": "open", "created_at": datetime.now(timezone.utc).isoformat()}
        try:
            res = await db.predictions.insert_one(doc)
        except DuplicateKeyError:
            raise HTTPException(409, "You already predicted this over")
    doc["_id"] = res.inserted_id
    return pred_out(doc)


@router.get("/{match_id}/predictions/me")
async def my_predictions(match_id: str, user: UserDoc = Depends(get_current_user)):
    await _match_exists(match_id)
    open_over = upcoming_over(await _last_ball(match_id))
    mine = await db.predictions.find({"match_id": match_id, "user_id": user.id}).sort("created_at", -1).to_list(10)
    current = next((p for p in mine if (p["game"], p["innings"], p["over"]) ==
                    (open_over["game"], open_over["innings"], open_over["over"])), None)
    return {"open": open_over, "current": pred_out(current) if current else None,
            "history": [pred_out(p) for p in mine if p is not current]}


@router.get("/{match_id}/leaderboard")
async def leaderboard(match_id: str):
    await _match_exists(match_id)
    rows = await db.predictions.aggregate([
        {"$match": {"match_id": match_id, "status": "scored"}},
        {"$group": {"_id": "$user_id", "name": {"$last": "$name"}, "points": {"$sum": "$points"},
                    "predictions": {"$sum": 1}, "exact": {"$sum": {"$cond": [{"$eq": ["$points", 10]}, 1, 0]}},
                    "adjacent": {"$sum": {"$cond": [{"$eq": ["$points", 3]}, 1, 0]}}}},
        {"$sort": {"points": -1, "exact": -1, "name": 1}},
        {"$limit": 20},
    ]).to_list(20)
    return {"leaderboard": [{"rank": i + 1, "user_id": r["_id"], "name": r["name"], "points": r["points"],
                             "predictions": r["predictions"], "exact": r["exact"], "adjacent": r["adjacent"]}
                            for i, r in enumerate(rows)]}

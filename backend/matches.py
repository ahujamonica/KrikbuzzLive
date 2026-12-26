import asyncio
from fastapi import APIRouter, Body, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from auth import require_admin
from db import db
from hub import OVERFLOW, hub
from models import MatchDoc, SimulateIn
from simulator import PUBLIC_PROJECTION, simulator
from summaries import summary_out

router = APIRouter(prefix="/matches", tags=["matches"])
REPLAY_BATCH = 500


async def get_match(match_id: str) -> MatchDoc:
    doc = await db.matches.find_one({"_id": match_id})
    if not doc:
        raise HTTPException(404, "Match not found")
    return MatchDoc.from_mongo(doc)


async def match_view(m: MatchDoc) -> dict:
    last = await db.balls.find_one({"match_id": m.id}, PUBLIC_PROJECTION, sort=[("seq", -1)])
    live = {"latest_seq": last["seq"] if last else 0, "game": None, "innings": None, "batting_team": None,
            "bowling_team": None, "score": None, "last_ball": last}
    if last:
        live.update({k: last[k] for k in ("game", "innings", "batting_team", "bowling_team", "score")})
    return {**m.model_dump(), "status": "paused" if m.paused else "live", "viewers": hub.count(m.id), **live}


@router.get("")
async def list_matches():
    docs = await db.matches.find({}).to_list(50)
    return {"matches": [await match_view(MatchDoc.from_mongo(d)) for d in docs]}


@router.get("/{match_id}")
async def match_detail(match_id: str):
    return await match_view(await get_match(match_id))


async def balls_after(match_id: str, since: int, limit: int) -> list[dict]:
    cur = db.balls.find({"match_id": match_id, "seq": {"$gt": since}}, PUBLIC_PROJECTION).sort("seq", 1)
    return await cur.to_list(limit)


@router.get("/{match_id}/balls")
async def list_balls(match_id: str, since: int = Query(0, ge=0), limit: int = Query(1000, ge=1, le=5000)):
    await get_match(match_id)
    balls = await balls_after(match_id, since, limit + 1)
    return {"balls": balls[:limit], "has_more": len(balls) > limit}


@router.get("/{match_id}/summaries")
async def list_summaries(match_id: str, limit: int = Query(4, ge=1, le=20)):
    await get_match(match_id)
    docs = await db.innings_summaries.find({"match_id": match_id, "status": "ready"}).sort("ready_at", -1).to_list(limit)
    return {"summaries": [summary_out(d) for d in docs]}


@router.post("/{match_id}/simulate", dependencies=[Depends(require_admin)])
async def simulate(match_id: str, body: SimulateIn = Body(default_factory=SimulateIn)):
    await get_match(match_id)
    if match_id != simulator.match_id:
        raise HTTPException(400, "Only the demo match has a simulator")
    if body.action == "ball":
        return {"action": "ball", "ball": await simulator.step()}
    await db.matches.update_one({"_id": match_id}, {"$set": {"paused": body.action == "pause"}})
    return {"action": body.action, "match": await match_view(await get_match(match_id))}


async def replay(ws: WebSocket, match_id: str, last: int) -> int:
    while True:
        balls = await balls_after(match_id, last, REPLAY_BATCH)
        for b in balls:
            await ws.send_json(b)
            last = b["seq"]
        if len(balls) < REPLAY_BATCH:
            return last


async def pump(ws: WebSocket, match_id: str, q: asyncio.Queue, last: int, extras: bool) -> None:
    last = await replay(ws, match_id, last)
    while True:
        msg = await q.get()
        if msg is not OVERFLOW and msg.get("type") != "ball":
            if extras:
                await ws.send_json(msg)  # chat / commentary / leaderboard events: live-only, opt-in
            continue
        if msg is OVERFLOW or msg["seq"] > last + 1:
            last = await replay(ws, match_id, last)
            continue
        if msg["seq"] <= last:
            continue
        await ws.send_json(msg)
        last = msg["seq"]


async def listen(ws: WebSocket) -> None:
    while True:
        data = await ws.receive_json()
        if isinstance(data, dict) and data.get("type") == "ping":
            await ws.send_json({"type": "pong"})


async def ws_endpoint(ws: WebSocket, matchId: str = Query(...), since: int | None = Query(None, ge=0),
                      events: str = Query("balls", pattern="^(balls|all)$")):
    await ws.accept()
    if not await db.matches.find_one({"_id": matchId}, {"_id": 1}):
        await ws.close(code=4404, reason="Match not found")
        return
    q = hub.subscribe(matchId)  # subscribe before reading history so nothing falls in between
    try:
        if since is None:
            latest = await db.balls.find_one({"match_id": matchId}, {"seq": 1}, sort=[("seq", -1)])
            since = latest["seq"] if latest else 0
        tasks = [asyncio.create_task(pump(ws, matchId, q, since, events == "all")), asyncio.create_task(listen(ws))]
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for t in done:
            if t.exception() and not isinstance(t.exception(), (WebSocketDisconnect, RuntimeError)):
                raise t.exception()
    except WebSocketDisconnect:
        pass
    finally:
        hub.unsubscribe(matchId, q)

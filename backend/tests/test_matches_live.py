"""Contract tests for matches, balls, simulate and the /ws feed against the public URL."""
import asyncio
import json
import time
import uuid
import requests
import websockets
from tests.test_auth_roles import API, BASE, ENV, auth_h

WS = BASE.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")


def latest_seq():
    return requests.get(f"{API}/matches/demo", timeout=15).json()["latest_seq"]


def login_admin():
    r = requests.post(f"{API}/auth/login", json={"email": ENV["ADMIN_EMAIL"], "password": ENV["ADMIN_PASSWORD"]}, timeout=15)
    return r.json()["token"]


def fan_token():
    r = requests.post(f"{API}/auth/signup", json={"email": f"fan_{uuid.uuid4().hex[:8]}@example.com",
                                                  "password": "Passw0rd!x", "name": "Fan"}, timeout=15)
    return r.json()["token"]


async def collect(path, since, seconds=None, count=None):
    q = f"?matchId=demo" + (f"&since={since}" if since is not None else "")
    out = []
    async with websockets.connect(f"{WS}{path}{q}") as ws:
        end = time.time() + (seconds or 30)
        while time.time() < end and (count is None or len(out) < count):
            out.append(json.loads(await asyncio.wait_for(ws.recv(), timeout=10)))
    return out


def test_list_matches_has_demo_scoreboard():
    r = requests.get(f"{API}/matches", timeout=15)
    assert r.status_code == 200
    demo = next(m for m in r.json()["matches"] if m["id"] == "demo")
    assert demo["format"] == "T20" and demo["latest_seq"] > 0
    assert set(demo["score"]) >= {"runs", "wickets", "overs", "run_rate", "legal_balls"}


def test_balls_since_are_ordered_and_gapless():
    since = max(latest_seq() - 40, 0)
    balls = requests.get(f"{API}/matches/demo/balls", params={"since": since}, timeout=15).json()["balls"]
    seqs = [b["seq"] for b in balls]
    assert seqs and seqs == list(range(since + 1, since + 1 + len(seqs)))
    assert all(b["type"] == "ball" and "state" not in b and "_id" not in b for b in balls)


def test_scoreboard_matches_ball_by_ball_totals():
    balls = requests.get(f"{API}/matches/demo/balls", params={"since": 0, "limit": 5000}, timeout=30).json()["balls"]
    runs = wkts = legal = 0
    cur = None
    for b in balls:
        if (b["game"], b["innings"]) != cur:
            cur, runs, wkts, legal = (b["game"], b["innings"]), 0, 0, 0
        runs += b["runs"]; wkts += b["wicket"]; legal += b["legal"]
        assert b["score"]["runs"] == runs and b["score"]["wickets"] == wkts and b["score"]["legal_balls"] == legal
        assert b["score"]["overs"] == f"{legal // 6}.{legal % 6}"


def test_new_balls_arrive_every_two_seconds():
    before = latest_seq()
    time.sleep(4.5)
    assert latest_seq() - before >= 2


def test_unknown_match_404():
    assert requests.get(f"{API}/matches/nope/balls", timeout=15).status_code == 404


def test_simulate_requires_admin():
    assert requests.post(f"{API}/matches/demo/simulate", timeout=15).status_code == 401
    assert requests.post(f"{API}/matches/demo/simulate", headers=auth_h(fan_token()), timeout=15).status_code == 403
    before = latest_seq()
    r = requests.post(f"{API}/matches/demo/simulate", headers=auth_h(login_admin()), timeout=15)
    assert r.status_code == 200 and r.json()["ball"]["seq"] > before


def test_ws_public_path_replays_then_streams_live():
    since = latest_seq() - 5
    msgs = asyncio.run(collect("/ws", since, seconds=5))
    seqs = [m["seq"] for m in msgs]
    assert all(m["type"] == "ball" for m in msgs)
    assert seqs == list(range(since + 1, since + 1 + len(seqs))) and len(seqs) >= 7


def test_ws_reconnect_gets_missed_balls_without_gaps_or_duplicates():
    first = asyncio.run(collect("/ws", latest_seq(), count=2))
    last = first[-1]["seq"]
    time.sleep(5)  # offline: ~2 balls missed
    second = asyncio.run(collect("/ws", last, count=4))
    seqs = [m["seq"] for m in first + second]
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))


def test_ws_many_clients_receive_same_ball_quickly():
    async def run():
        conns = await asyncio.gather(*(websockets.connect(f"{WS}/ws?matchId=demo") for _ in range(30)))
        target = latest_seq() + 2

        async def wait_for_target(c):
            while json.loads(await asyncio.wait_for(c.recv(), 10))["seq"] < target:
                pass
            return time.monotonic()
        try:
            return await asyncio.gather(*(wait_for_target(c) for c in conns))
        finally:
            await asyncio.gather(*(c.close() for c in conns))
    times = asyncio.run(run())
    assert len(times) == 30 and max(times) - min(times) < 1.0  # every client got the same ball within 1 s


def test_ws_unknown_match_closes():
    async def run():
        async with websockets.connect(f"{WS}/ws?matchId=nope") as ws:
            await ws.recv()
    try:
        asyncio.run(run())
        assert False, "expected close"
    except websockets.ConnectionClosed as e:
        assert e.rcvd.code == 4404

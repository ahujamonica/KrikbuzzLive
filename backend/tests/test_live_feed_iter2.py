# Iteration 2 regression: demo match feed, score integrity, simulator cadence, simulate admin, public WS.
import asyncio
import json
import os
import time
import uuid
from datetime import datetime
import pytest
import requests
import websockets
from dotenv import dotenv_values

BASE = dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE}/api"
WS = BASE.replace("https://", "wss://").replace("http://", "ws://")
ENV = dotenv_values("/app/backend/.env")


def latest():
    return requests.get(f"{API}/matches/demo", timeout=15).json()["latest_seq"]


def all_balls():
    out, since = [], 0
    while True:
        d = requests.get(f"{API}/matches/demo/balls", params={"since": since, "limit": 5000}, timeout=60).json()
        out += d["balls"]
        if not d["has_more"]:
            return out
        since = out[-1]["seq"]


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": ENV["ADMIN_EMAIL"], "password": ENV["ADMIN_PASSWORD"]}, timeout=15)
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def fan_h():
    r = requests.post(f"{API}/auth/signup", json={"email": f"TEST_fan_{uuid.uuid4().hex[:8]}@example.com",
                                                  "password": "Passw0rd!x", "name": "TEST_Fan"}, timeout=15)
    assert r.status_code in (200, 201)
    return {"Authorization": f"Bearer {r.json()['token']}"}


async def ws_collect(path, query, count, timeout=12):
    out = []
    async with websockets.connect(f"{WS}{path}?{query}", open_timeout=15) as ws:
        while len(out) < count:
            out.append(json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout)))
    return out


# --- REST contract
class TestRest:
    def test_list_matches_shape(self):
        d = requests.get(f"{API}/matches", timeout=15).json()
        demo = next(m for m in d["matches"] if m["id"] == "demo")
        assert demo["format"] == "T20" and isinstance(demo["latest_seq"], int)
        assert set(demo["score"]) >= {"runs", "wickets", "legal_balls", "overs", "run_rate", "target"}
        assert "_id" not in demo and demo["status"] in ("live", "paused")

    def test_errors(self):
        assert requests.get(f"{API}/matches/nope/balls", timeout=15).status_code == 404
        assert requests.get(f"{API}/matches/nope", timeout=15).status_code == 404
        assert requests.get(f"{API}/matches/demo/balls?since=-1", timeout=15).status_code == 422
        assert requests.get(f"{API}/matches/demo/balls?since=abc", timeout=15).status_code == 422

    def test_since_exact(self):
        s = max(latest() - 10, 0)
        b = requests.get(f"{API}/matches/demo/balls", params={"since": s}, timeout=15).json()["balls"]
        assert [x["seq"] for x in b] == list(range(s + 1, s + 1 + len(b))) and len(b) >= 10
        assert all(x["type"] == "ball" and "_id" not in x and "state" not in x for x in b)


# --- full-history integrity
class TestHistory:
    def test_seq_gapless_and_scores(self):
        balls = all_balls()
        seqs = [b["seq"] for b in balls]
        assert seqs[0] == 1 and seqs == list(range(1, len(seqs) + 1)), "seq gap/dup in history"
        cur, runs, wk, legal, bad = None, 0, 0, 0, []
        for b in balls:
            if (b["game"], b["innings"]) != cur:
                cur, runs, wk, legal = (b["game"], b["innings"]), 0, 0, 0
            runs += b["runs"]; wk += 1 if b["wicket"] else 0; legal += 1 if b["legal"] else 0
            s = b["score"]
            exp_rr = round(runs * 6 / legal, 2) if legal else 0.0
            if (s["runs"], s["wickets"], s["legal_balls"], s["overs"], s["run_rate"]) != (
                    runs, wk, legal, f"{legal // 6}.{legal % 6}", exp_rr):
                bad.append(b["seq"])
            if b["extra_type"] in ("wide", "noball"):
                assert b["legal"] is False and b["extras"] == 1
            assert legal <= 120 and wk <= 10
        assert not bad, f"score mismatch at seqs {bad[:10]}"
        assert any(b["extra_type"] == "wide" for b in balls)
        assert any(b["extra_type"] == "noball" for b in balls)
        assert any(b["wicket"] for b in balls)
        print(f"history balls={len(balls)} games={balls[-1]['game']} innings={balls[-1]['innings']}")


# --- cadence / single simulator
class TestCadence:
    def test_one_ball_every_2s(self):
        s0, t0 = latest(), time.time()
        time.sleep(20)
        n = latest() - s0
        print(f"balls in {time.time()-t0:.1f}s: {n}")
        assert 8 <= n <= 12, f"cadence off: {n} balls in 20s"
        recent = requests.get(f"{API}/matches/demo/balls", params={"since": s0}, timeout=15).json()["balls"]
        ts = [datetime.fromisoformat(b["ts"]).timestamp() for b in recent]
        gaps = [round(b - a, 2) for a, b in zip(ts, ts[1:])]
        print("gaps", gaps)
        assert min(gaps) > 1.5, "two writers? gap < 1.5s"


# --- simulate authz + pause/resume
class TestSimulate:
    def test_authz(self, fan_h):
        assert requests.post(f"{API}/matches/demo/simulate", json={}, timeout=15).status_code == 401
        assert requests.post(f"{API}/matches/demo/simulate", json={}, headers=fan_h, timeout=15).status_code == 403
        assert requests.post(f"{API}/matches/demo/simulate", json={"action": "boom"},
                             headers={"Authorization": "Bearer bad"}, timeout=15).status_code == 401

    def test_ball_pause_resume(self, admin_h):
        try:
            s = latest()
            r = requests.post(f"{API}/matches/demo/simulate", json={}, headers=admin_h, timeout=15)
            assert r.status_code == 200 and r.json()["ball"]["seq"] > s
            r = requests.post(f"{API}/matches/demo/simulate", json={"action": "ball"}, headers=admin_h, timeout=15)
            assert r.status_code == 200 and r.json()["ball"]["type"] == "ball"
            r = requests.post(f"{API}/matches/demo/simulate", json={"action": "invalid"}, headers=admin_h, timeout=15)
            assert r.status_code == 422
            r = requests.post(f"{API}/matches/demo/simulate", json={"action": "pause"}, headers=admin_h, timeout=15)
            assert r.status_code == 200 and r.json()["match"]["paused"] is True and r.json()["match"]["status"] == "paused"
            time.sleep(2.5)
            p = latest(); time.sleep(6)
            assert latest() == p, "balls bowled while paused"
            r = requests.post(f"{API}/matches/demo/simulate", json={"action": "ball"}, headers=admin_h, timeout=15)
            assert r.status_code == 200 and r.json()["ball"]["seq"] == p + 1
        finally:
            r = requests.post(f"{API}/matches/demo/simulate", json={"action": "resume"}, headers=admin_h, timeout=15)
        assert r.json()["match"]["paused"] is False and r.json()["match"]["status"] == "live"
        p = latest(); time.sleep(5)
        assert latest() > p


# --- WebSocket on public URL
class TestWS:
    @pytest.mark.parametrize("path", ["/ws", "/api/ws"])
    def test_replay_then_live(self, path):
        s = latest() - 15
        msgs = asyncio.run(ws_collect(path, f"matchId=demo&since={s}", 19))
        seqs = [m["seq"] for m in msgs]
        assert seqs == list(range(s + 1, s + 20)), seqs
        assert all(m["type"] == "ball" and "state" not in m for m in msgs)

    def test_live_only_without_since(self):
        s = latest()
        msgs = asyncio.run(ws_collect("/ws", "matchId=demo", 2))
        assert msgs[0]["seq"] in (s + 1, s + 2) and msgs[1]["seq"] == msgs[0]["seq"] + 1

    def test_reconnect_no_gap(self):
        first = asyncio.run(ws_collect("/ws", "matchId=demo", 2))
        last = first[-1]["seq"]
        time.sleep(7)  # miss ~3 balls
        second = asyncio.run(ws_collect("/ws", f"matchId=demo&since={last}", 5))
        assert [m["seq"] for m in second] == list(range(last + 1, last + 6))

    def test_unknown_match_4404(self):
        async def go():
            async with websockets.connect(f"{WS}/ws?matchId=nope", open_timeout=15) as ws:
                try:
                    await asyncio.wait_for(ws.recv(), timeout=10)
                except websockets.ConnectionClosed as e:
                    return e.rcvd.code if e.rcvd else None
        assert asyncio.run(go()) == 4404

    def test_concurrent_clients(self):
        async def one(path):
            async with websockets.connect(f"{WS}{path}?matchId=demo", open_timeout=20) as ws:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                return m["seq"], time.time()

        async def go():
            return await asyncio.gather(*[one("/ws" if i % 2 else "/api/ws") for i in range(30)])
        res = asyncio.run(go())
        # all clients receive balls; for the same seq, arrival spread < 1s
        by = {}
        for seq, t in res:
            by.setdefault(seq, []).append(t)
        top = max(by.values(), key=len)
        assert len(top) >= 20 and max(top) - min(top) < 1.0, {k: len(v) for k, v in by.items()}

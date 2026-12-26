"""Contract tests for predictions, leaderboard, chat (rate limit + moderation), ask and commentary on the public URL."""
import asyncio
import json
import time
import requests
import websockets
from tests.test_auth_roles import API, auth_h
from tests.test_matches_live import WS, fan_token


def _open(token):
    r = requests.get(f"{API}/matches/demo/predictions/me", headers=auth_h(token), timeout=15)
    assert r.status_code == 200, r.text
    return r.json()["open"]


def test_prediction_requires_auth_and_valid_bucket():
    assert requests.post(f"{API}/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "0-5"}, timeout=15).status_code == 401
    t = fan_token()
    o = _open(t)
    r = requests.post(f"{API}/matches/demo/predictions", headers=auth_h(t), json={**o, "bucket": "7-9"}, timeout=15)
    assert r.status_code == 422


def test_one_prediction_per_over_and_locked_overs_rejected():
    t = fan_token()
    o = _open(t)
    body = {"innings": o["innings"], "over": o["over"], "bucket": "6-10"}
    r = requests.post(f"{API}/matches/demo/predictions", headers=auth_h(t), json=body, timeout=15)
    if r.status_code == 409:  # the over started between our two calls; retry once on the new open over
        o = _open(t)
        body = {"innings": o["innings"], "over": o["over"], "bucket": "6-10"}
        r = requests.post(f"{API}/matches/demo/predictions", headers=auth_h(t), json=body, timeout=15)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "open" and r.json()["over"] == o["over"]
    dup = requests.post(f"{API}/matches/demo/predictions", headers=auth_h(t), json={**body, "bucket": "0-5"}, timeout=15)
    assert dup.status_code == 409
    last = requests.get(f"{API}/matches/demo", timeout=15).json()["last_ball"]
    locked = {"innings": last["innings"], "over": last["over"], "bucket": "0-5"}
    if (locked["innings"], locked["over"]) != (o["innings"], o["over"]):
        assert requests.post(f"{API}/matches/demo/predictions", headers=auth_h(t), json=locked, timeout=15).status_code == 409


def test_leaderboard_shape():
    r = requests.get(f"{API}/matches/demo/leaderboard", timeout=15)
    assert r.status_code == 200
    for row in r.json()["leaderboard"]:
        assert {"rank", "name", "points", "exact", "adjacent"} <= set(row)
        assert row["points"] == 10 * row["exact"] + 3 * row["adjacent"]


def test_chat_rate_limit_5_per_10s():
    t = fan_token()
    from concurrent.futures import ThreadPoolExecutor
    post = lambda i: requests.post(f"{API}/matches/demo/chat", headers=auth_h(t), json={"text": f"go team {i}"}, timeout=30).status_code
    with ThreadPoolExecutor(6) as ex:  # parallel so slow moderation can't stretch the burst past 10 s
        codes = sorted(ex.map(post, range(6)))
    assert codes == [201] * 5 + [429]


def test_chat_blocks_abuse_with_422():
    t = fan_token()
    for text in ["tu chutiya hai", "you f*cking idiot", "भेनचोद"]:
        r = requests.post(f"{API}/matches/demo/chat", headers=auth_h(t), json={"text": text}, timeout=20)
        assert r.status_code == 422, (text, r.status_code)


def test_chat_is_broadcast_over_ws():
    t = fan_token()

    async def run():
        async with websockets.connect(f"{WS}/ws?matchId=demo&events=all") as ws:
            await asyncio.sleep(0.5)
            await asyncio.to_thread(requests.post, f"{API}/matches/demo/chat", headers=auth_h(t),
                                    json={"text": "broadcast check"}, timeout=20)
            end = time.time() + 10
            while time.time() < end:
                m = json.loads(await asyncio.wait_for(ws.recv(), 10))
                if m.get("type") == "chat" and m["text"] == "broadcast check":
                    return True
        return False
    assert asyncio.run(run())


def test_ask_answers_from_data_and_refuses_unknowns():
    t = fan_token()
    r = requests.post(f"{API}/matches/demo/ask", headers=auth_h(t), json={"question": "Who is the top scorer?"}, timeout=30)
    assert r.status_code == 200 and r.json()["answer"]
    r = requests.post(f"{API}/matches/demo/ask", headers=auth_h(t), json={"question": "What will the weather be in Mumbai next week?"}, timeout=30)
    assert r.status_code == 200 and "can't answer" in r.json()["answer"].lower()


def test_every_ball_gets_commentary_without_blocking_feed():
    async def run():
        async with websockets.connect(f"{WS}/ws?matchId=demo") as ws:
            first = json.loads(await asyncio.wait_for(ws.recv(), 10))
            assert first["type"] == "ball"
            return first["seq"]
    seq = asyncio.run(run())
    deadline = time.time() + 75
    while time.time() < deadline:
        b = requests.get(f"{API}/matches/demo/balls", params={"since": seq - 1, "limit": 1}, timeout=15).json()["balls"][0]
        if b["commentary"]:
            assert b["commentary_source"] in ("ai", "template") and len(b["commentary"]) <= 160
            return
        time.sleep(3)
    raise AssertionError("ball never got commentary")


def test_default_ws_stream_is_balls_only():
    async def run():
        async with websockets.connect(f"{WS}/ws?matchId=demo&since={_latest() - 30}") as ws:
            return [json.loads(await asyncio.wait_for(ws.recv(), 10)) for _ in range(35)]
    msgs = asyncio.run(run())
    assert all(m["type"] == "ball" for m in msgs)
    assert [m["seq"] for m in msgs] == list(range(msgs[0]["seq"], msgs[0]["seq"] + 35))


def _latest():
    return requests.get(f"{API}/matches/demo", timeout=15).json()["latest_seq"]

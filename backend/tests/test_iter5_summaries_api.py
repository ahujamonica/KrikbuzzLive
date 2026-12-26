# Iteration 5: innings summary API - numbers verified against /balls (independent recompute)
import os
import re
from collections import defaultdict
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")


def _all_balls():
    out, since = [], 0
    while True:
        r = requests.get(f"{BASE_URL}/api/matches/demo/balls", params={"since": since, "limit": 5000}, timeout=60)
        assert r.status_code == 200
        d = r.json()
        out += d["balls"]
        if not d["has_more"] or not d["balls"]:
            return out
        since = d["balls"][-1]["seq"]


@pytest.fixture(scope="module")
def summaries():
    r = requests.get(f"{BASE_URL}/api/matches/demo/summaries", params={"limit": 4}, timeout=30)
    assert r.status_code == 200
    s = r.json()["summaries"]
    assert len(s) >= 1, "no summaries"
    return s


@pytest.fixture(scope="module")
def balls():
    return _all_balls()


def test_shape(summaries):
    ids = [s["id"] for s in summaries]
    assert len(ids) == len(set(ids))
    assert len({(s["game"], s["innings"]) for s in summaries}) == len(summaries)
    for s in summaries:
        for k in ("id", "game", "innings", "team", "score", "result", "headline", "highlights", "source", "ready_at"):
            assert k in s, k
        assert s["source"] in ("ai", "fallback")
        assert isinstance(s["highlights"], list) and len(s["highlights"]) == 3
        assert all(isinstance(h, str) and h for h in s["highlights"])


def test_numbers_match_balls(summaries, balls):
    for s in summaries:
        inn = [b for b in balls if b["game"] == s["game"] and b["innings"] == s["innings"]]
        assert inn, f"no balls for {s['id']}"
        assert inn[-1]["innings_complete"] is True
        assert s["score"] == inn[-1]["score"], (s["score"], inn[-1]["score"])
        runs, cnt, overs = defaultdict(int), defaultdict(int), defaultdict(int)
        for b in inn:
            runs[b["batter"]] += b["runs_bat"]
            cnt[b["batter"]] += b["extra_type"] != "wide"
            overs[b["over"]] += b["runs"]
        if s["source"] == "fallback":
            m = re.match(r"Top scorer: (.+) (\d+) off (\d+) balls", s["highlights"][0])
            assert m, s["highlights"][0]
            name, r_, bl = m.group(1), int(m.group(2)), int(m.group(3))
            assert r_ == max(runs.values()) and runs[name] == r_ and cnt[name] == bl, (name, r_, bl, runs[name], cnt[name])
            m2 = re.search(r"over (\d+), bowled by .+, went for (\d+) runs", s["highlights"][2])
            assert m2, s["highlights"][2]
            assert int(m2.group(2)) == max(overs.values()) == overs[int(m2.group(1))]
            sc = s["score"]
            assert f"{sc['runs']}/{sc['wickets']}" in s["headline"]
        else:
            joined = " ".join(s["highlights"])
            assert str(max(runs.values())) in joined and str(max(overs.values())) in joined

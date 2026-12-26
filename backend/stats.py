"""Deterministic match stats from stored balls. Ask the match words these facts; it never computes numbers."""
from collections import defaultdict
from cricket import TEAMS, overs_text, run_rate

BOWLER_WICKETS = {"bowled", "caught", "lbw", "stumped"}


def _innings_stats(balls: list[dict]) -> dict:
    bat = defaultdict(lambda: {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": None})
    bowl = defaultdict(lambda: {"legal": 0, "runs": 0, "wickets": 0})
    order: list[str] = []
    wides = noballs = 0
    for b in balls:
        for name in (b["batter"], b["non_striker"]):
            if name not in order:
                order.append(name)
        s = bat[b["batter"]]
        if b["extra_type"] != "wide":
            s["balls"] += 1
        s["runs"] += b["runs_bat"]
        s["fours"] += b["runs_bat"] == 4
        s["sixes"] += b["runs_bat"] == 6
        w = bowl[b["bowler"]]
        w["legal"] += b["legal"]
        w["runs"] += b["runs"]
        wides += b["extra_type"] == "wide"
        noballs += b["extra_type"] == "noball"
        if b["wicket"]:
            bat[b["dismissed"]]["out"] = f"{b['wicket_kind']}, bowler {b['bowler']}"
            w["wickets"] += b["wicket_kind"] in BOWLER_WICKETS
    last = balls[-1]
    return {"team": TEAMS[last["batting_team"]]["name"], "bowling_team": TEAMS[last["bowling_team"]]["name"],
            "score": last["score"], "batters": {n: bat[n] for n in order}, "bowlers": dict(bowl),
            "wides": wides, "noballs": noballs, "complete": last["innings_complete"], "result": last["result"],
            "last": last}


def _top(items: dict, key) -> tuple[list[str], int]:
    if not items:
        return [], 0
    best = max(key(v) for v in items.values())
    return [n for n, v in items.items() if key(v) == best], best


def facts_for_game(balls: list[dict]) -> list[str]:
    """balls: every ball of one game, in seq order. Returns numbered plain-text facts."""
    if not balls:
        return []
    facts = [f"Match: India vs Australia, T20, game {balls[-1]['game']} of the always-live demo loop."]
    by_inn = defaultdict(list)
    for b in balls:
        by_inn[b["innings"]].append(b)
    all_bat: dict[str, dict] = {}
    all_bowl: dict[str, dict] = {}
    for inn, ib in sorted(by_inn.items()):
        st = _innings_stats(ib)
        sc = st["score"]
        state = "complete" if st["complete"] else "in progress"
        facts.append(f"Innings {inn} ({state}): {st['team']} {sc['runs']}/{sc['wickets']} in {sc['overs']} overs, "
                     f"run rate {sc['run_rate']:.2f}.")
        facts.append(f"Innings {inn} extras: {st['wides']} wides, {st['noballs']} no-balls.")
        for n, s in st["batters"].items():
            status = f"out ({s['out']})" if s["out"] else "not out"
            facts.append(f"Innings {inn} batter {n} ({st['team']}): {s['runs']} runs off {s['balls']} balls, "
                         f"{s['fours']} fours, {s['sixes']} sixes, {status}.")
            all_bat[n] = s
        for n, w in st["bowlers"].items():
            facts.append(f"Innings {inn} bowler {n} ({st['bowling_team']}): {overs_text(w['legal'])} overs, "
                         f"{w['runs']} runs conceded, {w['wickets']} wickets, economy {run_rate(w['runs'], w['legal']):.2f}.")
            all_bowl[n] = w
        if inn == 2 and sc["target"] and not st["complete"]:
            facts.append(f"Chase: target {sc['target']}, {st['team']} need {sc['target'] - sc['runs']} runs "
                         f"from {120 - sc['legal_balls']} balls.")
        if st["result"]:
            facts.append(f"Result: {st['result']}.")
        if not st["complete"]:
            last = st["last"]
            facts.append(f"At the crease now: {last['batter']} and {last['non_striker']}; current bowler {last['bowler']}.")
    names, best = _top(all_bat, lambda s: s["runs"])
    facts.append(f"Top scorer so far: {' and '.join(names)} with {best} runs.")
    names, best = _top(all_bowl, lambda w: w["wickets"])
    facts.append(f"Most wickets so far: {' and '.join(names)} with {best} wickets." if best else "No bowler has taken a wicket yet.")
    names, best = _top(all_bat, lambda s: s["sixes"])
    facts.append(f"Most sixes so far: {' and '.join(names)} with {best}." if best else "No sixes have been hit yet.")
    return [f"F{i + 1}: {f}" for i, f in enumerate(facts)]

"""Pure T20 ball engine: state in, one delivery + next state out. No I/O, so it is unit-testable."""
import random

MAX_LEGAL_BALLS = 120
TEAMS = {
    "IND": {"name": "India", "players": ["R Sharma", "Y Jaiswal", "V Kohli", "S Yadav", "R Pant", "H Pandya",
                                         "R Jadeja", "A Patel", "K Yadav", "J Bumrah", "Arshdeep Singh"]},
    "AUS": {"name": "Australia", "players": ["T Head", "M Marsh", "J Inglis", "G Maxwell", "T David", "M Stoinis",
                                             "M Wade", "P Cummins", "M Starc", "A Zampa", "J Hazlewood"]},
}
RUN_VALUES, RUN_WEIGHTS = [0, 1, 2, 3, 4, 6], [38, 34, 8, 1, 12, 7]
WIDE_P, NOBALL_P, WICKET_P = 0.04, 0.03, 0.05
WICKET_KINDS = ["bowled", "caught", "lbw", "caught", "run out", "stumped"]


def _other(team: str) -> str:
    return "AUS" if team == "IND" else "IND"


def innings_state(game: int, innings: int, batting: str, target: int | None = None) -> dict:
    return {"game": game, "innings": innings, "batting": batting, "bowling": _other(batting), "runs": 0,
            "wickets": 0, "legal_balls": 0, "striker": 0, "non_striker": 1, "next_batter": 2, "target": target}


def new_game(game: int) -> dict:
    return innings_state(game, 1, "IND" if game % 2 else "AUS")


def overs_text(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def run_rate(runs: int, legal_balls: int) -> float:
    return round(runs * 6 / legal_balls, 2) if legal_balls else 0.0


def bowler_for(team: str, over: int) -> str:
    return TEAMS[team]["players"][6:][(over - 1) % 5]


def _result(s: dict) -> str:
    if s["runs"] >= s["target"]:
        return f"{TEAMS[s['batting']]['name']} won by {10 - s['wickets']} wickets"
    if s["runs"] == s["target"] - 1:
        return "Match tied"
    return f"{TEAMS[s['bowling']]['name']} won by {s['target'] - 1 - s['runs']} runs"


def _roll(rng: random.Random) -> tuple[str | None, int, bool]:
    r = rng.random()
    if r < WIDE_P:
        return "wide", 0, False
    if r < WIDE_P + NOBALL_P:
        return "noball", rng.choices(RUN_VALUES, RUN_WEIGHTS)[0], False
    if rng.random() < WICKET_P:
        return None, 0, True
    return None, rng.choices(RUN_VALUES, RUN_WEIGHTS)[0], False


def next_delivery(state: dict, rng: random.Random, roll: tuple | None = None) -> tuple[dict, dict]:
    s = dict(state)
    players = TEAMS[s["batting"]]["players"]
    extra_type, runs_bat, wicket = roll or _roll(rng)
    legal = extra_type is None
    over = s["legal_balls"] // 6 + 1
    batter, non_striker = players[s["striker"]], players[s["non_striker"]]
    extras = 1 if extra_type else 0
    total = runs_bat + extras
    s["runs"] += total
    s["legal_balls"] += 1 if legal else 0
    dismissed = None
    if wicket:
        s["wickets"] += 1
        dismissed = batter
        if s["wickets"] < 10:
            s["striker"], s["next_batter"] = s["next_batter"], s["next_batter"] + 1
    if runs_bat % 2:
        s["striker"], s["non_striker"] = s["non_striker"], s["striker"]
    ball_in_over = s["legal_balls"] - (over - 1) * 6
    if legal and ball_in_over == 6:
        s["striker"], s["non_striker"] = s["non_striker"], s["striker"]
    ended = s["wickets"] >= 10 or s["legal_balls"] >= MAX_LEGAL_BALLS or (
        s["innings"] == 2 and s["runs"] >= s["target"])
    ball = {
        "game": s["game"], "innings": s["innings"], "batting_team": s["batting"], "bowling_team": s["bowling"],
        "over": over, "ball_in_over": ball_in_over, "legal": legal, "batter": batter, "non_striker": non_striker,
        "bowler": bowler_for(s["bowling"], over), "runs_bat": runs_bat, "extras": extras, "extra_type": extra_type,
        "runs": total, "wicket": wicket, "wicket_kind": rng.choice(WICKET_KINDS) if wicket else None,
        "dismissed": dismissed, "innings_complete": ended, "result": None,
        "score": {"runs": s["runs"], "wickets": s["wickets"], "legal_balls": s["legal_balls"],
                  "overs": overs_text(s["legal_balls"]), "run_rate": run_rate(s["runs"], s["legal_balls"]),
                  "target": s["target"]},
    }
    if not ended:
        return ball, s
    if s["innings"] == 1:
        return ball, innings_state(s["game"], 2, s["bowling"], target=s["runs"] + 1)
    ball["result"] = _result(s)
    return ball, new_game(s["game"] + 1)

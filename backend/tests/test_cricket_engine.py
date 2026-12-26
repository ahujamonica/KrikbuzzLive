"""Unit tests for the pure T20 engine (no server needed)."""
import random
from cricket import MAX_LEGAL_BALLS, innings_state, new_game, next_delivery, overs_text, run_rate

RNG = random.Random(7)


def test_overs_and_run_rate_helpers():
    assert overs_text(0) == "0.0" and overs_text(15) == "2.3" and overs_text(120) == "20.0"
    assert run_rate(0, 0) == 0.0 and run_rate(30, 18) == 10.0


def test_wide_and_noball_do_not_count_as_legal_balls():
    s = new_game(1)
    b, s = next_delivery(s, RNG, roll=("wide", 0, False))
    assert not b["legal"] and b["extras"] == 1 and s["legal_balls"] == 0 and s["runs"] == 1
    b, s = next_delivery(s, RNG, roll=("noball", 4, False))
    assert b["runs"] == 5 and s["legal_balls"] == 0 and b["score"]["overs"] == "0.0"
    b, s = next_delivery(s, RNG, roll=(None, 1, False))
    assert b["legal"] and b["score"] == {"runs": 7, "wickets": 0, "legal_balls": 1, "overs": "0.1",
                                         "run_rate": 42.0, "target": None}


def test_strike_rotation_and_over_end():
    s = new_game(1)
    b, s = next_delivery(s, RNG, roll=(None, 1, False))
    assert (s["striker"], s["non_striker"]) == (1, 0)
    for _ in range(5):
        b, s = next_delivery(s, RNG, roll=(None, 0, False))
    assert b["ball_in_over"] == 6 and b["over"] == 1 and (s["striker"], s["non_striker"]) == (0, 1)
    b, _ = next_delivery(s, RNG, roll=(None, 0, False))
    assert b["over"] == 2 and b["ball_in_over"] == 1


def test_wicket_brings_next_batter():
    b, s = next_delivery(new_game(1), RNG, roll=(None, 0, True))
    assert b["wicket"] and b["dismissed"] == b["batter"] and s["wickets"] == 1 and s["striker"] == 2


def test_innings_ends_at_120_legal_balls_and_sets_target():
    s = new_game(1)
    for i in range(MAX_LEGAL_BALLS):
        b, s = next_delivery(s, RNG, roll=(None, 1, False))
    assert b["innings_complete"] and b["score"]["overs"] == "20.0"
    assert s["innings"] == 2 and s["target"] == 121 and s["legal_balls"] == 0 and s["batting"] == "AUS"


def test_all_out_ends_innings():
    s = new_game(1)
    for _ in range(10):
        b, s = next_delivery(s, RNG, roll=(None, 0, True))
    assert b["innings_complete"] and b["score"]["wickets"] == 10 and s["innings"] == 2


def test_chase_ends_game_and_loops_to_next_game():
    s = innings_state(1, 2, "AUS", target=5)
    b, s = next_delivery(s, RNG, roll=(None, 6, False))
    assert b["innings_complete"] and b["result"] == "Australia won by 10 wickets"
    assert s["game"] == 2 and s["innings"] == 1 and s["runs"] == 0


def test_random_game_is_consistent():
    s, rng, seen, games = new_game(1), random.Random(1), set(), 0
    while games < 3:
        b, s = next_delivery(s, rng)
        seen.add(b["extra_type"]) if b["extra_type"] else None
        seen.add("wicket") if b["wicket"] else None
        assert b["score"]["legal_balls"] <= MAX_LEGAL_BALLS and b["score"]["wickets"] <= 10
        games += 1 if b["result"] else 0
    assert {"wide", "noball", "wicket"} <= seen

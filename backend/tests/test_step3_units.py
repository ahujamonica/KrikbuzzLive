"""Unit tests for step 3 logic: prediction windows/scoring, moderation word list, commentary + ask guards."""
import random
from commentary import template_line, valid_line
from cricket import new_game, next_delivery
from llm import numbers_in
from moderation import wordlist_hit
from predictions import bucket_for, points_for, upcoming_over
from ask import REFUSAL, grounded, rule_answer
from stats import facts_for_game

RNG = random.Random(3)


def _ball(roll, state, seq=1):
    b, nxt = next_delivery(state, RNG, roll=roll)
    return {**b, "seq": seq, "state": nxt}, nxt


def test_buckets_and_points():
    assert [bucket_for(r) for r in (0, 5, 6, 10, 11, 30)] == ["0-5", "0-5", "6-10", "6-10", "11+", "11+"]
    assert points_for("6-10", 8) == 10 and points_for("0-5", 8) == 3 and points_for("11+", 8) == 3
    assert points_for("0-5", 12) == 0 and points_for("11+", 2) == 0


def test_upcoming_over_stays_open_during_current_over():
    assert upcoming_over(None) == {"game": 1, "innings": 1, "over": 1}
    b, s = _ball((None, 1, False), new_game(1))
    assert upcoming_over(b) == {"game": 1, "innings": 1, "over": 2}  # over 1 in progress -> predict over 2
    for _ in range(5):
        b, s = _ball((None, 0, False), s)
    assert b["ball_in_over"] == 6
    assert upcoming_over(b) == {"game": 1, "innings": 1, "over": 2}  # over 2 not started yet
    b, s = _ball(("wide", 0, False), s)  # a wide starts over 2 -> it locks
    assert upcoming_over(b) == {"game": 1, "innings": 1, "over": 3}


def test_upcoming_over_in_last_over_points_to_next_innings_or_game():
    s = {**new_game(1), "legal_balls": 114}
    b, _ = _ball((None, 0, False), s)
    assert b["over"] == 20 and upcoming_over(b) == {"game": 1, "innings": 2, "over": 1}
    s = {**new_game(1), "innings": 2, "legal_balls": 114, "target": 500}
    b, _ = _ball((None, 0, False), s)
    assert upcoming_over(b) == {"game": 2, "innings": 1, "over": 1}


def test_wordlist_blocks_english_hindi_hinglish_and_disguises():
    for bad in ["you are a f*cking idiot", "FUUUCK", "tu chutiya hai", "madarchod", "b h e n c h o d", "bsdk",
                "तू चूतिया है", "ch00tiya", "teri maa ki"]:
        assert wordlist_hit(bad), bad
    for ok in ["what a shot!", "Kohli is killing it", "dhoni ne maar diya six", "Scunthorpe fan here", "class innings"]:
        assert not wordlist_hit(ok), ok


def test_commentary_guard_rejects_invented_numbers():
    b = {"runs_bat": 4, "runs": 4}
    assert valid_line("Driven beautifully for FOUR!", b)
    assert valid_line("Kohli finds the rope, 4 runs", b)
    assert not valid_line("That takes India to 150 for 2", b)
    assert not valid_line("x" * 200, b) and not valid_line(None, b)


def test_template_lines_use_ball_data():
    b, _ = _ball((None, 6, False), new_game(1), seq=7)
    assert b["batter"] in template_line(b) and "SIX" in template_line(b)
    w, _ = _ball((None, 0, True), new_game(1), seq=8)
    assert w["dismissed"] in template_line(w)


def test_numbers_and_grounding():
    assert numbers_in("RR 4.50 after 12.0 overs, 7 runs") == {"4.5", "12", "7"}
    facts = ["F1: Top scorer so far: R Sharma with 34 runs.", "F2: Innings 1 (in progress): India 80/2 in 9.3 overs."]
    assert grounded("R Sharma leads with 34 runs.", ["F1"], facts)
    assert not grounded("R Sharma leads with 43 runs.", ["F1"], facts)
    assert not grounded("India are 80/2.", [], facts)


def test_facts_and_rule_answers_from_real_balls():
    s, balls = new_game(1), []
    for i, roll in enumerate([(None, 4, False), (None, 6, False), (None, 0, True), ("wide", 0, False), (None, 1, False)]):
        b, s = next_delivery(s, RNG, roll=roll)
        balls.append({**b, "seq": i + 1})
    facts = facts_for_game(balls)
    assert any("R Sharma (India): 10 runs off 3 balls, 1 fours, 1 sixes, out" in f for f in facts)
    assert "10 runs" in rule_answer("who is the top scorer?", facts)
    assert rule_answer("what's the weather tomorrow?", facts) == REFUSAL

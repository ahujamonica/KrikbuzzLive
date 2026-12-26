"""Innings summary: highlights computed in code; AI text must only reuse numbers from those facts."""
import random
from cricket import new_game, next_delivery
from summaries import _grounded, compute


def _innings():
    rng, s, balls, seq = random.Random(5), new_game(1), [], 0
    while True:
        b, s = next_delivery(s, rng)
        seq += 1
        balls.append({**b, "seq": seq})
        if b["innings_complete"]:
            return balls


def test_compute_highlights_match_ball_data():
    balls = _innings()
    s = compute(balls)
    assert s["score"] == balls[-1]["score"] and len(s["highlights"]) == 3
    runs = {}
    for b in balls:
        runs[b["batter"]] = runs.get(b["batter"], 0) + b["runs_bat"]
    top = max(runs.values())
    assert f" {top} off " in s["highlights"][0]
    per_over = {}
    for b in balls:
        per_over[b["over"]] = per_over.get(b["over"], 0) + b["runs"]
    assert s["highlights"][2].endswith(f"went for {max(per_over.values())} runs.")
    assert s["headline"].endswith(f"Target {balls[-1]['score']['runs'] + 1}.")


def test_grounding_rejects_new_numbers():
    facts = "HEADLINE: India 150/6 in 20.0 overs.\nHIGHLIGHT 1: Top scorer: R Sharma 54 off 38 balls."
    assert _grounded(["India post 150/6 from their 20 overs.", "Sharma's 54 off 38 led the way."], facts)
    assert not _grounded(["India post 160/6."], facts)
    assert not _grounded([None], facts)

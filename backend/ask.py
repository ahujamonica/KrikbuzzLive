"""Ask the match: code builds facts from the DB, the LLM only rephrases them, and a number guard rejects anything else."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
import llm
from auth import get_current_user
from db import db
from models import UserDoc
from ratelimit import SlidingWindowLimiter
from stats import facts_for_game

router = APIRouter(prefix="/matches", tags=["ask"])
REFUSAL = "Sorry, I can't answer that from this match's data. Try asking about the score, top scorer, wickets, sixes or a player."
ASK_LIMIT, ASK_WINDOW = 5, 60
_limiter = SlidingWindowLimiter(ASK_LIMIT, ASK_WINDOW)

SYSTEM = (
    "You answer fan questions about a live cricket match using ONLY the numbered FACTS given. "
    "Rules: never calculate, estimate or invent anything; copy numbers exactly as written in the facts; "
    "if the facts do not contain the answer (predictions, history, weather, other matches, opinions, future), "
    "set answerable to false. Reply in at most 2 short sentences. "
    "Return JSON: {\"answerable\": true|false, \"answer\": \"...\", \"facts_used\": [\"F1\", ...]}."
)

RULES = [  # offline fallback when the AI is unavailable: keyword -> fact regex
    (r"top scorer|most runs|highest score", "Top scorer"),
    (r"wicket.?taker|most wickets|best bowl", "Most wickets"),
    (r"six", "Most sixes"),
    (r"\bscore\b|how many runs|what.?s the score|run rate", r"Innings \d \("),
    (r"need|target|chase", "Chase"),
    (r"result|who won", "Result"),
    (r"crease|batting now|who is batting|bowling now", "At the crease"),
]


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=300)


def rule_answer(question: str, facts: list[str]) -> str:
    q = question.lower()
    for pattern, prefix in RULES:
        if re.search(pattern, q):
            hits = [f.split(": ", 1)[1] for f in facts if re.match(prefix, f.split(": ", 1)[1])]
            if hits:
                return " ".join(hits[-2:])
    for f in facts:
        body = f.split(": ", 1)[1]
        m = re.search(r"batter (.+?) \(", body)
        if m and m.group(1).lower() in q:
            return body
    return REFUSAL


def grounded(answer: str, used: list[str], facts: list[str]) -> bool:
    source = " ".join(f for f in facts if f.split(":")[0] in used) if used else ""
    return bool(source) and llm.numbers_in(answer) <= llm.numbers_in(source)


def _rate_limit(user_id: str) -> None:
    if not _limiter.hit(user_id):
        raise HTTPException(429, f"Ask limit: {ASK_LIMIT} questions per minute")


@router.post("/{match_id}/ask")
async def ask(match_id: str, body: AskIn, user: UserDoc = Depends(get_current_user)):
    if not await db.matches.find_one({"_id": match_id}, {"_id": 1}):
        raise HTTPException(404, "Match not found")
    _rate_limit(user.id)
    last = await db.balls.find_one({"match_id": match_id}, {"game": 1}, sort=[("seq", -1)])
    if not last:
        return {"answer": "The match hasn't started yet, so there is no data to answer from.", "source": "rules", "facts": []}
    balls = await db.balls.find({"match_id": match_id, "game": last["game"]}, {"_id": 0, "state": 0}).sort("seq", 1).to_list(400)
    facts = facts_for_game(balls)
    out = await llm.complete_json("ask", SYSTEM, "FACTS:\n" + "\n".join(facts) + f"\n\nQUESTION: {body.question}",
                                  max_tokens=200, wait=6, read_timeout=10, retry=True)
    if out and out.get("answerable") is False:
        return {"answer": REFUSAL, "source": "refusal", "facts": []}
    if out and isinstance(out.get("answer"), str):
        used = [u for u in out.get("facts_used", []) if isinstance(u, str)]
        if grounded(out["answer"], used, facts):
            return {"answer": out["answer"].strip(), "source": "ai", "facts": [f for f in facts if f.split(":")[0] in used]}
    answer = rule_answer(body.question, facts)
    return {"answer": answer, "source": "refusal" if answer == REFUSAL else "rules", "facts": []}

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from auth import get_current_user
from db import db
from hub import hub
from models import UserDoc
from moderation import moderate
from ratelimit import SlidingWindowLimiter

router = APIRouter(prefix="/matches", tags=["chat"])
CHAT_LIMIT, CHAT_WINDOW = 5, 10.0
_limiter = SlidingWindowLimiter(CHAT_LIMIT, CHAT_WINDOW)


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=280)

    @field_validator("text")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message must not be blank")
        return v


def chat_out(doc: dict) -> dict:
    return {"type": "chat", "id": str(doc["_id"]), "match_id": doc["match_id"], "user_id": doc["user_id"],
            "name": doc["name"], "role": doc["role"], "text": doc["text"], "ts": doc["ts"]}


async def _match_exists(match_id: str) -> None:
    if not await db.matches.find_one({"_id": match_id}, {"_id": 1}):
        raise HTTPException(404, "Match not found")


@router.post("/{match_id}/chat", status_code=201)
async def post_chat(match_id: str, body: ChatIn, user: UserDoc = Depends(get_current_user)):
    await _match_exists(match_id)
    if not _limiter.hit(user.id):
        raise HTTPException(429, f"Slow down: max {CHAT_LIMIT} messages per {int(CHAT_WINDOW)} seconds")
    verdict = await moderate(body.text)
    if verdict["blocked"]:
        raise HTTPException(422, "Message blocked by moderation: please keep the chat respectful")
    doc = {"match_id": match_id, "user_id": user.id, "name": user.name, "role": user.role, "text": body.text,
           "moderated_by": verdict["by"], "ts": datetime.now(timezone.utc).isoformat()}
    res = await db.chat.insert_one(doc)
    doc["_id"] = res.inserted_id
    msg = chat_out(doc)
    hub.publish(match_id, msg)
    return msg


@router.get("/{match_id}/chat")
async def list_chat(match_id: str, limit: int = Query(50, ge=1, le=200)):
    await _match_exists(match_id)
    docs = await db.chat.find({"match_id": match_id, "hidden": {"$ne": True}}).sort("ts", -1).to_list(limit)
    return {"messages": [chat_out(d) for d in reversed(docs)]}

"""Own-key LLM client (Groq or Gemini, OpenAI-compatible) with a persisted daily budget and RPM limiter."""
import asyncio
import json
import logging
import os
import re
import time
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo
import httpx
from db import db

logger = logging.getLogger(__name__)

ENDPOINTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
}
PROVIDER = os.environ["LLM_PROVIDER"].lower()
MODEL = os.environ["LLM_MODEL"]
RPM = int(os.environ["LLM_RPM"])
RPD = int(os.environ["LLM_RPD"])
COMMENTARY_SHARE = 0.6  # commentary may use at most 60% of the daily calls; chat moderation + ask keep the rest
COMMENTARY_RPM_HEADROOM = 4  # commentary never takes the last few per-minute slots
QUOTA_TZ = ZoneInfo("America/Los_Angeles")  # free-tier daily quotas reset at Pacific midnight
TIMEOUT = httpx.Timeout(connect=5.0, read=15.0, write=10.0, pool=5.0)

_client: httpx.AsyncClient | None = None
_lock = asyncio.Lock()  # one call in flight: friendly to free-tier concurrency limits
_minute: deque[float] = deque()
_cooldown_until = 0.0


def _client_get() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=TIMEOUT)
    return _client


async def aclose() -> None:
    if _client:
        await _client.aclose()


def _day() -> str:
    return datetime.now(QUOTA_TZ).strftime("%Y-%m-%d")


async def usage() -> dict:
    doc = await db.llm_usage.find_one({"_id": _day()}) or {}
    calls = doc.get("calls", 0)
    return {"provider": PROVIDER, "model": MODEL, "configured": bool(os.environ.get("LLM_API_KEY")),
            "day": _day(), "calls_today": calls, "daily_cap": RPD, "commentary_daily_cap": int(RPD * COMMENTARY_SHARE),
            "per_minute_cap": RPM, "by_kind": doc.get("by_kind", {}), "errors_today": doc.get("errors", 0),
            "errors_by_kind": doc.get("errors_by_kind", {}),
            "cooling_down": time.monotonic() < _cooldown_until}


def _minute_count() -> int:
    now = time.monotonic()
    while _minute and now - _minute[0] > 60:
        _minute.popleft()
    return len(_minute)


async def _allowed(kind: str) -> bool:
    if not os.environ.get("LLM_API_KEY") or time.monotonic() < _cooldown_until:
        return False
    doc = await db.llm_usage.find_one({"_id": _day()}) or {}
    if kind == "commentary":
        return (_minute_count() < RPM - COMMENTARY_RPM_HEADROOM
                and doc.get("by_kind", {}).get("commentary", 0) < int(RPD * COMMENTARY_SHARE)
                and doc.get("calls", 0) < RPD)
    return _minute_count() < RPM and doc.get("calls", 0) < RPD


async def _count(kind: str, error: bool = False) -> None:
    # Failures go to separate counters so a provider outage can't use up the daily cap;
    # every attempt still takes a per-minute slot, so errors can't cause rapid retries.
    inc = {"errors": 1, f"errors_by_kind.{kind}": 1} if error else {"calls": 1, f"by_kind.{kind}": 1}
    await db.llm_usage.update_one({"_id": _day()}, {"$inc": inc}, upsert=True)


def _parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


async def complete_json(kind: str, system: str, user: str, max_tokens: int, wait: float = 0,
                        read_timeout: float = 15.0, retry: bool = False) -> dict | None:
    """Returns parsed JSON, or None when the budget, rate limit, key or provider says no (callers fall back)."""
    global _cooldown_until
    try:
        await asyncio.wait_for(_lock.acquire(), timeout=wait) if wait else await _lock.acquire()
    except asyncio.TimeoutError:
        return None
    try:
        if not await _allowed(kind):
            return None
        body = {"model": MODEL, "temperature": 0.4, "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if PROVIDER == "groq":
            body["reasoning_effort"] = "low"
        attempts = 2 if retry else 1  # optional quick retry on provider overload
        for attempt in range(attempts):
            _minute.append(time.monotonic())
            try:
                r = await _client_get().post(ENDPOINTS[PROVIDER], json=body, timeout=httpx.Timeout(
                    connect=5.0, read=read_timeout, write=10.0, pool=5.0),
                    headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})
            except httpx.HTTPError as exc:
                await _count(kind, error=True)
                logger.warning("llm %s transport error: %s", kind, type(exc).__name__)
                return None
            if r.status_code < 500 or attempt == attempts - 1 or _minute_count() >= RPM:
                break
            await _count(kind, error=True)
            await asyncio.sleep(0.6)
        if r.status_code == 429:
            after = r.headers.get("retry-after")
            _cooldown_until = time.monotonic() + (float(after) if after and after.replace(".", "").isdigit() else 30)
        if r.status_code >= 400:
            await _count(kind, error=True)
            logger.warning("llm %s failed: HTTP %s", kind, r.status_code)
            if r.status_code in (401, 403):
                _cooldown_until = time.monotonic() + 300
            return None
        await _count(kind)
        try:
            return _parse_json(r.json()["choices"][0]["message"]["content"] or "")
        except (ValueError, KeyError, IndexError, TypeError):
            return None
    finally:
        _lock.release()


NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in NUM_RE.findall(text)}

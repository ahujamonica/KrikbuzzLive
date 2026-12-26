"""Failed logins are limited per email + IP; successful logins never are. Failed AI calls are counted apart
from the daily cap but still use per-minute slots."""
import asyncio
import os
import time
import uuid
import requests
from motor.motor_asyncio import AsyncIOMotorClient
import llm
from tests.test_auth_roles import API

PW = "Passw0rd!x"


def _signup():
    email = f"lock_{uuid.uuid4().hex[:8]}@example.com"
    assert requests.post(f"{API}/auth/signup", json={"email": email, "password": PW, "name": "Lock"}, timeout=15).status_code == 201
    return email


def _login(email, pw):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=15)


def test_repeated_failed_logins_are_limited_per_email():
    email = _signup()
    codes = [_login(email, "wrong-password").status_code for _ in range(5)]
    assert codes == [401] * 5
    r = _login(email, "wrong-password")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    assert _login(email, PW).status_code == 429  # locked out for this email + IP until the window passes
    other = _signup()
    assert _login(other, PW).status_code == 200  # other accounts from the same IP are unaffected


def test_successful_logins_are_never_limited_and_reset_failures():
    email = _signup()
    assert all(_login(email, PW).status_code == 200 for _ in range(15))
    for _ in range(4):
        assert _login(email, "wrong-password").status_code == 401
    assert _login(email, PW).status_code == 200  # success clears the failure count
    for _ in range(4):
        assert _login(email, "wrong-password").status_code == 401
    assert _login(email, PW).status_code == 200


class _Resp:
    def __init__(self, status):
        self.status_code, self.headers = status, {}


class _FakeClient:
    def __init__(self, status):
        self.status, self.posts = status, 0

    async def post(self, *a, **k):
        self.posts += 1
        return _Resp(self.status)


async def _llm_errors_scenario():
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    tdb = client[f"{os.environ['DB_NAME']}_llm_test"]
    orig = (llm.db, llm._client, os.environ.get("LLM_API_KEY"))
    llm.db, llm._client = tdb, _FakeClient(503)
    os.environ.setdefault("LLM_API_KEY", "test-key-not-real")
    llm._minute.clear()
    try:
        await tdb.llm_usage.delete_many({"_id": llm._day()})
        assert await llm.complete_json("ask", "s", "u", 10, retry=True) is None
        doc = await tdb.llm_usage.find_one({"_id": llm._day()})
        assert doc.get("calls", 0) == 0 and doc["errors"] == 2 and doc["errors_by_kind"]["ask"] == 2
        assert llm._client.posts == 2 and llm._minute_count() == 2  # both attempts used per-minute slots
        for _ in range(llm.RPM):  # fill the minute window: no further attempts may reach the provider
            llm._minute.append(time.monotonic())
        posts = llm._client.posts
        assert await llm.complete_json("moderation", "s", "u", 10) is None and llm._client.posts == posts
    finally:
        await tdb.llm_usage.delete_many({"_id": llm._day()})
        llm.db, llm._client = orig[0], orig[1]
        if orig[2] is None:
            os.environ.pop("LLM_API_KEY", None)
        llm._minute.clear()
        client.close()


def test_failed_ai_calls_counted_separately_but_rate_limited():
    asyncio.run(_llm_errors_scenario())

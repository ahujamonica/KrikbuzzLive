# Extended auth/roles tests for Krikbuzz Live step 1 (JWT expiry, hash exposure, edge cases)
import os
import time
import uuid
from pathlib import Path
import jwt
import pytest
import requests
from dotenv import dotenv_values

BASE = os.environ.get("REACT_APP_BACKEND_URL") or dotenv_values(Path(__file__).parents[2] / "frontend/.env")["REACT_APP_BACKEND_URL"]
API = f"{BASE.rstrip('/')}/api"
ENV = dotenv_values(Path(__file__).parents[1] / ".env")


def _email():
    return f"test_{uuid.uuid4().hex[:10]}@example.com"


def _signup(**kw):
    body = {"email": _email(), "password": "Passw0rd!x", "name": "TEST_Fan", **kw}
    return requests.post(f"{API}/auth/signup", json=body, timeout=15), body


@pytest.fixture(scope="module")
def admin_login():
    r = requests.post(f"{API}/auth/login", json={"email": ENV["ADMIN_EMAIL"], "password": ENV["ADMIN_PASSWORD"]}, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()


# Health: exact body
def test_health_exact():
    r = requests.get(f"{API}/health", timeout=15)
    assert r.status_code == 200 and r.json() == {"status": "ok"}


# Signup: status, user fields, jwt 7-day expiry, role claim
def test_signup_jwt_and_fields():
    r, body = _signup(role="admin")
    assert r.status_code == 201, r.text
    d = r.json()
    assert set(d["user"].keys()) == {"id", "email", "name", "role", "created_at"}
    assert d["user"]["role"] == "fan" and d["user"]["name"] == "TEST_Fan"
    claims = jwt.decode(d["token"], options={"verify_signature": False})
    assert abs((claims["exp"] - claims["iat"]) - 7 * 86400) < 5
    assert claims["role"] == "fan"


# Signup stores email lowercase; login case-insensitive
def test_email_case_insensitive_login():
    email = f"TEST_{uuid.uuid4().hex[:8]}@Example.COM"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Passw0rd!x", "name": "TEST_Case"}, timeout=15)
    assert r.status_code == 201 and r.json()["user"]["email"] == email.lower()
    r2 = requests.post(f"{API}/auth/login", json={"email": email.upper(), "password": "Passw0rd!x"}, timeout=15)
    assert r2.status_code == 200


# Validation edge cases
@pytest.mark.parametrize("payload", [
    {"email": "a@b.com", "password": "1234567", "name": "x"},
    {"email": "a@b.com", "password": "Passw0rd!x", "name": "   "},
    {"email": "a@b.com", "password": "Passw0rd!x", "name": ""},
    {"password": "Passw0rd!x", "name": "x"},
    {"email": "a@b.com", "name": "x"},
])
def test_signup_validation_edge(payload):
    assert requests.post(f"{API}/auth/signup", json=payload, timeout=15).status_code == 422


# Exactly 8-char password accepted
def test_signup_min_password_ok():
    r, _ = _signup(password="12345678")
    assert r.status_code == 201


# Long password (>72 bytes) must not 500 (bcrypt limit)
def test_signup_long_password_no_500():
    r, body = _signup(password="A" * 100)
    assert r.status_code in (201, 422), r.status_code
    if r.status_code == 201:
        lr = requests.post(f"{API}/auth/login", json={"email": body["email"], "password": "A" * 100}, timeout=15)
        assert lr.status_code == 200
        # bcrypt truncation: a different >72 password with same first 72 chars should ideally fail
        lr2 = requests.post(f"{API}/auth/login", json={"email": body["email"], "password": "A" * 72 + "B" * 28}, timeout=15)
        print("truncation login status:", lr2.status_code)


# Login: unknown email -> 401, wrong password -> 401, detail message
def test_login_unknown_and_wrong():
    r = requests.post(f"{API}/auth/login", json={"email": _email(), "password": "whatever1"}, timeout=15)
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password"
    r2 = requests.post(f"{API}/auth/login", json={"email": ENV["ADMIN_EMAIL"], "password": "wrongpass1"}, timeout=15)
    assert r2.status_code == 401


# Token tampering / expired / wrong scheme
def test_tampered_and_expired_tokens():
    r, _ = _signup()
    tok = r.json()["token"]
    claims = jwt.decode(tok, options={"verify_signature": False})
    forged = jwt.encode({**claims, "role": "admin"}, "wrong-secret", algorithm="HS256")
    assert requests.get(f"{API}/admin/users", headers={"Authorization": f"Bearer {forged}"}, timeout=15).status_code == 401
    expired = jwt.encode({"sub": claims["sub"], "role": "fan", "iat": int(time.time()) - 100, "exp": int(time.time()) - 10}, ENV["JWT_SECRET"], algorithm="HS256")
    assert requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {expired}"}, timeout=15).status_code == 401
    assert requests.get(f"{API}/auth/me", headers={"Authorization": f"Basic {tok}"}, timeout=15).status_code == 401
    none_alg = jwt.encode({**claims, "role": "admin"}, None, algorithm="none")
    assert requests.get(f"{API}/admin/users", headers={"Authorization": f"Bearer {none_alg}"}, timeout=15).status_code == 401


# Admin login, /me, admin users list never leaks hash
def test_admin_flow(admin_login):
    assert admin_login["user"]["role"] == "admin" and admin_login["user"]["email"] == "admin@krikbuzz.live"
    h = {"Authorization": f"Bearer {admin_login['token']}"}
    me = requests.get(f"{API}/auth/me", headers=h, timeout=15)
    assert me.status_code == 200 and me.json()["role"] == "admin"
    users = requests.get(f"{API}/admin/users", headers=h, timeout=15)
    assert users.status_code == 200
    txt = users.text
    assert "password_hash" not in txt and "$2b$" not in txt and "_id" not in txt


# Admin route without token -> 401
def test_admin_requires_auth():
    assert requests.get(f"{API}/admin/users", timeout=15).status_code == 401

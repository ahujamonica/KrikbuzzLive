"""Contract tests for health, auth and roles. Run: API_BASE_URL=https://... pytest backend/tests -q"""
import os
import uuid
from pathlib import Path
import pytest
import requests
from dotenv import dotenv_values

BASE = os.environ.get("API_BASE_URL") or dotenv_values(Path(__file__).parents[2] / "frontend/.env")["REACT_APP_BACKEND_URL"]
API = f"{BASE.rstrip('/')}/api"
ENV = dotenv_values(Path(__file__).parents[1] / ".env")


def signup(email=None, password="Passw0rd!x", name="Test Fan", **extra):
    email = email or f"fan_{uuid.uuid4().hex[:10]}@example.com"
    return requests.post(f"{API}/auth/signup", json={"email": email, "password": password, "name": name, **extra}, timeout=15), email


def auth_h(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ENV["ADMIN_EMAIL"], "password": ENV["ADMIN_PASSWORD"]}, timeout=15)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "admin"
    return r.json()["token"]


def test_health():
    r = requests.get(f"{API}/health", timeout=15)
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_signup_returns_token_and_fan_user():
    r, email = signup()
    assert r.status_code in (200, 201), r.text
    body = r.json()
    assert isinstance(body["token"], str) and body["token"]
    assert body["user"]["email"] == email and body["user"]["role"] == "fan"
    assert "password" not in body["user"] and "password_hash" not in body["user"]


def test_signup_cannot_self_assign_admin():
    r, _ = signup(role="admin")
    assert r.status_code in (200, 201) and r.json()["user"]["role"] == "fan"


def test_duplicate_signup_rejected():
    _, email = signup()
    r, _ = signup(email=email.upper())
    assert r.status_code == 409


@pytest.mark.parametrize("payload", [
    {"email": "bad", "password": "Passw0rd!x", "name": "x"},
    {"email": "a@b.com", "password": "short", "name": "x"},
    {"email": "a@b.com", "password": "Passw0rd!x"},
])
def test_signup_validation(payload):
    assert requests.post(f"{API}/auth/signup", json=payload, timeout=15).status_code == 422


def test_login_and_me():
    _, email = signup(password="Secret#123")
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "Secret#123"}, timeout=15)
    assert r.status_code == 200 and r.json()["user"]["email"] == email
    me = requests.get(f"{API}/auth/me", headers=auth_h(r.json()["token"]), timeout=15)
    assert me.status_code == 200 and me.json()["role"] == "fan"


def test_login_wrong_password():
    _, email = signup()
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "wrong-pass"}, timeout=15)
    assert r.status_code == 401


def test_me_requires_valid_token():
    assert requests.get(f"{API}/auth/me", timeout=15).status_code == 401
    assert requests.get(f"{API}/auth/me", headers=auth_h("garbage"), timeout=15).status_code == 401


def test_admin_route_forbidden_for_fan():
    r, _ = signup()
    resp = requests.get(f"{API}/admin/users", headers=auth_h(r.json()["token"]), timeout=15)
    assert resp.status_code == 403


def test_admin_route_allowed_for_admin(admin_token):
    resp = requests.get(f"{API}/admin/users", headers=auth_h(admin_token), timeout=15)
    assert resp.status_code == 200 and isinstance(resp.json()["users"], list)

"""Authentication (washeej/api/auth.py): standalone app, no engine. SYNTHETIC DEMO PRODUCT."""
import json
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from washeej.api import auth


def make(tmp_path, enabled=True, demo=False):
    app = FastAPI()
    users = tmp_path / "users.json"
    auth.add_user(users, "rm@example.test", "Test RM", "correct-horse-battery")
    a = auth.install(app, enabled=enabled, demo=demo, users=users, secret=b"k" * 32)

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    @app.post("/api/act")
    def act():
        return {"done": True}

    @app.get("/cases/ALM-1/report.pdf")
    def rep():
        return {"pdf": True}

    @app.get("/login")
    def page():
        return {"page": True}

    return TestClient(app, base_url="http://testserver"), a


def login(c, pw="correct-horse-battery", email="rm@example.test"):
    return c.post("/api/auth/login", json={"email": email, "password": pw})


def test_disabled_by_default_changes_nothing(tmp_path):
    c, _ = make(tmp_path, enabled=False)
    assert c.get("/api/ping").status_code == 200 and c.get("/cases/ALM-1/report.pdf").status_code == 200
    m = c.get("/api/auth/me").json()
    assert m["auth_required"] is False and m["authenticated"] is True


def test_enabled_protects_api_and_reports_but_not_the_page_or_auth(tmp_path):
    c, _ = make(tmp_path)
    assert c.get("/api/ping").status_code == 401
    assert c.get("/cases/ALM-1/report.pdf").status_code == 401
    assert c.get("/login").status_code == 200
    m = c.get("/api/auth/me").json()
    assert m["auth_required"] and not m["authenticated"] and m["user"] is None


def test_login_sets_httponly_cookie_and_opens_the_api_then_logout_closes_it(tmp_path):
    c, _ = make(tmp_path)
    r = login(c)
    assert r.status_code == 200 and r.json()["user"]["email"] == "rm@example.test"
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc
    assert c.get("/api/ping").status_code == 200 and c.get("/cases/ALM-1/report.pdf").status_code == 200
    assert c.get("/api/auth/me").json()["user"]["name"] == "Test RM"
    c.post("/api/auth/logout")
    assert c.get("/api/ping").status_code == 401


def test_wrong_password_and_unknown_user_look_the_same(tmp_path):
    c, _ = make(tmp_path)
    a, b = login(c, pw="nope"), login(c, email="nobody@example.test")
    assert a.status_code == b.status_code == 401 and a.json() == b.json() == {"error": "invalid_credentials"}


def test_repeated_failures_are_rate_limited_and_a_good_login_is_blocked_too(tmp_path):
    c, _ = make(tmp_path)
    for _ in range(auth.MAX_FAILURES):
        assert login(c, pw="bad").status_code == 401
    r = login(c)
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0


def test_demo_access_is_refused_unless_enabled_and_is_labelled_demo(tmp_path):
    c, _ = make(tmp_path, demo=False)
    assert c.post("/api/auth/demo").status_code == 403 and c.get("/api/auth/me").json()["demo_available"] is False
    c2, _ = make(tmp_path, demo=True)
    assert c2.get("/api/auth/me").json()["demo_available"] is True
    r = c2.post("/api/auth/demo")
    assert r.status_code == 200 and r.json()["user"]["demo"] is True
    assert c2.get("/api/ping").status_code == 200 and c2.get("/api/auth/me").json()["user"]["demo"] is True


def test_tampered_or_expired_cookie_is_rejected(tmp_path):
    c, a = make(tmp_path)
    login(c)
    tok = c.cookies.get(auth.COOKIE)
    c.cookies.clear(); c.cookies.set(auth.COOKIE, tok[:-2] + ("AA" if not tok.endswith("AA") else "BB"))
    assert c.get("/api/ping").status_code == 401
    c.cookies.clear(); c.cookies.set(auth.COOKIE, a.sign({"u": "x", "n": "x", "r": "rm", "d": False, "exp": int(time.time()) - 5}))
    assert c.get("/api/ping").status_code == 401
    other = auth.Auth(True, False, tmp_path / "users.json", secret=b"z" * 32)     # signed with another key
    c.cookies.clear(); c.cookies.set(auth.COOKIE, other.sign({"u": "x", "n": "x", "r": "rm", "d": False, "exp": int(time.time()) + 999}))
    assert c.get("/api/ping").status_code == 401


def test_passwords_are_stored_only_as_salted_hashes(tmp_path):
    c, a = make(tmp_path)
    raw = (tmp_path / "users.json").read_text(encoding="utf-8")
    assert "correct-horse-battery" not in raw and "scrypt$" in raw
    users = json.loads(raw)
    h2 = auth.hash_password("correct-horse-battery")
    assert h2 != users["rm@example.test"]["pw"]                                   # fresh salt each time
    assert auth.verify_password("correct-horse-battery", users["rm@example.test"]["pw"]) and not auth.verify_password("x", users["rm@example.test"]["pw"])


def test_account_creation_rules(tmp_path):
    p = tmp_path / "u.json"
    with pytest.raises(ValueError):
        auth.add_user(p, "a@b.test", "A", "short")
    with pytest.raises(ValueError):
        auth.add_user(p, "not-an-email", "A", "long-enough-password")


def test_cross_origin_state_change_is_refused(tmp_path):
    c, _ = make(tmp_path)
    login(c)
    assert c.post("/api/act", headers={"Origin": "http://evil.example"}).status_code == 403
    assert c.post("/api/act", headers={"Origin": "http://testserver"}).status_code == 200
    assert c.post("/api/act").status_code == 200                                    # no Origin header (same-origin tools, tests)

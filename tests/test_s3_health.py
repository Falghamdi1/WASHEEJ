"""Stage 3 slice b: health and readiness endpoints and one structured access-log line per request. SYNTHETIC DATA.

`/api/health` says the process answers; `/api/ready` says the engine is loaded and, in platform mode, the database
answers. Both work without sign-in and reveal no data. The access log holds method, path, status, duration and a
pseudonymous user reference, never a query string, a body or an email address.
"""
import json
import logging

import pytest

from tests.ops_fixtures import PASSWORD, seeded, platform_url

pytest.importorskip("sqlalchemy")

KEYS = {"status", "checks"}


@pytest.fixture()
def plain():
    from fastapi.testclient import TestClient
    from washeej.api import server
    assert server.app.state.platform is None
    return TestClient(server.app)


@pytest.fixture(scope="module")
def platform(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.ops import web
    url = platform_url(tmp_path_factory.mktemp("s3_health"))
    engine, _ = seeded(url)
    engine.dispose()
    plat = web.enable(server.app, server.SIM, url)
    signed = TestClient(server.app, base_url="http://testserver")
    assert signed.post("/api/auth/login", json={"email": "supervisor@washeej.example", "password": PASSWORD}).status_code == 200
    yield dict(plat=plat, signed=signed, nobody=TestClient(server.app, base_url="http://testserver"))
    web.disable(server.app)


# ------------------------------------------------------------------------------------------------ platform mode off
def test_health_answers_without_data(plain):
    r = plain.get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_ready_reports_the_engine_and_no_database(plain):
    r = plain.get("/api/ready")
    assert r.status_code == 200 and set(r.json()) == KEYS
    assert r.json() == {"status": "ready", "checks": {"engine": "ok", "database": "off"}}


# ------------------------------------------------------------------------------------------------ platform mode on
def test_health_and_ready_need_no_sign_in_while_other_routes_do(platform):
    assert platform["nobody"].get("/api/cases").status_code == 401
    assert platform["nobody"].get("/api/health").json() == {"status": "ok"}
    r = platform["nobody"].get("/api/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready", "checks": {"engine": "ok", "database": "ok"}}


def test_ready_fails_closed_when_the_database_does_not_answer(platform, monkeypatch):
    class Down:
        def connect(self):
            raise RuntimeError("connection refused to db.internal:5432 as washeej_app")
    monkeypatch.setattr(platform["plat"], "engine", Down())
    r = platform["nobody"].get("/api/ready")
    assert r.status_code == 503 and r.json() == {"status": "not_ready", "checks": {"engine": "ok", "database": "unavailable"}}
    assert "db.internal" not in r.text and "washeej_app" not in r.text


# ------------------------------------------------------------------------------------------------ access log
def _lines(caplog) -> list[dict]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == "washeej.access"]


def test_one_json_line_per_request_without_query_body_or_email(platform, caplog):
    caplog.set_level(logging.INFO, logger="washeej.access")
    platform["signed"].get("/api/cases?customer=SECRET-QUERY")
    platform["signed"].post("/api/ops/cases/NO-SUCH-CASE/escalate", json={"note": "SECRET-BODY"})
    platform["nobody"].get("/api/cases")
    got = _lines(caplog)
    assert len(got) == 3
    for line in got:
        assert set(line) == {"ts", "method", "path", "status", "duration_ms", "user", "role"}
        assert isinstance(line["duration_ms"], float) and line["duration_ms"] >= 0
    a, b, c = got
    assert (a["method"], a["path"], a["status"], a["role"]) == ("GET", "/api/cases", 200, "supervisor")
    assert b["method"] == "POST" and b["path"] == "/api/ops/cases/NO-SUCH-CASE/escalate" and b["status"] in (403, 404)
    assert a["user"] and a["user"] == b["user"] and len(a["user"]) == 12
    assert (c["status"], c["user"], c["role"]) == (401, None, None)
    text = caplog.text
    assert "SECRET-QUERY" not in text and "SECRET-BODY" not in text and "@" not in text

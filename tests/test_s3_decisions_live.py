"""Stage 3: RM decisions survive a restart in platform mode. SYNTHETIC DATA.

Roadmap Stage 3 acceptance: "cases, decisions and actions survive restarts". In platform mode the `decisions` table is
the decision log: each decision is one row holding the exact JSON line the file log would have written, numbered per
dataset. With platform mode off nothing changes (the JSONL file; tests/test_api.py and the API snapshot cover that).
"""
import json
import threading

import pytest
import sqlalchemy as sa

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, platform_url, seeded

pytest.importorskip("sqlalchemy")
pytestmark = needs_data


@pytest.fixture()
def world(tmp_path):
    from washeej.api import server
    from washeej.ops import service, web
    from washeej.workflow import DecisionLog
    url = platform_url(tmp_path)
    engine, Session = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    jsonl = tmp_path / "decisions.jsonl"
    server.SIM.decisions = DecisionLog(jsonl)
    plat = web.enable(server.app, server.SIM, url)
    with plat.Session.begin() as s:
        service.sync_cases(s, server.SIM.engine)
    yield dict(server=server, web=web, url=url, plat=plat, jsonl=jsonl)
    if server.app.state.platform is not None:
        web.disable(server.app)
    server.SIM.engine, server.SIM.decisions = saved


def _client(server, email):
    from fastapi.testclient import TestClient
    c = TestClient(server.app, base_url="http://testserver")
    assert c.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


def _a_case(c):
    cases = c.get("/api/cases").json()["cases"]
    assert cases
    return cases[0]["case_id"]


def _rows(url):
    e = sa.create_engine(url)
    try:
        with e.connect() as conn:
            return conn.execute(sa.text("select dataset, line_no, raw, line_sha256, alert_ref, decision, rm_ref from decisions order by line_no")).all()
    finally:
        e.dispose()


def test_a_decision_is_stored_in_the_database_and_survives_a_restart(world):
    server, web = world["server"], world["web"]
    rm = _client(server, "rm008@washeej.example")
    case = _a_case(rm)
    r = rm.post(f"/api/cases/{case}/decision", json={"decision": "approve", "reason": "evidence_convincing"})
    assert r.status_code == 200, r.text
    rows = _rows(world["url"])
    assert len(rows) == 1
    row = rows[0]
    assert (row.dataset, row.line_no, row.alert_ref, row.decision, row.rm_ref) == ("team_v1", 1, case, "approve", "rm008@washeej.example")
    assert json.loads(row.raw) == {k: v for k, v in r.json().items() if k != "_i18n"}   # the line the file log would hold
    assert row.line_sha256 == __import__("hashlib").sha256(row.raw.encode("utf-8")).hexdigest()
    assert not world["jsonl"].exists()                             # nothing written to the container's file

    # restart: platform mode off and on again against the same database (a new process would do the same)
    web.disable(server.app)
    world["plat"] = web.enable(server.app, server.SIM, world["url"])
    rm = _client(server, "rm008@washeej.example")
    listed = {x["case_id"]: x["decision"] for x in rm.get("/api/cases").json()["cases"]}
    assert listed[case] == "approve"
    detail = rm.get(f"/api/cases/{case}").json()
    assert [d["decision"] for d in detail["decisions"]] == ["approve"]
    assert detail["decisions"][0]["rm_id"] == "rm008@washeej.example"


def test_a_later_decision_supersedes_and_both_are_kept(world):
    rm = _client(world["server"], "rm008@washeej.example")
    case = _a_case(rm)
    assert rm.post(f"/api/cases/{case}/decision", json={"decision": "approve", "reason": "evidence_convincing"}).status_code == 200
    assert rm.post(f"/api/cases/{case}/decision", json={"decision": "dismiss", "reason": "known_seasonal_or_one_off"}).status_code == 200
    assert [r.decision for r in _rows(world["url"])] == ["approve", "dismiss"]
    assert {x["case_id"]: x["decision"] for x in rm.get("/api/cases").json()["cases"]}[case] == "dismiss"
    assert [d["decision"] for d in rm.get(f"/api/cases/{case}").json()["decisions"]] == ["approve", "dismiss"]


def test_a_refused_decision_stores_nothing(world):
    rm = _client(world["server"], "rm008@washeej.example")
    r = rm.post(f"/api/cases/{_a_case(rm)}/decision", json={"decision": "approve", "reason": "not_a_reason"})
    assert r.status_code == 400
    assert _rows(world["url"]) == []


def test_decisions_written_at_the_same_time_each_get_their_own_number(world):
    server = world["server"]
    store = server.SIM.decisions
    rep = next(iter(server.SIM.engine.investigations.values())).report
    errors = []

    def one(i):
        try:
            store.record(rep, f"rm{i:03d}@washeej.example", "approve", "evidence_convincing")
        except Exception as err:                                   # noqa: BLE001
            errors.append(err)

    threads = [threading.Thread(target=one, args=(i,)) for i in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == []
    assert [r.line_no for r in _rows(world["url"])] == list(range(1, 9))
    assert len(store.all()) == 8


def test_imported_decisions_are_read_and_new_ones_continue_after_them(world, tmp_path):
    from washeej.ops.decisions_import import import_file
    server = world["server"]
    rep = next(iter(server.SIM.engine.investigations.values())).report
    old = tmp_path / "old" / "team_v1_decisions.jsonl"
    from washeej.workflow import DecisionLog
    DecisionLog(old).record(rep, "rm001@washeej.example", "approve", "evidence_convincing")
    with world["plat"].Session.begin() as s:
        assert import_file(s, old, "team_v1").added == 1
    server.SIM.decisions.record(rep, "rm002@washeej.example", "dismiss", "known_seasonal_or_one_off")
    assert [(r.line_no, r.rm_ref) for r in _rows(world["url"])] == [(1, "rm001@washeej.example"), (2, "rm002@washeej.example")]
    assert list(server.SIM.decisions.all().rm_id) == ["rm001@washeej.example", "rm002@washeej.example"]


def test_turning_platform_mode_off_returns_to_the_file_log(world):
    from washeej.workflow import DecisionLog
    server, web = world["server"], world["web"]
    assert type(server.SIM.decisions) is not DecisionLog                        # platform mode: the database log
    web.disable(server.app)
    assert type(server.SIM.decisions) is DecisionLog and server.SIM.decisions.path == world["jsonl"]
    assert type(server.SIM.decision_log("team_v1")) is DecisionLog              # what SIM.load() would build

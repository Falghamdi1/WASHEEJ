"""Stage 3 slice d: RM decisions from the JSONL log into the database (migration 0004). SYNTHETIC DATA.

Accept when: the import is one way and the old file is left untouched; row counts and hashes match the file; a rerun
imports nothing twice and only picks up appended lines; a changed or shortened file is refused with nothing written;
the decisions table is history (the application role can import, but not change or delete).
The application still writes the JSONL log; switching its writes to the database is a later step.
"""
import hashlib
import json
import os
import stat

import pytest
import sqlalchemy as sa

from tests.test_ops_db import ROLES_SQL, _fresh_database, postgres, url  # noqa: F401  (fixtures)

pytest.importorskip("alembic")

from washeej.ops import db                                    # noqa: E402
from washeej.ops.decisions_import import import_file          # noqa: E402
from washeej.ops.models import HISTORY_TABLES, Base           # noqa: E402
from washeej.workflow import Decision                         # noqa: E402

DATASET = "synthetic_test"


def _line(alert: str, decision: str = "approve", reason: str = "evidence_convincing", at: str = "2026-11-29T20:00:13+00:00") -> str:
    action = "DISMISSED" if decision == "dismiss" else "PB-INC-01"
    d = Decision(alert_id=alert, customer_id="CL-00038", rm_id="rm008@washeej.example", decision=decision, reason=reason,
                 final_action_id=action, report_verdict="inconclusive", report_sha256=hashlib.sha256(alert.encode()).hexdigest(),
                 generated_by="template", decided_at=at)
    return d.model_dump_json()


@pytest.fixture
def log(tmp_path):
    p = tmp_path / "decisions.jsonl"
    same = _line("ALM-00031", "dismiss", "not_material")
    p.write_bytes(("\n".join([_line("ALM-00030"), same, same, _line("ALM-00030", "edit", "wording_adjusted")]) + "\n").encode("utf-8"))
    yield p
    os.chmod(p, stat.S_IWRITE | stat.S_IREAD)                 # let the temporary folder be removed on Windows


def _read_only(p):
    os.chmod(p, stat.S_IREAD)


def _append(p, text: str):
    os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    with p.open("ab") as f:
        f.write(text.encode("utf-8"))
    _read_only(p)


def _import(url_, p, dataset=DATASET):
    e = db.make_engine(url_)
    try:
        with db.sessions(e).begin() as s:
            return import_file(s, p, dataset)
    finally:
        e.dispose()


def _rows(url_, dataset=DATASET) -> list[dict]:
    e = db.make_engine(url_)
    try:
        with e.connect() as c:
            return [dict(r._mapping) for r in c.execute(sa.text(
                "select line_no, line_sha256, raw, alert_ref, decision, report_sha256 from decisions where dataset = :d order by line_no"),
                dict(d=dataset))]
    finally:
        e.dispose()


def _fingerprint(p):
    st = p.stat()
    return p.read_bytes(), st.st_mtime_ns, st.st_size


# ------------------------------------------------------------------------------------------------ schema
def test_decisions_are_history():
    assert "decisions" in Base.metadata.tables and "decisions" in HISTORY_TABLES
    assert not [c for c in Base.metadata.tables["decisions"].foreign_keys]   # logged alerts need not be stored cases
    from washeej.ops.models import DECISION_REASONS, DECISIONS
    from washeej.workflow import REASONS
    assert set(DECISIONS) == set(REASONS) and set(DECISION_REASONS) == set(sum(REASONS.values(), []))


# ------------------------------------------------------------------------------------------------ import
def test_import_matches_the_file_and_leaves_it_untouched(url, log):  # noqa: F811
    db.upgrade(url)
    _read_only(log)
    before = _fingerprint(log)
    result = _import(url, log)
    assert _fingerprint(log) == before                        # bytes, modification time and size unchanged
    lines = log.read_text(encoding="utf-8").splitlines()
    rows = _rows(url)
    assert (result.read, result.added, result.skipped) == (4, 4, 0)
    assert [r["line_no"] for r in rows] == [1, 2, 3, 4]       # identical lines 2 and 3 are both kept
    assert [r["raw"] for r in rows] == lines
    assert all(r["line_sha256"] == hashlib.sha256(x.encode("utf-8")).hexdigest() for r, x in zip(rows, lines))
    assert hashlib.sha256(("\n".join(r["raw"] for r in rows) + "\n").encode("utf-8")).hexdigest() == \
        hashlib.sha256(log.read_bytes()).hexdigest() == result.source_sha256
    assert [r["report_sha256"] for r in rows] == [json.loads(x)["report_sha256"] for x in lines]
    assert [r["decision"] for r in rows] == ["approve", "dismiss", "dismiss", "edit"]


def test_rerun_adds_nothing_and_appended_lines_are_added_once(url, log):  # noqa: F811
    db.upgrade(url)
    _read_only(log)
    _import(url, log)
    again = _import(url, log)
    assert (again.added, again.skipped) == (0, 4) and len(_rows(url)) == 4
    _append(log, _line("ALM-00032") + "\n")
    third = _import(url, log)
    assert third.added == 1 and [r["line_no"] for r in _rows(url)] == [1, 2, 3, 4, 5]


def test_an_unfinished_last_line_waits_and_blank_lines_keep_numbering(url, tmp_path):  # noqa: F811
    db.upgrade(url)
    p = tmp_path / "d.jsonl"
    p.write_bytes((_line("A1") + "\r\n\r\n" + _line("A2") + "\r\n" + _line("A3")[:40]).encode("utf-8"))   # CRLF, blank, partial
    r = _import(url, p)
    assert (r.added, r.pending) == (2, 1)
    assert [x["line_no"] for x in _rows(url)] == [1, 3]
    p.write_bytes((_line("A1") + "\r\n\r\n" + _line("A2") + "\r\n" + _line("A3") + "\r\n").encode("utf-8"))  # write finished
    assert _import(url, p).added == 1
    assert [x["alert_ref"] for x in _rows(url)] == ["A1", "A2", "A3"]


def test_a_blank_line_filled_in_later_is_refused(url, tmp_path):  # noqa: F811
    db.upgrade(url)
    p = tmp_path / "d.jsonl"
    p.write_bytes((_line("A1") + "\r\n\r\n" + _line("A3") + "\r\n").encode("utf-8"))
    assert _import(url, p).added == 2
    p.write_bytes((_line("A1") + "\r\n" + _line("A2") + "\r\n" + _line("A3") + "\r\n").encode("utf-8"))
    with pytest.raises(ValueError, match="line 2"):
        _import(url, p)
    assert [x["alert_ref"] for x in _rows(url)] == ["A1", "A3"]


@pytest.mark.parametrize("tamper", ["edit_line", "shorten"])
def test_a_changed_or_shortened_file_is_refused_and_nothing_is_written(url, log, tamper):  # noqa: F811
    db.upgrade(url)
    _import(url, log)
    lines = log.read_text(encoding="utf-8").splitlines()
    if tamper == "edit_line":
        lines[0] = lines[0].replace("evidence_convincing", "matches_rm_knowledge")
    else:
        lines = lines[:2]
    log.write_bytes(("\n".join(lines) + "\n" + _line("ALM-00099") + "\n").encode("utf-8"))
    with pytest.raises(ValueError, match="line"):
        _import(url, log)
    assert len(_rows(url)) == 4 and "ALM-00099" not in [r["alert_ref"] for r in _rows(url)]


def test_an_invalid_line_refuses_the_whole_run(url, tmp_path):  # noqa: F811
    db.upgrade(url)
    p = tmp_path / "d.jsonl"
    bad = json.loads(_line("A2")) | {"decision": "escalate"}
    p.write_bytes((_line("A1") + "\n" + json.dumps(bad) + "\n").encode("utf-8"))
    with pytest.raises(ValueError, match="line 2"):
        _import(url, p)
    assert _rows(url) == []


def test_datasets_are_kept_apart(url, log):  # noqa: F811
    db.upgrade(url)
    _import(url, log, "set_a")
    assert _import(url, log, "set_b").added == 4
    assert len(_rows(url, "set_a")) == len(_rows(url, "set_b")) == 4


def test_each_run_is_audited(url, log):  # noqa: F811
    db.upgrade(url)
    _import(url, log)
    e = db.make_engine(url)
    with e.connect() as c:
        detail = c.execute(sa.text("select detail from audit_log where event = 'decisions_import'")).scalar()
    e.dispose()
    assert hashlib.sha256(log.read_bytes()).hexdigest() in detail and "added=4" in detail


# ------------------------------------------------------------------------------------------------ history (PostgreSQL)
def _provision(owner_url: str, before_0004: bool) -> str:
    text = ROLES_SQL.read_text(encoding="utf-8")
    if before_0004:
        text = text.replace(", approval_requests, approval_decisions", "")    # 0006 tables did not exist then either
        text = text.replace(", decisions", "").replace("decisions, ", "")
        assert "decisions" not in text
    sql = text.replace(":app_password", "'throwaway-test-password'")
    e = db.make_engine(owner_url)
    with e.begin() as c:
        for statement in [x.strip() for x in sql.split(";") if x.strip()]:
            code = "\n".join(line for line in statement.splitlines() if not line.startswith("--"))
            if code.startswith("CREATE ROLE") and c.exec_driver_sql("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'").scalar():
                code = "ALTER ROLE washeej_app LOGIN PASSWORD 'throwaway-test-password'"
            c.exec_driver_sql(code)
    e.dispose()
    return sa.engine.make_url(owner_url).set(username="washeej_app", password="throwaway-test-password").render_as_string(hide_password=False)


def _app_can_import_but_not_rewrite(app_url, log):
    assert _import(app_url, log).added == 4
    assert _import(app_url, log).added == 0                   # the rerun needs no UPDATE either
    app = db.make_engine(app_url)
    for forbidden in ("UPDATE decisions SET note = 'x'", "DELETE FROM decisions"):
        with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
            c.exec_driver_sql(forbidden)
    app.dispose()


def test_the_application_role_imports_but_cannot_rewrite_decisions(postgres, log):  # noqa: F811
    owner_url = _fresh_database(postgres, "wj_s3d_fresh")
    db.upgrade(owner_url)
    _app_can_import_but_not_rewrite(_provision(owner_url, before_0004=False), log)


def test_a_database_provisioned_before_0004_is_protected_after_the_upgrade(postgres, log):  # noqa: F811
    owner_url = _fresh_database(postgres, "wj_s3d_upgraded")
    db.upgrade(owner_url, "0003")
    app_url = _provision(owner_url, before_0004=True)
    db.upgrade(owner_url)
    _app_can_import_but_not_rewrite(app_url, log)

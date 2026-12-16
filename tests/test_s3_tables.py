"""Stage 3 slice c: tables for investigations, alternative explanations, recommendations, risk assessments, model
versions and prediction logs (migration 0003). SYNTHETIC DATA. Evidence keeps the existing `evidence_items` table.

Accept when: migration up, down, up on SQLite and PostgreSQL 16; models and migrations agree; the closed lists and the
"human decides" rule are enforced by the database; and the application role cannot rewrite history, including on a
database provisioned before 0003 and upgraded afterwards.
"""
from datetime import date

import pytest
import sqlalchemy as sa

from tests.test_ops_db import ROLES_SQL, _fresh_database, postgres, url  # noqa: F401  (fixtures)

pytest.importorskip("alembic")

from washeej.ops import db                                    # noqa: E402
from washeej.ops.models import HISTORY_TABLES, Base           # noqa: E402

NEW = {"investigations", "alternative_explanations", "recommendations", "risk_assessments", "model_versions",
       "prediction_logs"}
NOW = "current_timestamp"
# Stage 5 slice b (0005): the fields a recommendation must have
REC_COLS = "reason, evidence, priority, recommended_at, backfilled,"
REC_VALS = "'{}', '{}', 'low', current_timestamp, false"


def _exec(url_, sql: str, **params):
    e = db.make_engine(url_)
    try:
        with e.begin() as c:
            return c.execute(sa.text(sql), params)
    finally:
        e.dispose()


def _scalar(url_, sql: str, **params):
    e = db.make_engine(url_)
    try:
        with e.connect() as c:
            return c.execute(sa.text(sql), params).scalar()
    finally:
        e.dispose()


def _tables(url_) -> set[str]:
    e = db.make_engine(url_)
    try:
        return set(sa.inspect(e).get_table_names())
    finally:
        e.dispose()


def _chain(url_) -> dict:
    """One row in every new table, hung on a minimal customer and detection. Returns the ids."""
    _exec(url_, f"insert into sectors (code, name_en, name_ar, group_name, created_at) values ('retail', 'Retail', 'تجزئة', 'trade', {NOW})")
    sector = _scalar(url_, "select id from sectors where code = 'retail'")
    _exec(url_, f"insert into customers (dataset, customer_ref, name, sector_id, size_band, rm_code, created_at) "
                f"values ('synthetic_test', 'C001', 'Synthetic Co', :s, 'small', 'RM1', {NOW})", s=sector)
    cust = _scalar(url_, "select id from customers where customer_ref = 'C001'")
    _exec(url_, f"insert into detections (customer_id, dataset, alert_ref, data_month, tier, trigger, created_at) "
                f"values (:c, 'synthetic_test', 'A1', :m, 'alert', 'inflow', {NOW})", c=cust, m=date(2026, 1, 1))
    det = _scalar(url_, "select id from detections where alert_ref = 'A1'")
    _exec(url_, f"insert into model_versions (name, version, engine_code_hash, spec_sha256, file_sha256, git_ref, synthetic_only, "
                f"note, created_at) values ('E2-V2', 'V2-G', 'c16d776a4916d3e2', :h, :f, 'stage2-final', true, '', {NOW})",
          h="0" * 64, f='{"model.json": "' + "1" * 64 + '"}')
    mv = _scalar(url_, "select id from model_versions where name = 'E2-V2'")
    _exec(url_, f"insert into investigations (detection_id, run_no, verdict, confidence, scope, persistence, margin, rule, generated_by, "
                f"gate_passed, downgraded, report_sha256, report, engine_code_hash, synthetic_data, created_at) values "
                f"(:d, 1, 'inconclusive', 'n/a', 'n/a', 'unknown', 0.0, 'rule', 'template', true, false, :h, '{{}}', "
                f"'c16d776a4916d3e2', true, {NOW})", d=det, h="2" * 64)
    inv = _scalar(url_, "select id from investigations where detection_id = :d", d=det)
    _exec(url_, f"insert into alternative_explanations (investigation_id, hypothesis, support, against, score, label, created_at) "
                f"values (:i, 'seasonal', 0.4, 0.1, 0.6, 'Moderate evidence', {NOW})", i=inv)
    _exec(url_, f"insert into recommendations (investigation_id, action_id, title, next_investigation, human_review_required, {REC_COLS} "
                f"created_at) values (:i, 'PB-INC-1', 'Gather more evidence', 'Check payroll', true, {REC_VALS}, {NOW})", i=inv)
    _exec(url_, f"insert into risk_assessments (customer_id, as_of, model_version_id, score_kind, score, tier, label, created_at) "
                f"values (:c, :a, :m, 'anomaly_score', 2.5, 'alert', '', {NOW})", c=cust, a=date(2026, 1, 31), m=mv)
    _exec(url_, f"insert into prediction_logs (model_version_id, customer_id, as_of, output, threshold, flagged, input_sha256, created_at) "
                f"values (:m, :c, :a, 0.51, 0.497, true, :h, {NOW})", m=mv, c=cust, a=date(2026, 1, 31), h="3" * 64)
    return dict(customer=cust, detection=det, model=mv, investigation=inv)


# ------------------------------------------------------------------------------------------------ schema
def test_history_tables_are_named_and_include_every_new_table():
    assert NEW <= set(Base.metadata.tables)
    assert NEW <= set(HISTORY_TABLES)
    assert {"audit_log", "case_events", "evidence_items"} <= set(HISTORY_TABLES)
    revoke = next(x for x in ROLES_SQL.read_text(encoding="utf-8").splitlines() if x.startswith("REVOKE UPDATE, DELETE"))
    assert all(t in revoke for t in HISTORY_TABLES)          # roles.sql and the model list agree
    assert "evidence" not in Base.metadata.tables              # evidence stays in evidence_items


def test_no_probability_or_outcome_column_is_stored():
    for name in ("risk_assessments", "prediction_logs"):
        cols = set(Base.metadata.tables[name].c.keys())
        assert not {c for c in cols if "prob" in c or "outcome" in c or "label_" in c or "decline" in c}, (name, cols)


def test_models_and_migrations_agree(url):  # noqa: F811
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    db.upgrade(url)
    e = db.make_engine(url)
    with e.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c), Base.metadata)
    e.dispose()
    assert diff == []


def test_migration_0003_up_down_up_keeps_earlier_data(url):  # noqa: F811
    db.upgrade(url)
    assert NEW <= _tables(url)
    _chain(url)
    _exec(url, f"insert into users (email, name, password_hash, role, active, created_at, updated_at) "
               f"values ('reviewer.probe@x.example', 'x', 'x', 'reviewer', true, {NOW}, {NOW})")
    _exec(url, "delete from recommendations")              # 0005 refuses to go down over recommendation history
    db.downgrade(url, "0002")
    assert not NEW & _tables(url)
    assert _scalar(url, "select count(*) from detections") == 1
    assert _scalar(url, "select count(*) from users where role = 'reviewer'") == 1      # 0002 still in force
    db.upgrade(url)
    assert NEW <= _tables(url)
    assert _scalar(url, "select count(*) from investigations") == 0
    _chain_again = _scalar(url, "select id from detections where alert_ref = 'A1'")
    assert _chain_again is not None


# ------------------------------------------------------------------------------------------------ rules in the database
def test_the_database_enforces_closed_lists_and_human_review(url):  # noqa: F811
    db.upgrade(url)
    ids = _chain(url)
    bad = [
        ("insert into alternative_explanations (investigation_id, hypothesis, support, against, score, label, created_at) "
         f"values (:i, 'fraud', 0, 0, 0.1, 'Weak evidence', {NOW})", dict(i=ids["investigation"])),
        ("insert into alternative_explanations (investigation_id, hypothesis, support, against, score, label, created_at) "
         f"values (:i, 'seasonal', 0, 0, 0.1, 'Weak evidence', {NOW})", dict(i=ids["investigation"])),        # duplicate
        ("insert into alternative_explanations (investigation_id, hypothesis, support, against, score, label, created_at) "
         f"values (:i, 'contraction', 0, 0, 1.5, 'Weak evidence', {NOW})", dict(i=ids["investigation"])),      # score > 1
        (f"insert into recommendations (investigation_id, action_id, title, next_investigation, human_review_required, {REC_COLS} "
         f"created_at) values (:i, 'PB-X', 'x', '', false, {REC_VALS}, {NOW})", dict(i=ids["investigation"])),  # human decides
        ("insert into risk_assessments (customer_id, as_of, model_version_id, score_kind, score, tier, label, created_at) "
         f"values (:c, :a, null, 'probability', 0.9, null, '', {NOW})", dict(c=ids["customer"], a=date(2026, 2, 1))),
        ("insert into prediction_logs (model_version_id, customer_id, as_of, output, threshold, flagged, input_sha256, created_at) "
         f"values (:m, :c, :a, 0.4, 0.497, false, :h, {NOW})", dict(m=ids["model"], c=ids["customer"], a=date(2026, 1, 31), h="4" * 64)),
        ("insert into investigations (detection_id, run_no, verdict, confidence, scope, persistence, margin, rule, generated_by, "
         "gate_passed, downgraded, report_sha256, report, engine_code_hash, synthetic_data, created_at) values "
         f"(:d, 2, 'churn', 'n/a', 'n/a', 'unknown', 0.0, 'r', 'template', true, false, :h, '{{}}', 'x', true, {NOW})",
         dict(d=ids["detection"], h="5" * 64)),
        ("insert into investigations (detection_id, run_no, verdict, confidence, scope, persistence, margin, rule, generated_by, "
         "gate_passed, downgraded, report_sha256, report, engine_code_hash, synthetic_data, created_at) values "
         f"(999999, 2, 'inconclusive', 'n/a', 'n/a', 'unknown', 0.0, 'r', 'template', true, false, :h, '{{}}', 'x', true, {NOW})",
         dict(h="6" * 64)),                                                                                 # missing parent
    ]
    for sql, params in bad:
        with pytest.raises(sa.exc.IntegrityError):
            _exec(url, sql, **params)


# ------------------------------------------------------------------------------------------------ history (PostgreSQL)
def _roles_sql_before_0003() -> str:
    """The role script as it was before 0003 (Stage 2 tag): only audit_log and case_events were protected."""
    lines = ROLES_SQL.read_text(encoding="utf-8").splitlines()
    out = ["REVOKE UPDATE, DELETE ON audit_log, case_events FROM washeej_app;" if x.startswith("REVOKE UPDATE, DELETE") else x
           for x in lines]
    assert out != lines
    return "\n".join(out)


def _provision_roles(owner_url: str, script: str | None = None) -> str:
    sql = (script or ROLES_SQL.read_text(encoding="utf-8")).replace(":app_password", "'throwaway-test-password'")
    e = db.make_engine(owner_url)
    with e.begin() as c:
        for statement in [x.strip() for x in sql.split(";") if x.strip()]:
            code = "\n".join(line for line in statement.splitlines() if not line.startswith("--"))
            if code.startswith("CREATE ROLE"):
                exists = c.exec_driver_sql("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'").scalar()
                if exists:
                    code = "ALTER ROLE washeej_app LOGIN PASSWORD 'throwaway-test-password'"
            c.exec_driver_sql(code)
    e.dispose()
    return sa.engine.make_url(owner_url).set(username="washeej_app", password="throwaway-test-password").render_as_string(hide_password=False)


def _assert_history_is_protected(owner_url: str, app_url: str) -> None:
    ids = _chain(owner_url)
    app = db.make_engine(app_url)
    with app.begin() as c:                                    # adding to history is allowed
        c.execute(sa.text(f"insert into prediction_logs (model_version_id, customer_id, as_of, output, threshold, flagged, "
                          f"input_sha256, created_at) values (:m, :c, :a, 0.3, 0.497, false, :h, {NOW})"),
                  dict(m=ids["model"], c=ids["customer"], a=date(2026, 2, 28), h="7" * 64))
    _exec(owner_url, "insert into evidence_items (detection_id, evidence_ref, tool, hypothesis, direction, strength, \"values\", "
                     f"text, available, created_at) values (:d, 'E1', 't', 'seasonal', 'for', 0.5, '{{}}', 'x', true, {NOW})",
          d=ids["detection"])
    for table in sorted(NEW | {"evidence_items"}):
        for forbidden in (f"UPDATE {table} SET created_at = created_at", f"DELETE FROM {table}"):
            with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
                c.exec_driver_sql(forbidden)
    app.dispose()


def test_a_fresh_database_protects_every_history_table(postgres):  # noqa: F811
    owner_url = _fresh_database(postgres, "wj_s3c_fresh")
    db.upgrade(owner_url)
    _assert_history_is_protected(owner_url, _provision_roles(owner_url))


def test_a_database_provisioned_before_0003_is_protected_after_the_upgrade(postgres):  # noqa: F811
    owner_url = _fresh_database(postgres, "wj_s3c_upgraded")
    db.upgrade(owner_url, "0002")
    app_url = _provision_roles(owner_url, _roles_sql_before_0003())   # roles granted before the new tables existed
    db.upgrade(owner_url)                                     # 0003 must revoke rewrite rights itself
    _assert_history_is_protected(owner_url, app_url)

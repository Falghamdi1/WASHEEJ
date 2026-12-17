"""Stage 5 slice d: resolution outcomes (docs/program/19_Stage5_Plan.md, S5-5; migration 0007). SYNTHETIC DATA.

Accept when: closing requires an outcome from the closed list and the explanation; the outcome is stored in the case events
(history) and shown in the case and customer views; no screen turns outcomes into money.

Stored as `resolution` (the case answer already has a free-text `outcome`). A close that waits for a supervisor (slice c)
keeps the outcome on its approval request; approving closes with the requester's outcome. Closes recorded before 0007 keep
no outcome and are shown as not recorded; nothing is inferred.
"""
import re
from pathlib import Path

import pytest
import sqlalchemy as sa

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, platform_url, seeded
from tests.test_ops_db import ROLES_SQL, _fresh_database, postgres  # noqa: F401  (fixture)

pytest.importorskip("sqlalchemy")

from washeej.ops import db, policy, recommendations as R, service             # noqa: E402
from washeej.ops.models import RESOLUTIONS, Action, ApprovalRequest, Case, CaseEvent, User   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LISTED = ("seasonal_or_one_off", "customer_explained", "business_contraction_confirmed", "relationship_kept",
          "relationship_reduced", "no_action_needed", "other")
GATED = ("early_warning", "high_priority")


@pytest.fixture
def world(tmp_path):
    engine, Session = seeded(platform_url(tmp_path))
    s = Session()
    service.sync_cases(s, engine_state())
    s.commit()
    yield s
    s.close()
    engine.dispose()


def user(s, handle) -> User:
    return s.query(User).filter_by(email=handle + "@washeej.example").one()


def acc(s, u: User):
    return policy.access_for(s, u, "team_v1")


def a_case(s, concerns, status="new") -> Case:
    return s.query(Case).filter(Case.concern.in_(concerns), Case.status == status).order_by(Case.id).first()


def rm_acc(s, case):
    return acc(s, s.get(User, case.rm_user_id))


def closing_event(s, case) -> CaseEvent:
    return s.query(CaseEvent).filter(CaseEvent.case_id == case.id, CaseEvent.event.in_(("close", "add_action:close_with_explanation"))).one()


# ------------------------------------------------------------------------------------------------ the list
def test_the_outcomes_are_the_listed_closed_list():
    assert RESOLUTIONS == LISTED


def _web_catalog() -> dict[str, tuple[str, str]]:
    text = (ROOT / "web" / "src" / "platform.tsx").read_text(encoding="utf-8")
    block = text[text.index("const RESOLUTION"):]
    block = block[:block.index("\n}")]
    return {k: (en, ar) for k, en, ar in re.findall(r"(\w+): \['([^']+)', '([^']+)'\]", block)}


def test_every_outcome_has_english_and_arabic_text_and_none_reads_as_money():
    catalog = _web_catalog()
    assert set(catalog) == set(LISTED)
    for en, ar in catalog.values():
        assert en.strip() and ar.strip() and re.search(r"[؀-ۿ]", ar)
        for text in (en, ar):                    # recorded events, never amounts or retention claims
            assert not re.search(r"\d|%|SAR|ريال|revenue|retention|retained|profit|loss|إيراد|ربح|خسارة|احتفاظ", text, re.I)


# ------------------------------------------------------------------------------------------------ closing needs an outcome
@needs_data
@pytest.mark.parametrize("given, code", [("", "close_needs_outcome"), ("customer_happy", "unknown_outcome")])
def test_closing_without_a_listed_outcome_is_refused_and_nothing_changes(world, given, code):
    case = a_case(world, ("monitor",))
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    n = world.query(CaseEvent).filter_by(case_id=case.id).count()
    with pytest.raises(service.WorkflowError) as err:
        service.close(world, rm, case, "Reviewed", given)
    assert err.value.code == code
    with pytest.raises(service.WorkflowError) as err:
        service.add_action(world, rm, case, "close_with_explanation", notes="Reviewed", resolution=given)
    assert err.value.code == code
    assert case.status == "rm_review" and world.query(CaseEvent).filter_by(case_id=case.id).count() == n
    with pytest.raises(service.WorkflowError) as err:
        service.close(world, rm, case, "", "no_action_needed")
    assert err.value.code == "close_needs_explanation"                      # the explanation is still required


@needs_data
def test_the_outcome_is_stored_on_the_closing_event_with_the_explanation(world):
    case = a_case(world, ("monitor",))
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "Customer said a contract ended", "customer_explained")
    e = closing_event(world, case)
    assert case.status == "closed" and (e.resolution, e.note) == ("customer_explained", "Customer said a contract ended")
    assert R.view(world, case)["outcome"] == dict(state="recorded", text="Customer said a contract ended", resolution="customer_explained")
    others = world.query(CaseEvent).filter(CaseEvent.case_id == case.id, CaseEvent.id != e.id).all()
    assert all(x.resolution is None for x in others)                        # only the closing event carries one


@needs_data
def test_the_close_action_records_the_outcome_too(world):
    case = a_case(world, ("monitor",))
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    a = service.add_action(world, rm, case, "close_with_explanation", notes="Known seasonal closure", resolution="seasonal_or_one_off")
    assert case.status == "closed" and a.outcome == "Known seasonal closure"
    assert closing_event(world, case).resolution == "seasonal_or_one_off"


@needs_data
def test_a_close_that_waits_for_approval_keeps_the_requesters_outcome(world):
    case = a_case(world, GATED)
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "Customer moved payroll to another bank", "relationship_reduced")
    req = service.pending_approval(world, case)
    assert req.resolution == "relationship_reduced"
    service.approve(world, acc(world, user(world, "supervisor")), case, "")
    assert closing_event(world, case).resolution == "relationship_reduced"

    other = a_case(world, ("high_priority",))
    rm = rm_acc(world, other)
    service.start_review(world, rm, other)
    service.add_action(world, rm, other, "close_with_explanation", notes="Kept after a review meeting", resolution="relationship_kept")
    assert service.pending_approval(world, other).resolution == "relationship_kept"
    service.approve(world, acc(world, user(world, "supervisor")), other, "")
    assert closing_event(world, other).resolution == "relationship_kept"


@needs_data
def test_other_actions_carry_no_outcome(world):
    case = a_case(world, ("monitor",))
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    service.add_action(world, rm, case, "contact_customer", resolution="relationship_kept")      # ignored: not a closing step
    assert all(e.resolution is None for e in world.query(CaseEvent).filter_by(case_id=case.id))


@needs_data
def test_the_database_keeps_the_list_closed(world):
    case = world.query(Case).order_by(Case.id).first()
    world.add(CaseEvent(case_id=case.id, event="close", from_status="rm_review", to_status="closed", note="x", resolution="won_back"))
    with pytest.raises(sa.exc.IntegrityError):
        world.flush()
    world.rollback()
    world.add(CaseEvent(case_id=case.id, event="note", from_status="new", to_status="new", note="x", resolution=None))
    world.flush()                                                           # no outcome is allowed on other events
    world.rollback()


# ------------------------------------------------------------------------------------------------ shown, never as money
@needs_data
def test_the_case_and_customer_views_show_the_recorded_outcome(tmp_path):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.ops import web
    from washeej.ops.models import Customer, Detection
    from washeej.workflow import DecisionLog
    url = platform_url(tmp_path)
    engine, _ = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path / "decisions.jsonl")
    plat = web.enable(server.app, server.SIM, url)
    try:
        plat.sync()
        with plat.Session() as s:
            case = a_case(s, ("monitor",))
            det = s.get(Detection, case.detection_id)
            ref, rm = det.alert_ref, s.get(User, case.rm_user_id).email.split("@")[0]
            cust = s.get(Customer, det.customer_id).customer_ref

        def client(handle):
            c = TestClient(server.app, base_url="http://testserver")
            assert c.post("/api/auth/login", json={"email": f"{handle}@washeej.example", "password": PASSWORD}).status_code == 200
            return c
        rmc = client(rm)
        assert rmc.post(f"/api/ops/cases/{ref}/start_review", json={}).status_code == 200
        r = rmc.post(f"/api/ops/cases/{ref}/close", json={"note": "Reviewed"})
        assert r.status_code == 409 and r.json()["code"] == "close_needs_outcome"
        w = rmc.post(f"/api/ops/cases/{ref}/close", json={"note": "Reviewed", "resolution": "no_action_needed"}).json()
        assert w["status"] == "closed" and w["resolution"] == "no_action_needed" and w["outcome"] == "Reviewed"
        assert w["history"][-1]["resolution"] == "no_action_needed"

        rows = rmc.get(f"/api/ops/customers/{cust}/cases").json()
        mine = next(c for c in rows["cases"] if c["case_id"] == ref)
        assert rows["synthetic"] is True and mine["resolution"] == "no_action_needed" and mine["status"] == "closed"
        for c in rows["cases"]:                                             # counts and codes only, no amounts
            assert {"case_id", "data_month", "concern", "status", "closed_at", "resolution", "explanation"} <= set(c)   # slice e adds more
        outsider = client("junior.logistics")                               # logistics only; this customer is not theirs
        assert not any(c["case_id"] == ref for c in outsider.get("/api/ops/queue").json()["cases"])
        assert outsider.get(f"/api/ops/customers/{cust}/cases").status_code == 404

        team = client("supervisor").get("/api/ops/team").json()
        assert team["by_resolution"] == {"no_action_needed": 1}
    finally:
        web.disable(server.app)
        server.SIM.engine, server.SIM.decisions = saved


def test_no_screen_turns_outcomes_into_money():
    """Where outcomes are shown (case panel, customer view, team counts) no money formatter is used next to them."""
    for name in ("CaseActions.tsx", "CaseJourney.tsx", "pages/CustomerView.tsx", "v3/OverviewExtras.tsx"):
        text = (ROOT / "web" / "src" / name).read_text(encoding="utf-8")
        for line in text.splitlines():
            if "resolution" in line:
                assert not re.search(r"fmtSAR|SAR|ريال|revenue|retention", line), (name, line)


# ------------------------------------------------------------------------------------------------ migration 0007
def test_0007_up_down_up_and_models_agree(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from washeej.ops.models import Base
    url = platform_url(tmp_path)
    db.upgrade(url)
    e = db.make_engine(url)
    with e.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
    for table in ("case_events", "approval_requests"):
        assert "resolution" in {c["name"] for c in sa.inspect(e).get_columns(table)}
    e.dispose()
    db.downgrade(url, "0006")
    e = db.make_engine(url)
    assert "resolution" not in {c["name"] for c in sa.inspect(e).get_columns("case_events")}
    e.dispose()
    db.upgrade(url)


@needs_data
def test_0007_upgrades_a_database_with_cases_and_approvals_and_will_not_go_down_over_outcomes(tmp_path):
    from washeej.ops import seed
    url = platform_url(tmp_path)
    db.upgrade(url)
    engine = db.make_engine(url)
    with db.sessions(engine).begin() as s:
        seed.seed(s, "team_v1", PASSWORD)
        service.sync_cases(s, engine_state())
        before = {t: s.execute(sa.text(f"select count(*) from {t}")).scalar() for t in ("cases", "case_events")}
        case = a_case(s, GATED)
        s.execute(sa.text("insert into approval_requests (case_id, kind, requested_by, concern, from_status, note, created_at) "
                          "values (:c, 'close', :u, 'early_warning', 'rm_review', 'x', current_timestamp)"),
                  dict(c=case.id, u=case.rm_user_id))
        rid = s.execute(sa.text("select max(id) from approval_requests")).scalar()
        s.execute(sa.text("insert into approval_decisions (request_id, decided_by, decision, note, created_at) "
                          "values (:r, :u, 'refused', 'n', current_timestamp)"), dict(r=rid, u=case.rm_user_id))
    engine.dispose()
    db.downgrade(url, "0006")                       # no outcome recorded yet, so it may go down: a database in use before d
    e = db.make_engine(url)
    assert "resolution" not in {c["name"] for c in sa.inspect(e).get_columns("approval_requests")}
    e.dispose()
    db.upgrade(url)                                                           # must not rebuild a table others point at
    engine = db.make_engine(url)
    with db.sessions(engine).begin() as s:
        assert {t: s.execute(sa.text(f"select count(*) from {t}")).scalar() for t in before} == before
        assert s.execute(sa.text("select count(*) from approval_decisions")).scalar() == 1
        case = a_case(s, ("monitor",))
        rm = rm_acc(s, case)
        service.start_review(s, rm, case)
        service.close(s, rm, case, "Reviewed", "no_action_needed")
    engine.dispose()
    with pytest.raises(Exception, match="history"):
        db.downgrade(url, "0006")
    e = db.make_engine(url)
    with e.connect() as c:
        assert c.execute(sa.text("select count(*) from case_events where resolution is not null")).scalar() == 1
        assert c.execute(sa.text("select version_num from alembic_version")).scalar() == "0007"
    e.dispose()


def test_a_database_provisioned_before_0007_keeps_case_events_and_approvals_add_only(postgres):  # noqa: F811
    from tests.test_s3_tables import _provision_roles
    owner_url = _fresh_database(postgres, "wj_s5d_upgraded")
    db.upgrade(owner_url, "0006")
    app_url = _provision_roles(owner_url)                                     # roles.sql already lists every table 0007 touches
    db.upgrade(owner_url)
    app = db.make_engine(app_url)
    for table in ("case_events", "approval_requests"):
        for forbidden in (f"UPDATE {table} SET resolution = NULL", f"DELETE FROM {table}"):
            with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
                c.exec_driver_sql(forbidden)
    app.dispose()

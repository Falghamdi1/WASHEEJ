"""Stage 5 slice c: supervisor approval (docs/program/19_Stage5_Plan.md, S5-4; migration 0006). SYNTHETIC DATA.

Accept when: closing a case at early_warning or high_priority, and the action refer_department, wait for approval; only a
supervisor of the RM's team approves or refuses; the requester cannot approve their own request; a refusal needs a note;
each step is a case event and an audit line; every other path behaves as before.

The wait is its own add-only record (approval_requests, approval_decisions). The case keeps its status while it waits and
nothing else may move it: a new case status would mean rebuilding the cases table, which SQLite refuses once cases exist.
"""
from datetime import date

import pytest
import sqlalchemy as sa

from tests.ops_fixtures import engine_state, needs_data, platform_url, seeded
from tests.test_ops_db import ROLES_SQL, _fresh_database, postgres  # noqa: F401  (fixture)

pytest.importorskip("sqlalchemy")

from washeej.ops import db, policy, recommendations as R, service             # noqa: E402
from washeej.ops.models import (HISTORY_TABLES, Action, ApprovalDecision, ApprovalRequest, AuditEntry, Case,  # noqa: E402
                                CaseEvent, Grant, Notification, Team, TeamMember, User)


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


def boss(s):
    return acc(s, user(s, "supervisor"))


def events(s, case) -> list[str]:
    return [e.event for e in s.query(CaseEvent).filter_by(case_id=case.id).order_by(CaseEvent.id)]


def audits(s, case, event) -> int:
    return s.query(AuditEntry).filter_by(object_type="case", object_ref=str(case.id), event=event).count()


def second_supervisor(s, in_team=True) -> User:
    """Another supervisor who can see every team_v1 case; in the RM team or in a team of their own."""
    u = User(email="supervisor2@washeej.example", name="Second supervisor (test)", role="supervisor",
             password_hash=user(s, "supervisor").password_hash)
    s.add(u)
    s.flush()
    for code in {c.rm_code for c in s.query(service.Customer)}:
        s.add(Grant(user_id=u.id, kind="portfolio", value=code))
    if in_team:
        s.add(Team(name="Second team (test)", supervisor_id=u.id))
        s.flush()
        team = s.query(Team).filter_by(name="Second team (test)").one()
        for m in s.query(TeamMember).filter(TeamMember.team_id != team.id).all():
            s.add(TeamMember(team_id=team.id, user_id=m.user_id))
    else:
        s.add(Team(name="Unrelated team (test)", supervisor_id=u.id))
    s.flush()
    return u


GATED = ("early_warning", "high_priority")


# ------------------------------------------------------------------------------------------------ the rule
def test_the_gate_is_narrow():
    assert service.needs_approval("close", "early_warning") and service.needs_approval("close", "high_priority")
    assert service.needs_approval("close_with_explanation", "high_priority")
    for level in ("monitor", "contextual_change", "inconclusive", "normal"):
        assert not service.needs_approval("close", level)
        assert not service.needs_approval("close_with_explanation", level)
        assert service.needs_approval("refer_department", level)          # at every level
    for other in ("contact_customer", "relationship_review", "request_information", "escalate_supervisor", "continue_monitoring"):
        for level in GATED:
            assert not service.needs_approval(other, level)


def test_every_case_event_name_fits_its_column():
    names = ["approval_granted", "approval_refused"]
    from washeej.ops.models import APPROVAL_KINDS, ACTION_TYPES
    names += [f"approval_asked:{k}" for k in APPROVAL_KINDS] + [f"add_action:{t}" for t in ACTION_TYPES]
    assert max(map(len, names)) <= service.EVENT_LENGTH == 40


def test_the_approval_record_is_history():
    assert {"approval_requests", "approval_decisions"} <= set(HISTORY_TABLES)
    revoke = next(x for x in ROLES_SQL.read_text(encoding="utf-8").splitlines() if x.startswith("REVOKE UPDATE, DELETE"))
    assert "approval_requests" in revoke and "approval_decisions" in revoke


# ------------------------------------------------------------------------------------------------ close waits
@needs_data
def test_closing_an_early_warning_case_waits_and_a_team_supervisor_approves(world):
    case = a_case(world, GATED)
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "Customer confirmed a one-off contract gap", "no_action_needed")
    assert case.status == "rm_review"                                       # unchanged while it waits
    req = service.pending_approval(world, case)
    assert req is not None and req.kind == "close" and req.requested_by == rm.user.id and req.concern == case.concern
    assert req.note == "Customer confirmed a one-off contract gap" and req.from_status == "rm_review"
    assert service.next_step(world, case, [])["step"] == "approve_or_refuse"
    assert service.next_step(world, case, [])["user_id"] == sup.user.id
    assert world.query(Notification).filter_by(user_id=sup.user.id, case_id=case.id, kind="approval_requested").count() == 1
    assert R.view(world, case)["status"] == "awaiting_approval"

    service.approve(world, sup, case, "")
    assert case.status == "closed" and service.pending_approval(world, case) is None
    d = world.query(ApprovalDecision).filter_by(request_id=req.id).one()
    assert d.decision == "approved" and d.decided_by == sup.user.id
    assert events(world, case)[-3:] == ["approval_asked:close", "approval_granted", "close"]
    close = world.query(CaseEvent).filter_by(case_id=case.id, event="close").one()
    assert close.note == "Customer confirmed a one-off contract gap"          # the requester's explanation is what closes it
    assert audits(world, case, "approval_asked:close") == 1 and audits(world, case, "approval_granted") == 1
    assert world.query(Notification).filter_by(user_id=rm.user.id, case_id=case.id, kind="approval_granted").count() == 1


@needs_data
def test_closing_through_the_close_action_also_waits(world):
    case = a_case(world, ("high_priority",))
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    assert service.add_action(world, rm, case, "close_with_explanation", notes="Relationship reduced by the customer",
                              resolution="relationship_reduced") is None
    assert case.status == "rm_review" and world.query(Action).filter_by(case_id=case.id).count() == 0
    service.approve(world, sup, case, "Agreed")
    a = world.query(Action).filter_by(case_id=case.id).one()
    assert case.status == "closed" and a.type == "close_with_explanation" and a.status == "done"
    assert a.outcome == "Relationship reduced by the customer" and a.recommendation_id == R.current(world, case).id
    assert events(world, case)[-3:] == ["approval_asked:close_with_explanation", "approval_granted",
                                        "add_action:close_with_explanation"]


@needs_data
def test_a_referral_waits_at_any_level_and_is_created_as_requested_on_approval(world):
    case = a_case(world, ("monitor",))
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    out = service.add_action(world, rm, case, "refer_department", notes="Credit to review the facility", due_on=date(2026, 3, 1))
    assert out is None and world.query(Action).filter_by(case_id=case.id).count() == 0
    req = service.pending_approval(world, case)
    assert req.kind == "refer_department" and req.owner_id == rm.user.id and req.due_on == date(2026, 3, 1)
    service.approve(world, sup, case, "")
    a = world.query(Action).filter_by(case_id=case.id).one()
    assert (a.type, a.status, a.owner_id, a.notes, a.due_on) == ("refer_department", "planned", rm.user.id,
                                                                  "Credit to review the facility", date(2026, 3, 1))
    assert case.status == "action_open"


# ------------------------------------------------------------------------------------------------ refusal
@needs_data
def test_a_refusal_needs_a_note_and_puts_the_case_back(world):
    case = a_case(world, GATED)
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "No further concern", "no_action_needed")
    with pytest.raises(service.WorkflowError) as err:
        service.refuse(world, sup, case, "  ")
    assert err.value.code == "refusal_needs_note"
    service.refuse(world, sup, case, "Payroll still falling: contact the customer first")
    assert case.status == "rm_review" and service.pending_approval(world, case) is None
    assert world.query(ApprovalDecision).one().decision == "refused"
    refused = world.query(CaseEvent).filter_by(case_id=case.id, event="approval_refused").one()
    assert refused.note == "Payroll still falling: contact the customer first" and refused.to_status == "rm_review"
    assert audits(world, case, "approval_refused") == 1
    assert world.query(Notification).filter_by(user_id=rm.user.id, case_id=case.id, kind="approval_refused").count() == 1
    service.add_action(world, rm, case, "contact_customer")                 # the RM can act again
    assert case.status == "action_open"


@needs_data
def test_a_refused_close_from_monitoring_goes_back_to_monitoring(world):
    case = a_case(world, GATED)
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    service.add_action(world, rm, case, "continue_monitoring", notes="Check next month")
    service.close(world, rm, case, "Recovered", "no_action_needed")
    assert case.status == "monitoring"
    service.refuse(world, sup, case, "Wait one more month")
    assert case.status == "monitoring"
    assert world.query(Action).filter_by(case_id=case.id, type="continue_monitoring").one().status == "planned"


@needs_data
def test_a_refused_referral_returns_to_review_when_nothing_is_left_open(world):
    case = a_case(world, ("monitor",))
    rm, sup = rm_acc(world, case), boss(world)
    service.start_review(world, rm, case)
    call = service.add_action(world, rm, case, "contact_customer")
    service.add_action(world, rm, case, "refer_department", notes="Credit")
    service.update_action(world, rm, call, "in_progress")                   # other open actions still move while it waits
    service.update_action(world, rm, call, "done", outcome="Spoke with the finance director")
    assert case.status == "action_open"                                     # still waiting, so the case does not move
    service.refuse(world, sup, case, "Not needed after the call")
    assert case.status == "rm_review"


# ------------------------------------------------------------------------------------------------ who may decide
@needs_data
def test_nothing_else_moves_the_case_while_it_waits(world):
    case = a_case(world, GATED)
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "x", "no_action_needed")
    for step in (lambda: service.close(world, rm, case, "again", "no_action_needed"),
                 lambda: service.add_action(world, rm, case, "contact_customer"),
                 lambda: service.add_action(world, rm, case, "escalate_supervisor", notes="y")):
        with pytest.raises(service.WorkflowError) as err:
            step()
        assert err.value.code == "awaiting_approval"
    assert world.query(ApprovalRequest).filter_by(case_id=case.id).count() == 1


@needs_data
def test_only_a_supervisor_of_the_rms_team_decides(world):
    case = a_case(world, GATED)
    rm = rm_acc(world, case)
    service.start_review(world, rm, case)
    service.close(world, rm, case, "x", "no_action_needed")
    with pytest.raises(service.Forbidden) as err:
        service.approve(world, rm, case, "")
    assert err.value.code == "approval_needs_team_supervisor"
    junior = acc(world, user(world, "junior.food"))
    if junior.sees_case(case.id):
        with pytest.raises(service.Forbidden):
            service.approve(world, junior, case, "")
    outsider = acc(world, second_supervisor(world, in_team=False))
    assert outsider.sees_case(case.id)
    for step in (lambda: service.approve(world, outsider, case, ""), lambda: service.refuse(world, outsider, case, "no")):
        with pytest.raises(service.Forbidden) as err:
            step()
        assert err.value.code == "approval_needs_team_supervisor"
    assert service.pending_approval(world, case) is not None and world.query(ApprovalDecision).count() == 0
    assert world.query(AuditEntry).filter_by(object_ref=str(case.id), outcome="denied").count() >= 3


@needs_data
def test_the_requester_cannot_approve_their_own_request(world):
    case = a_case(world, GATED)
    first, second = boss(world), acc(world, second_supervisor(world, in_team=True))
    service.start_review(world, first, case)
    service.close(world, first, case, "Reviewed with the RM", "no_action_needed")
    with pytest.raises(service.Forbidden) as err:
        service.approve(world, first, case, "")
    assert err.value.code == "cannot_approve_own_request"
    assert service.next_step(world, case, [])["user_id"] == second.user.id   # the other supervisor is asked
    service.approve(world, second, case, "")
    assert case.status == "closed"


@needs_data
def test_a_gated_step_is_refused_when_no_other_supervisor_could_approve_it(world):
    case = a_case(world, GATED)
    sup = boss(world)                                                       # the only supervisor of the team
    service.start_review(world, sup, case)
    with pytest.raises(service.WorkflowError) as err:
        service.close(world, sup, case, "Reviewed", "no_action_needed")
    assert err.value.code == "no_supervisor_to_approve"
    assert case.status == "rm_review" and service.pending_approval(world, case) is None


@needs_data
def test_deciding_with_nothing_pending_is_refused(world):
    case = a_case(world, GATED)
    service.start_review(world, rm_acc(world, case), case)
    with pytest.raises(service.WorkflowError) as err:
        service.approve(world, boss(world), case, "")
    assert err.value.code == "no_pending_approval"


# ------------------------------------------------------------------------------------------------ other paths unchanged
@needs_data
def test_paths_outside_the_gate_behave_as_before(world):
    low = a_case(world, ("monitor",))
    rm = rm_acc(world, low)
    service.start_review(world, rm, low)
    service.close(world, rm, low, "Seasonal, as the customer said", "no_action_needed")
    assert low.status == "closed" and events(world, low)[-1] == "close"
    high = a_case(world, GATED)
    rm = rm_acc(world, high)
    service.start_review(world, rm, high)
    a = service.add_action(world, rm, high, "contact_customer")
    assert a is not None and high.status == "action_open"
    assert world.query(ApprovalRequest).count() == 0


def test_recommendation_status_has_room_for_the_wait():
    assert "awaiting_approval" in R.STATUSES
    assert R.status_of("rm_review", [], None, awaiting=True) == "awaiting_approval"
    assert R.status_of("closed", [], None, awaiting=True) == "closed"
    assert R.status_of("rm_review", [], None) == "open"


# ------------------------------------------------------------------------------------------------ the API
@needs_data
def test_the_api_offers_approve_and_refuse_only_to_who_may_decide(tmp_path):
    from fastapi.testclient import TestClient
    from tests.ops_fixtures import PASSWORD
    from washeej.api import server
    from washeej.ops import web
    from washeej.ops.models import Detection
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
            case = a_case(s, GATED)
            ref, rm = s.get(Detection, case.detection_id).alert_ref, s.get(User, case.rm_user_id).email.split("@")[0]

        def client(handle):
            c = TestClient(server.app, base_url="http://testserver")
            assert c.post("/api/auth/login", json={"email": f"{handle}@washeej.example", "password": PASSWORD}).status_code == 200
            return c
        rmc, supc = client(rm), client("supervisor")
        assert rmc.post(f"/api/ops/cases/{ref}/start_review", json={}).status_code == 200
        w = rmc.post(f"/api/ops/cases/{ref}/close", json={"note": "Reviewed", "resolution": "no_action_needed"}).json()
        assert w["status"] == "rm_review" and w["approval"]["kind"] == "close" and w["approval"]["note"] == "Reviewed"
        assert w["next"]["step"] == "approve_or_refuse" and "approve" not in w["allowed"] and "close" not in w["allowed"]
        assert w["recommendation"]["status"] == "awaiting_approval"
        r = rmc.post(f"/api/ops/cases/{ref}/approve", json={})
        assert r.status_code == 403 and r.json()["code"] == "approval_needs_team_supervisor"
        w = supc.get(f"/api/ops/cases/{ref}").json()
        assert {"approve", "refuse"} <= set(w["allowed"])
        r = supc.post(f"/api/ops/cases/{ref}/refuse", json={"note": ""})
        assert r.status_code == 409 and r.json()["code"] == "refusal_needs_note"
        w = supc.post(f"/api/ops/cases/{ref}/approve", json={"note": "Agreed"}).json()
        assert w["status"] == "closed" and w["approval"] is None and w["outcome"] == "Reviewed"
        assert [h["event"] for h in w["history"]][-3:] == ["approval_asked:close", "approval_granted", "close"]
    finally:
        web.disable(server.app)
        server.SIM.engine, server.SIM.decisions = saved


# ------------------------------------------------------------------------------------------------ migration 0006
def test_0006_up_down_up_and_models_agree(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from washeej.ops.models import Base
    url = platform_url(tmp_path)
    db.upgrade(url)
    e = db.make_engine(url)
    with e.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
    assert {"approval_requests", "approval_decisions"} <= set(sa.inspect(e).get_table_names())
    e.dispose()
    db.downgrade(url, "0005")
    e = db.make_engine(url)
    assert "approval_requests" not in sa.inspect(e).get_table_names()
    e.dispose()
    db.upgrade(url)


@needs_data
def test_0006_upgrades_a_database_that_already_holds_cases_and_will_not_go_down_over_approvals(tmp_path):
    from tests.ops_fixtures import PASSWORD
    from washeej.ops import seed
    url = platform_url(tmp_path)
    db.upgrade(url)                                 # filled through today's models, then taken down to 0005 (slice d adds columns)
    engine = db.make_engine(url)
    with db.sessions(engine).begin() as s:
        seed.seed(s, "team_v1", PASSWORD)
        service.sync_cases(s, engine_state())
        before = {t: s.execute(sa.text(f"select count(*) from {t}")).scalar() for t in ("cases", "case_events", "recommendations")}
    engine.dispose()
    assert before["cases"] > 0
    db.downgrade(url, "0005")                                                 # a database in use before slice c
    db.upgrade(url)
    engine = db.make_engine(url)
    with db.sessions(engine).begin() as s:
        assert {t: s.execute(sa.text(f"select count(*) from {t}")).scalar() for t in before} == before
        case = a_case(s, ("monitor",))
        rm = rm_acc(s, case)
        service.start_review(s, rm, case)
        service.add_action(s, rm, case, "refer_department", notes="x")      # waits; records no outcome
    engine.dispose()
    db.downgrade(url, "0006")                                                 # 0007 holds no outcome here, so it steps down
    with pytest.raises(Exception, match="history"):
        db.downgrade(url, "0005")
    e = db.make_engine(url)
    with e.connect() as c:
        assert c.execute(sa.text("select count(*) from approval_requests")).scalar() == 1
        assert c.execute(sa.text("select version_num from alembic_version")).scalar() == "0006"
    e.dispose()


def test_a_database_provisioned_before_0006_protects_the_approval_history(postgres):  # noqa: F811
    from tests.test_s3_tables import _provision_roles
    owner_url = _fresh_database(postgres, "wj_s5c_upgraded")
    db.upgrade(owner_url, "0005")
    before = ROLES_SQL.read_text(encoding="utf-8").replace(", approval_requests, approval_decisions", "")
    assert before != ROLES_SQL.read_text(encoding="utf-8")
    app_url = _provision_roles(owner_url, before)                             # the role script as it was before 0006
    db.upgrade(owner_url)
    app = db.make_engine(app_url)
    for table in ("approval_requests", "approval_decisions"):
        for forbidden in (f"UPDATE {table} SET created_at = created_at", f"DELETE FROM {table}"):
            with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
                c.exec_driver_sql(forbidden)
    with app.begin() as c:
        assert c.exec_driver_sql("SELECT count(*) FROM approval_requests").scalar() == 0
    app.dispose()

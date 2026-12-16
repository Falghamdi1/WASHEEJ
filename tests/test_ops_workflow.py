"""Case to action: who may move a case where, notifications, and the audit trail. SYNTHETIC DATA."""
import pytest

from tests.ops_fixtures import engine_state, needs_data, seeded, platform_url

pytest.importorskip("sqlalchemy")

from washeej.ops import policy, service                                  # noqa: E402
from washeej.ops.models import Action, AuditEntry, Case, CaseEvent, Detection, Escalation, Notification, User   # noqa: E402

pytestmark = needs_data


@pytest.fixture
def world(tmp_path):
    engine, Session = seeded(platform_url(tmp_path))
    s = Session()
    service.sync_cases(s, engine_state())
    s.commit()
    yield s
    s.close()
    engine.dispose()


def user(s, email):
    return s.query(User).filter_by(email=email + "@washeej.example").one()


def acc(s, email):
    return policy.access_for(s, user(s, email), "team_v1")


def a_case_for(s, assignee_email) -> Case:
    return s.query(Case).filter_by(assignee_id=user(s, assignee_email).id, status="new").order_by(Case.id).first()


def rm_of(s, case) -> User:
    return s.get(User, case.rm_user_id)


def acc_rm(s, case):
    return policy.access_for(s, rm_of(s, case), "team_v1")


def notices(s, u, kind=None):
    q = s.query(Notification).filter_by(user_id=u.id)
    return (q.filter_by(kind=kind) if kind else q).all()


def test_only_cases_that_reach_a_person_are_stored_once(world):
    e = engine_state()
    wanted = {c.case_id for c in e.cases.values() if c.status == "open"}
    stored = {d.alert_ref for d in world.query(Detection)}
    assert stored == wanted and world.query(Case).count() == len(wanted) > 0
    assert service.sync_cases(world, e) == 0


def test_a_new_case_goes_to_a_junior_when_one_covers_it_else_to_the_manager_and_they_are_told(world):
    junior = user(world, "junior.food")
    case = a_case_for(world, "junior.food")
    assert case is not None and case.rm_user_id and case.rm_user_id != junior.id
    assert any(n.case_id == case.id for n in notices(world, junior, "new_case"))
    other = world.query(Case).filter(Case.assignee_id == Case.rm_user_id).first()
    assert other is not None and notices(world, world.get(User, other.rm_user_id), "new_case")


def test_junior_escalates_to_the_manager_who_acts_and_closes(world):
    case = a_case_for(world, "junior.food")
    junior, manager = acc(world, "junior.food"), acc_rm(world, case)
    service.start_review(world, junior, case)
    assert case.status == "in_review"
    service.escalate(world, junior, case, "Payroll fell for three months")
    assert case.status == "escalated" and notices(world, rm_of(world, case), "escalated")
    assert world.query(Escalation).filter_by(case_id=case.id).one().to_user_id == case.rm_user_id
    service.accept(world, manager, case)
    action = service.add_action(world, manager, case, "relationship_review", notes="Book a review")
    assert case.status == "action_open" and action.status == "planned" and action.owner_id == manager.user.id
    with pytest.raises(service.WorkflowError):
        service.close(world, manager, case, "done")                       # an action is still open
    service.update_action(world, manager, action, "in_progress")
    with pytest.raises(service.WorkflowError):
        service.update_action(world, manager, action, "done")             # done needs an outcome
    service.update_action(world, manager, action, "done", outcome="Customer is moving payroll providers")
    assert action.completed_at and case.status == "rm_review"
    service.close(world, manager, case, "Review held; follow-up agreed", "no_action_needed")   # slice d: an outcome
    assert case.concern == "early_warning" and case.status == "rm_review"     # Stage 5 slice c: this case is early_warning, so closing it waits for a supervisor
    service.approve(world, acc(world, "supervisor"), case)
    assert case.status == "closed"
    trail = [e.event for e in world.query(CaseEvent).filter_by(case_id=case.id).order_by(CaseEvent.id)]
    assert trail == ["created", "start_review", "escalate", "accept", "add_action:relationship_review", "action:in_progress",
                     "action:done", "approval_asked:close", "approval_granted", "close"]
    assert world.query(AuditEntry).filter_by(object_type="case", object_ref=str(case.id)).count() >= 7


@pytest.mark.parametrize("op", ["accept", "close", "add_action", "return_from_supervisor"])
def test_a_junior_cannot_do_a_managers_step(world, op):
    case = a_case_for(world, "junior.food")
    junior = acc(world, "junior.food")
    call = {"accept": lambda: service.accept(world, junior, case), "close": lambda: service.close(world, junior, case, "x"),
            "add_action": lambda: service.add_action(world, junior, case, "contact_customer"),
            "return_from_supervisor": lambda: service.return_from_supervisor(world, junior, case, "x")}[op]
    with pytest.raises(service.Forbidden):
        call()
    assert case.status == "new"


@pytest.mark.parametrize("email", ["analyst", "admin"])
def test_read_only_and_admin_roles_cannot_move_a_case(world, email):
    case = world.query(Case).first()
    with pytest.raises((service.Forbidden, service.NotFound)):
        service.start_review(world, acc(world, email), case)


def test_illegal_transitions_are_refused(world):
    case = a_case_for(world, "junior.food")
    manager = acc_rm(world, case)
    for call in (lambda: service.accept(world, manager, case),                          # not escalated
                 lambda: service.add_action(world, manager, case, "contact_customer"),   # not yet reviewed
                 lambda: service.return_from_supervisor(world, acc(world, "supervisor"), case, "x"),
                 lambda: service.close(world, manager, case, "x")):                       # still new
        with pytest.raises(service.WorkflowError):
            call()
    service.start_review(world, manager, case)
    assert case.status == "rm_review"                                       # a manager goes straight to review
    with pytest.raises(service.WorkflowError):
        service.start_review(world, manager, case)
    with pytest.raises(service.WorkflowError):
        service.add_action(world, manager, case, "wire_money")              # not in the closed list
    with pytest.raises(service.WorkflowError):
        service.add_action(world, manager, case, "close_with_explanation")  # needs the explanation


def test_closing_and_monitoring_actions_move_the_case(world):
    case = a_case_for(world, "junior.food")
    manager = acc_rm(world, case)
    service.start_review(world, manager, case)
    service.add_action(world, manager, case, "continue_monitoring", notes="Check next month")
    assert case.status == "monitoring"
    service.resume(world, manager, case)
    assert case.status == "rm_review"
    service.add_action(world, manager, case, "close_with_explanation", notes="Known seasonal closure", resolution="seasonal_or_one_off")
    assert case.concern == "early_warning" and case.status == "rm_review"     # Stage 5 slice c: this case is early_warning, so closing it waits for a supervisor
    service.approve(world, acc(world, "supervisor"), case)
    a = world.query(Action).filter_by(case_id=case.id, type="close_with_explanation").one()
    assert case.status == "closed" and a.status == "done" and a.outcome
    assert all(x.status in ("done", "cancelled") for x in world.query(Action).filter_by(case_id=case.id))


def test_escalation_to_a_supervisor_and_back(world):
    case = a_case_for(world, "junior.food")
    manager, boss = acc_rm(world, case), acc(world, "supervisor")
    service.start_review(world, manager, case)
    action = service.add_action(world, manager, case, "escalate_supervisor", notes="Large exposure")
    assert case.status == "with_supervisor" and notices(world, boss.user, "to_supervisor")
    service.return_from_supervisor(world, boss, case, "Proceed with the review")
    assert case.status == "rm_review" and action.status == "done" and notices(world, rm_of(world, case), "returned")
    assert service.next_step(world, case, [action])["step"] == "choose_action"      # the step itself is still to do


def test_nothing_is_visible_or_changeable_outside_the_users_grants(world):
    junior = acc(world, "junior.food")
    outside = (world.query(Case).join(Detection, Case.detection_id == Detection.id)
               .filter(Detection.customer_id.notin_(junior.customer_ids)).first())
    assert outside is not None
    with pytest.raises(service.NotFound):
        service.start_review(world, junior, outside)
    assert not junior.sees_case(outside.id)


def test_requests_arriving_together_store_each_case_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    from washeej.ops.web import Platform
    url = platform_url(tmp_path)
    engine, Session = seeded(url)
    engine.dispose()
    plat = Platform(url, SimpleNamespace(engine=engine_state()))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda _: plat.sync(), range(8)))
    with plat.Session() as s:
        assert s.query(Detection).count() == sum(c.status == "open" for c in engine_state().cases.values())
    plat.engine.dispose()


def test_a_manager_does_not_escalate_a_case_to_themselves(world):
    case = a_case_for(world, "junior.food")
    with pytest.raises(service.WorkflowError):
        service.escalate(world, acc_rm(world, case), case, "please review")
    assert case.status == "new"

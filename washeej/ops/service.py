"""Case to action. Every change checks the role, the user's scope and the current status, then writes the case history,
the audit trail and any in-application notification. Nothing here changes a verdict or contacts anyone."""
from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from washeej.ops import audit, policy, recommendations
from washeej.ops.models import (ACTION_TYPES, RESOLUTIONS, Action, ApprovalDecision, ApprovalRequest, Case, CaseEvent, Customer, Detection,
                                Escalation, EvidenceRow, Grant, Notification, Sector, Team, TeamMember, User, now)
from washeej.workflow import report_hash


class Refusal(Exception):
    """A refused step. `code` is stable (washeej/api/refusal.py CODES); the message is the English detail."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class WorkflowError(Refusal):
    """The step is not allowed from where the case or action stands."""


class Forbidden(Refusal):
    """The role may not do this."""


class NotFound(Refusal):
    """Outside the user's scope, or not there: the two are deliberately indistinguishable."""


# ------------------------------------------------------------------------------------------------ cases from the engine
def _covering(s: Session, customer: Customer, role: str, kinds: tuple[str, ...]) -> User | None:
    """The active user of `role` whose grants cover the customer, most specific grant first."""
    sector = s.get(Sector, customer.sector_id).code
    wanted = {"customer": customer.customer_ref, "portfolio": customer.rm_code, "sector": sector}
    for kind in kinds:
        u = s.scalars(select(User).join(Grant, Grant.user_id == User.id)
                      .where(User.role == role, User.active.is_(True), Grant.kind == kind, Grant.value == wanted[kind])
                      .order_by(User.id)).first()
        if u:
            return u
    return None


def notify(s: Session, user_id: int | None, case: Case, kind: str) -> None:
    if user_id:
        s.add(Notification(user_id=user_id, case_id=case.id, kind=kind))


def sync_cases(s: Session, engine) -> int:
    """Store the engine's open cases that are not stored yet. Returns how many were added."""
    with engine.lock:
        cases = [(c, engine.alerts[c.case_id], engine.investigations[c.case_id]) for c in engine.cases.values() if c.status == "open"]
    known = set(s.scalars(select(Detection.alert_ref).where(Detection.dataset == engine.dataset)))
    added = 0
    for c, alert, inv in cases:
        if c.case_id in known:
            continue
        customer = s.scalars(select(Customer).where(Customer.dataset == engine.dataset, Customer.customer_ref == c.customer_id)).first()
        if customer is None:                                   # not seeded: it cannot be assigned or protected, so not stored
            continue
        det = Detection(customer_id=customer.id, dataset=engine.dataset, alert_ref=c.case_id, tier=c.tier, trigger=c.trigger,
                        data_month=pd.Timestamp(c.data_month).date())
        s.add(det)
        s.flush()
        s.add_all(EvidenceRow(detection_id=det.id, evidence_ref=e.evidence_id, tool=e.tool, hypothesis=e.hypothesis, direction=e.direction,
                              strength=e.strength, values=dict(e.values), text=e.text, available=e.available)
                  for e in inv.diagnosis.evidence)
        rm = _covering(s, customer, "rm", ("customer", "portfolio", "sector"))
        junior = _covering(s, customer, "junior", ("customer", "portfolio", "sector"))
        assignee = junior or rm
        case = Case(detection_id=det.id, verdict=c.verdict, confidence=c.confidence, concern=c.concern or "monitor", status="new",
                    assignee_id=assignee.id if assignee else None, rm_user_id=rm.id if rm else None,
                    report_sha256=report_hash(inv.report))
        s.add(case)
        s.flush()
        created = CaseEvent(case_id=case.id, event="created", to_status="new")
        s.add(created)
        s.flush()
        recommendations.record(s, case, inv, at=created.created_at)          # Stage 5 slice b: fixed facts, history
        notify(s, case.assignee_id, case, "new_case")
        added += 1
    s.flush()
    return added


# ------------------------------------------------------------------------------------------------ where a case stands
ROUTING_ACTIONS = recommendations.ROUTING_ACTIONS            # finishing these does not carry out the step


def next_step(s: Session, case: Case, actions: list[Action]) -> dict | None:
    """The one thing the case is waiting for, and whose it is. None when closed."""
    open_ = [a for a in actions if a.status in ("planned", "in_progress")]
    if case.status == "closed":
        return None
    waiting = pending_approval(s, case)
    if waiting is not None:
        approvers = approvers_for(s, case, waiting.requested_by)
        return dict(step="approve_or_refuse", user_id=approvers[0] if approvers else None)
    if case.status == "new":
        return dict(step="review", user_id=case.assignee_id)
    if case.status == "in_review":
        junior = case.assignee_id != case.rm_user_id
        return dict(step="escalate_or_finish" if junior else "choose_action", user_id=case.assignee_id)
    if case.status == "escalated":
        return dict(step="accept", user_id=case.rm_user_id)
    if case.status == "with_supervisor":
        supervisors = _supervisors_of(s, case.rm_user_id)
        return dict(step="supervisor_decides", user_id=supervisors[0] if supervisors else None)
    if case.status == "monitoring":
        return dict(step="check_again", user_id=case.rm_user_id)
    if open_:
        return dict(step="carry_out", user_id=open_[-1].owner_id, action=open_[-1].type)
    if any(a.status == "done" and a.type not in ROUTING_ACTIONS for a in actions):
        return dict(step="close_or_follow_up", user_id=case.rm_user_id)
    return dict(step="choose_action", user_id=case.rm_user_id)


def contact_state(actions: list[Action]) -> str:
    """none, pending or done: what has been recorded about contacting the customer. Nothing is sent by the system."""
    contacts = [a for a in actions if a.type == "contact_customer" and a.status != "cancelled"]
    if any(a.status in ("planned", "in_progress") for a in contacts):
        return "pending"
    return "done" if contacts else "none"


# ------------------------------------------------------------------------------------------------ transitions
# operation -> (capability, statuses it may start from, status it leads to)
TRANSITIONS = {
    "start_review": ("escalate", {"new"}, "in_review"),
    "escalate": ("escalate", {"new", "in_review"}, "escalated"),
    "accept": ("act", {"escalated"}, "rm_review"),
    "resume": ("act", {"monitoring"}, "rm_review"),
    "return_from_supervisor": ("act", {"with_supervisor"}, "rm_review"),
    "close": ("act", {"in_review", "rm_review", "monitoring"}, "closed"),
}
EVENT_LENGTH = CaseEvent.__table__.c.event.type.length
ACTION_FROM = {"rm_review", "action_open", "monitoring"}
ACTION_STEPS = {"planned": {"in_progress", "cancelled"}, "in_progress": {"done", "cancelled"}, "done": set(), "cancelled": set()}


def _check(s: Session, access: policy.Access, case: Case, capability: str, operation: str) -> None:
    if not access.sees_case(case.id):
        audit.record(s, access.user.id, operation, "case", case.id, outcome="denied", detail="outside scope")
        raise NotFound("case_not_found", "case not found")
    if not access.can(capability):
        audit.record(s, access.user.id, operation, "case", case.id, outcome="denied", detail=f"role {access.user.role}")
        raise Forbidden("role_not_allowed", f"role '{access.user.role}' may not {operation}")


def _move(s: Session, access: policy.Access, case: Case, event: str, to: str, note: str = "", resolution: str | None = None) -> None:
    if len(event) > EVENT_LENGTH:                       # PostgreSQL refuses it; SQLite would store it silently
        raise ValueError(f"case event name longer than {EVENT_LENGTH} characters: {event}")
    s.add(CaseEvent(case_id=case.id, actor_id=access.user.id, event=event, from_status=case.status, to_status=to, note=note,
                    resolution=resolution))
    audit.record(s, access.user.id, event, "case", case.id, detail=f"{case.status} -> {to}")
    case.status = to
    s.flush()


def _transition(s: Session, access: policy.Access, case: Case, operation: str, note: str = "", to: str | None = None,
                approved: bool = False, resolution: str | None = None) -> None:
    capability, sources, target = TRANSITIONS[operation]
    _check(s, access, case, capability, operation)
    if not approved:
        _not_waiting(s, case)
    if case.status not in sources:
        raise WorkflowError("step_not_allowed_in_status", f"cannot {operation} a case that is '{case.status}'")
    _move(s, access, case, operation, to or target, note, resolution)


def start_review(s: Session, access: policy.Access, case: Case) -> None:
    manager = access.user.role in ("rm", "supervisor")
    _transition(s, access, case, "start_review", to="rm_review" if manager else None)


def escalate(s: Session, access: policy.Access, case: Case, reason: str) -> None:
    if not reason.strip():
        raise WorkflowError("escalation_needs_reason", "an escalation needs a reason")
    if case.rm_user_id is None:
        raise WorkflowError("no_rm_covers_customer", "no relationship manager covers this customer")
    if case.rm_user_id == access.user.id:
        raise WorkflowError("rm_cannot_escalate_own", "you are this case's relationship manager: review it, or escalate to a supervisor")
    _transition(s, access, case, "escalate", reason)
    s.add(Escalation(case_id=case.id, from_user_id=access.user.id, to_user_id=case.rm_user_id, reason=reason.strip()))
    notify(s, case.rm_user_id, case, "escalated")
    s.flush()


def accept(s: Session, access: policy.Access, case: Case) -> None:
    _transition(s, access, case, "accept")
    for e in s.scalars(select(Escalation).where(Escalation.case_id == case.id, Escalation.resolved_at.is_(None))):
        e.resolved_at = now()
    s.flush()


def _open_actions(s: Session, case: Case) -> list[Action]:
    return list(s.scalars(select(Action).where(Action.case_id == case.id, Action.status.in_(("planned", "in_progress")))))


def _end_monitoring(s: Session, case: Case, why: str) -> None:
    for a in _open_actions(s, case):
        if a.type == "continue_monitoring":
            a.status, a.outcome, a.completed_at = "done", why, now()
    s.flush()


def resume(s: Session, access: policy.Access, case: Case) -> None:
    _transition(s, access, case, "resume")
    _end_monitoring(s, case, "review resumed")


def _check_resolution(resolution: str | None) -> str:
    """Closing records one outcome from the closed list (slice d, S5-5)."""
    if not (resolution or "").strip():
        raise WorkflowError("close_needs_outcome", "closing a case needs an outcome from the list")
    if resolution not in RESOLUTIONS:
        raise WorkflowError("unknown_outcome", f"unknown outcome '{resolution}'")
    return resolution


def close(s: Session, access: policy.Access, case: Case, explanation: str, resolution: str = "", _approved: bool = False) -> None:
    _check(s, access, case, "act", "close")
    if not _approved:
        _not_waiting(s, case)
    if not explanation.strip():
        raise WorkflowError("close_needs_explanation", "closing a case needs an explanation")
    if any(a.type != "continue_monitoring" for a in _open_actions(s, case)):
        raise WorkflowError("open_actions_first", "finish or cancel the open actions first")
    if case.status not in TRANSITIONS["close"][1]:
        raise WorkflowError("step_not_allowed_in_status", f"cannot close a case that is '{case.status}'")
    _check_resolution(resolution)
    if not _approved and needs_approval("close", case.concern):
        _ask_approval(s, access, case, "close", explanation.strip(), resolution=resolution)
        return
    _transition(s, access, case, "close", explanation.strip(), approved=_approved, resolution=resolution)
    _end_monitoring(s, case, "ended when the case was closed")


def return_from_supervisor(s: Session, access: policy.Access, case: Case, note: str) -> None:
    if access.user.role != "supervisor":
        _check(s, access, case, "act", "return_from_supervisor")
        raise Forbidden("supervisor_only_return", "only a supervisor returns an escalation")
    _transition(s, access, case, "return_from_supervisor", note)
    for a in _open_actions(s, case):
        if a.type == "escalate_supervisor":
            a.status, a.outcome, a.completed_at = "done", note or "returned", now()
    notify(s, case.rm_user_id, case, "returned")
    s.flush()


def _supervisors_of(s: Session, user_id: int | None) -> list[int]:
    return list(s.scalars(select(Team.supervisor_id).join(TeamMember, TeamMember.team_id == Team.id).where(TeamMember.user_id == user_id)))


def add_action(s: Session, access: policy.Access, case: Case, type_: str, notes: str = "", owner_id: int | None = None,
               due_on: date | None = None, resolution: str | None = None, _approved: bool = False) -> Action | None:
    """The new action, or None when the step waits for a supervisor's approval (needs_approval)."""
    _check(s, access, case, "act", "add_action")
    if not _approved:
        _not_waiting(s, case)
    if type_ not in ACTION_TYPES:
        raise WorkflowError("unknown_action_type", f"unknown action type '{type_}'")
    if case.status not in ACTION_FROM:
        raise WorkflowError("action_not_allowed_in_status", f"cannot add an action to a case that is '{case.status}'")
    if type_ == "close_with_explanation" and not notes.strip():
        raise WorkflowError("close_needs_explanation", "closing a case needs an explanation")
    if type_ == "close_with_explanation" and _open_actions(s, case):
        raise WorkflowError("open_actions_first", "finish or cancel the open actions first")
    resolution = _check_resolution(resolution) if type_ == "close_with_explanation" else None     # other actions record none
    owner = s.get(User, owner_id) if owner_id else access.user
    if owner is None or not policy.access_for(s, owner, access.dataset).sees_case(case.id) or owner.role not in ("rm", "supervisor"):
        raise WorkflowError("owner_not_eligible", "the owner must be a manager or supervisor who can see this case")
    if not _approved and needs_approval(type_, case.concern):
        _ask_approval(s, access, case, type_, notes.strip(), owner_id=owner.id, due_on=due_on, resolution=resolution)
        return None
    rec = recommendations.current(s, case)
    action = Action(case_id=case.id, type=type_, owner_id=owner.id, notes=notes.strip(), due_on=due_on,
                    recommendation_id=rec.id if rec else None)
    s.add(action)
    s.flush()
    to = {"escalate_supervisor": "with_supervisor", "continue_monitoring": "monitoring", "close_with_explanation": "closed"}.get(type_, "action_open")
    if type_ == "close_with_explanation":
        action.status, action.outcome, action.completed_at = "done", notes.strip(), now()
    _move(s, access, case, f"add_action:{type_}", to, notes.strip(), resolution)
    if type_ == "escalate_supervisor":
        for supervisor in _supervisors_of(s, case.rm_user_id):
            notify(s, supervisor, case, "to_supervisor")
    elif owner.id != access.user.id:
        notify(s, owner.id, case, "action_assigned")
    s.flush()
    return action


def update_action(s: Session, access: policy.Access, action: Action, status: str, outcome: str = "", notes: str | None = None) -> None:
    case = s.get(Case, action.case_id)
    _check(s, access, case, "act", "update_action")
    if status not in ACTION_STEPS[action.status]:
        raise WorkflowError("action_step_not_allowed", f"an action cannot go from '{action.status}' to '{status}'")
    if action.type == "escalate_supervisor" and status != "cancelled":
        raise WorkflowError("supervisor_escalation_returned_by_supervisor", "a supervisor escalation is finished by the supervisor returning it")
    if status == "done" and not outcome.strip():
        raise WorkflowError("action_done_needs_outcome", "a finished action needs an outcome")
    if status == "cancelled" and not (notes or outcome).strip():
        raise WorkflowError("action_cancel_needs_reason", "a cancelled action needs a reason")
    action.status = status
    if notes:
        action.notes = notes.strip()
    if status in ("done", "cancelled"):
        action.outcome, action.completed_at = outcome.strip() or (notes or "").strip(), now()
    s.flush()
    finished = not _open_actions(s, case) and pending_approval(s, case) is None      # a waiting case does not move
    to = "rm_review" if finished and case.status in ("action_open", "monitoring", "with_supervisor") else case.status
    _move(s, access, case, f"action:{status}", to, outcome.strip() or (notes or "").strip())


# ------------------------------------------------------------------------------------------------ supervisor approval
# Stage 5 slice c (S5-4, docs/program/19_Stage5_Plan.md). Narrow on purpose: closing a case at one of these concern levels
# (either way of closing), and a referral to another department at any level. Everything else is unchanged.
APPROVAL_CONCERNS = ("early_warning", "high_priority")
CLOSING = ("close", "close_with_explanation")


def needs_approval(step: str, concern: str) -> bool:
    return step == "refer_department" or (step in CLOSING and concern in APPROVAL_CONCERNS)


def pending_approval(s: Session, case: Case) -> ApprovalRequest | None:
    """The request this case is waiting on, if any (a request without an answer)."""
    return s.scalars(select(ApprovalRequest).outerjoin(ApprovalDecision, ApprovalDecision.request_id == ApprovalRequest.id)
                     .where(ApprovalRequest.case_id == case.id, ApprovalDecision.id.is_(None))
                     .order_by(ApprovalRequest.id.desc())).first()


def approvers_for(s: Session, case: Case, requester_id: int) -> list[int]:
    """Active supervisors of the RM's team, other than the person asking."""
    ids = [i for i in dict.fromkeys(_supervisors_of(s, case.rm_user_id)) if i != requester_id]
    active = set(s.scalars(select(User.id).where(User.id.in_(ids), User.active.is_(True), User.role == "supervisor")))
    return [i for i in ids if i in active]


def _not_waiting(s: Session, case: Case) -> None:
    if pending_approval(s, case) is not None:
        raise WorkflowError("awaiting_approval", "this case is waiting for a supervisor's approval")


def _ask_approval(s: Session, access: policy.Access, case: Case, kind: str, note: str, owner_id: int | None = None,
                  due_on: date | None = None, resolution: str | None = None) -> ApprovalRequest:
    approvers = approvers_for(s, case, access.user.id)
    if not approvers:
        raise WorkflowError("no_supervisor_to_approve", "no other supervisor of this team can approve this step")
    req = ApprovalRequest(case_id=case.id, kind=kind, requested_by=access.user.id, concern=case.concern, from_status=case.status,
                          note=note, owner_id=owner_id, due_on=due_on, resolution=resolution)
    s.add(req)
    s.flush()
    _move(s, access, case, f"approval_asked:{kind}", case.status, note)
    for approver in approvers:
        notify(s, approver, case, "approval_requested")
    s.flush()
    return req


def _decider(s: Session, access: policy.Access, case: Case, operation: str) -> ApprovalRequest:
    _check(s, access, case, "act", operation)
    req = pending_approval(s, case)
    if req is None:
        raise WorkflowError("no_pending_approval", "this case is not waiting for an approval")
    if access.user.role != "supervisor" or access.user.id not in _supervisors_of(s, case.rm_user_id):
        audit.record(s, access.user.id, operation, "case", case.id, outcome="denied", detail="not a supervisor of the RM's team")
        raise Forbidden("approval_needs_team_supervisor", "only a supervisor of the relationship manager's team can decide this")
    if access.user.id == req.requested_by:
        audit.record(s, access.user.id, operation, "case", case.id, outcome="denied", detail="own request")
        raise Forbidden("cannot_approve_own_request", "you asked for this step: another supervisor must decide it")
    return req


def approve(s: Session, access: policy.Access, case: Case, note: str = "") -> None:
    """Carry out the step as it was asked for. The approver's click does it; the requester's explanation or notes go with it."""
    req = _decider(s, access, case, "approve")
    _move(s, access, case, "approval_granted", case.status, note.strip())
    action = None
    if req.kind == "close":
        close(s, access, case, req.note, req.resolution or "", _approved=True)
    else:
        action = add_action(s, access, case, req.kind, req.note, req.owner_id, req.due_on, resolution=req.resolution, _approved=True)
    s.add(ApprovalDecision(request_id=req.id, decided_by=access.user.id, decision="approved", note=note.strip(),
                           action_id=action.id if action else None))
    notify(s, req.requested_by, case, "approval_granted")
    s.flush()


def refuse(s: Session, access: policy.Access, case: Case, note: str) -> None:
    """Nothing is carried out. The case goes back to where it stood, or to review if nothing is left open there."""
    req = _decider(s, access, case, "refuse")
    if not note.strip():
        raise WorkflowError("refusal_needs_note", "a refusal needs a note")
    s.add(ApprovalDecision(request_id=req.id, decided_by=access.user.id, decision="refused", note=note.strip()))
    s.flush()
    back = case.status
    if back in ("action_open", "monitoring") and not _open_actions(s, case):
        back = "rm_review"
    _move(s, access, case, "approval_refused", back, note.strip())
    notify(s, req.requested_by, case, "approval_refused")
    s.flush()

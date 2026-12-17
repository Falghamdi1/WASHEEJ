"""Platform mode: switching it on, and the /api/ops routes. Who may see what is in access.py and policy.py."""
from __future__ import annotations

import os
import threading
from datetime import date

from fastapi import APIRouter, Body, Depends, FastAPI, Query, Request
from washeej import i18n
from washeej.api.refusal import refuse
from sqlalchemy import select
from sqlalchemy.orm import Session

from washeej.api.paging import Limit, Offset, one_of, page
from washeej.ops import audit, db, policy, recommendations, service
from washeej.ops.decision_store import DbDecisionLog
from washeej.ops.access import Viewer, audit_now as _audit_now, case_or_404, viewer
from washeej.ops.models import (ACTION_TYPES, CASE_STATUSES, GRANT_KINDS, RESOLUTIONS, ROLES, Action, AuditEntry, Case, CaseEvent, Contact, Customer,
                                Detection, Grant, Investigation, Notification, User, now)
from washeej.ops.seed import DOMAIN
from washeej.playbook import PLAYBOOK
from washeej.team.concern import LEVELS

# demo perspective (the role it shows) -> the seeded demonstration account behind it
DEMO_ACCOUNTS = {"rm": "rm008", "junior": "junior.food", "supervisor": "supervisor", "analyst": "analyst", "admin": "admin"}


class Platform:
    def __init__(self, url: str, sim):
        self.engine = db.make_engine(url)
        self.Session = db.sessions(self.engine)
        self.sim = sim                                  # the replay: cases come from its engine
        self._lock = threading.Lock()

    def sync(self) -> None:
        """Store new engine cases. One at a time (one process), committed before the lock is released."""
        with self._lock, self.Session.begin() as s:
            service.sync_cases(s, self.sim.engine)


# ------------------------------------------------------------------------------------------------ /api/ops
router = APIRouter(prefix="/api/ops")


def signed_in(request: Request) -> Viewer:
    view = viewer(request)
    if not view.on:
        raise refuse(404, "platform_off")
    return view


def _wrap(fn):
    """Run a workflow step in one transaction and turn its refusals into HTTP answers (the refusal itself is kept)."""
    def run(request: Request):
        with request.app.state.platform.Session() as s:
            try:
                result = fn(s)
            except service.Forbidden as err:
                s.commit()
                raise refuse(403, err.code, str(err))
            except service.NotFound as err:
                s.commit()
                raise refuse(404, err.code, str(err))
            except service.WorkflowError as err:
                s.rollback()
                raise refuse(409, err.code, str(err))
            s.commit()
            return result
    return run


def _stored_case(s: Session, request: Request, view: Viewer, alert_ref: str) -> Case:
    case_or_404(request, view, request.app.state.platform.sim.engine, alert_ref)
    case = s.scalars(select(Case).join(Detection, Case.detection_id == Detection.id)
                     .where(Detection.alert_ref == alert_ref, Detection.dataset == view.access.dataset)).first()
    if case is None or not view.access.sees_case(case.id):
        raise refuse(404, "case_not_processed")
    return case


def _names(s: Session, ids) -> dict[int, str]:
    return {u.id: u.name for u in s.scalars(select(User).where(User.id.in_({i for i in ids if i})))}


def _allowed(s: Session, view: Viewer, case: Case, waiting) -> list[str]:
    if waiting is not None:                                  # nothing else moves the case while a step waits (slice c)
        deciders = service.approvers_for(s, case, waiting.requested_by)
        return ["approve", "refuse"] if view.access.can("act") and view.access.user.id in deciders else []
    out = [op for op, (capability, sources, _) in service.TRANSITIONS.items() if case.status in sources and view.access.can(capability)
           and (op != "return_from_supervisor" or view.access.user.role == "supervisor")
           and (op != "escalate" or case.rm_user_id != view.access.user.id)]
    if case.status in service.ACTION_FROM and view.access.can("act"):
        out.append("add_action")
    return sorted(out)


def _approval(waiting, names: dict[int, str]) -> dict | None:
    if waiting is None:
        return None
    return dict(kind=waiting.kind, requested_by=names.get(waiting.requested_by), requested_at=waiting.created_at.isoformat(),
                note=waiting.note, concern=waiting.concern, owner=names.get(waiting.owner_id), resolution=waiting.resolution,
                due_on=waiting.due_on and waiting.due_on.isoformat())


def _owners(s: Session, view: Viewer, case: Case) -> list[dict]:
    """Who an action on this case can be given to: managers and supervisors who can see it. Only for someone who may act."""
    if not view.access.can("act"):
        return []
    people = s.scalars(select(User).where(User.role.in_(("rm", "supervisor")), User.active.is_(True)).order_by(User.id))
    return [dict(id=u.id, name=u.name) for u in people if policy.access_for(s, u, view.access.dataset).sees_case(case.id)]


def _workflow(s: Session, view: Viewer, case: Case, alert_ref: str) -> dict:
    actions = list(s.scalars(select(Action).where(Action.case_id == case.id).order_by(Action.id)))
    history = list(s.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)))
    coming = service.next_step(s, case, actions)
    waiting = service.pending_approval(s, case)
    names = _names(s, [case.assignee_id, case.rm_user_id, coming and coming["user_id"], *[a.owner_id for a in actions],
                       *[h.actor_id for h in history], waiting and waiting.requested_by, waiting and waiting.owner_id])
    raised = next((h.actor_id for h in history if h.event == "escalate"), None)
    closing = recommendations.closing_event(history) if case.status == "closed" else None
    outcome = (closing.note if closing else "") \
        if case.status == "closed" else next((a.outcome for a in reversed(actions) if a.status == "done" and a.outcome and a.type not in service.ROUTING_ACTIONS), "")
    return dict(
        next=coming and dict(step=coming["step"], action=coming.get("action"), who=names.get(coming["user_id"]),
                             mine=coming["user_id"] == view.user_id),
        raised_by=names.get(raised), escalated_at=next((h.created_at.isoformat() for h in history if h.event == "escalate"), None),
        opened_at=history[0].created_at.isoformat() if history else None, contact=service.contact_state(actions), outcome=outcome,
        owners=_owners(s, view, case), recommendation=recommendations.view(s, case), approval=_approval(waiting, names),
        resolution=closing.resolution if closing else None, resolutions=list(RESOLUTIONS),
        case_id=alert_ref, status=case.status, allowed=_allowed(s, view, case, waiting), action_types=list(ACTION_TYPES),
        assignee=names.get(case.assignee_id), manager=names.get(case.rm_user_id), updated_at=case.updated_at.isoformat(),
        actions=[dict(id=a.id, type=a.type, status=a.status, owner=names.get(a.owner_id), due_on=a.due_on and a.due_on.isoformat(),
                      notes=a.notes, outcome=a.outcome, created_at=a.created_at.isoformat(),
                      completed_at=a.completed_at and a.completed_at.isoformat()) for a in actions],
        history=[dict(event=h.event, to=h.to_status, by=names.get(h.actor_id), note=h.note, at=h.created_at.isoformat(),
                      resolution=h.resolution) for h in history])


@router.get("/me")
def me(request: Request, view: Viewer = Depends(signed_in)):
    u = view.access.user
    return dict(name=u.name, email=u.email, role=u.role, customers=sorted(view.access.customer_refs),
                can=sorted(c for c in policy.CAPABILITIES if view.access.can(c)))


@router.get("/queue")
def queue(request: Request, status: str | None = None, concern: str | None = None, limit: int | None = Limit,
          offset: int | None = Offset, view: Viewer = Depends(signed_in)):
    """The stored cases this user may open and that the replay has reached. Optional filters and paging (slice e)."""
    engine = request.app.state.platform.sim.engine
    statuses, concerns = one_of("status", status, CASE_STATUSES), one_of("concern", concern, LEVELS)

    def run(s: Session):
        rows = s.execute(select(Case, Detection, Customer).join(Detection, Case.detection_id == Detection.id)
                         .join(Customer, Detection.customer_id == Customer.id).where(Case.id.in_(view.access.case_ids))).all()
        actions = {}
        for a in s.scalars(select(Action).where(Action.case_id.in_([c.id for c, _, _ in rows])).order_by(Action.id)):
            actions.setdefault(a.case_id, []).append(a)
        coming = {c.id: service.next_step(s, c, actions.get(c.id, [])) for c, _, _ in rows}
        names = _names(s, [c.assignee_id for c, _, _ in rows] + [n["user_id"] for n in coming.values() if n])
        out = [dict(next=coming[c.id] and dict(step=coming[c.id]["step"], action=coming[c.id].get("action"),
                                               who=names.get(coming[c.id]["user_id"]), mine=coming[c.id]["user_id"] == view.user_id),
                    contact=service.contact_state(actions.get(c.id, [])), case_id=d.alert_ref, customer_id=cu.customer_ref, company_name=cu.name, concern=c.concern, verdict=c.verdict,
                    status=c.status, assignee=names.get(c.assignee_id), mine=view.user_id in (c.assignee_id, c.rm_user_id),
                    data_month=d.data_month.isoformat()) for c, d, cu in rows if d.alert_ref in engine.cases]
        out.sort(key=lambda r: (r["status"] == "closed", not (r["next"] and r["next"]["mine"]), not r["mine"],
                                r["concern"] != "high_priority", r["case_id"]))
        out = [r for r in out if (statuses is None or r["status"] in statuses) and (concerns is None or r["concern"] in concerns)]
        return page(dict(cases=out), "cases", limit, offset)
    return _wrap(run)(request)


@router.get("/cases/{alert_ref}")
def case_workflow(alert_ref: str, request: Request, view: Viewer = Depends(signed_in)):
    return _wrap(lambda s: _workflow(s, view, _stored_case(s, request, view, alert_ref), alert_ref))(request)


@router.post("/cases/{alert_ref}/actions")
def new_action(alert_ref: str, request: Request, body: dict = Body(...), view: Viewer = Depends(signed_in)):
    def run(s: Session):
        case = _stored_case(s, request, view, alert_ref)
        due = date.fromisoformat(body["due_on"]) if body.get("due_on") else None
        service.add_action(s, view.access, case, str(body.get("type", "")), str(body.get("notes", ""))[:1000], body.get("owner_id"), due,
                           resolution=str(body.get("resolution") or "") or None)
        return _workflow(s, view, case, alert_ref)
    return _wrap(run)(request)


STEPS = {"start_review": lambda s, a, c, note: service.start_review(s, a, c), "escalate": service.escalate,
         "accept": lambda s, a, c, note: service.accept(s, a, c), "resume": lambda s, a, c, note: service.resume(s, a, c),
         "return_from_supervisor": service.return_from_supervisor, "close": service.close,
         "approve": service.approve, "refuse": service.refuse}


@router.post("/cases/{alert_ref}/{step}")
def case_step(alert_ref: str, step: str, request: Request, body: dict = Body(default={}), view: Viewer = Depends(signed_in)):
    if step not in STEPS:
        raise refuse(404, "unknown_step")

    def run(s: Session):
        case = _stored_case(s, request, view, alert_ref)
        note = str(body.get("note", ""))[:1000]
        if step == "close":                              # closing records an outcome from the closed list (slice d)
            service.close(s, view.access, case, note, str(body.get("resolution") or ""))
        else:
            STEPS[step](s, view.access, case, note)
        return _workflow(s, view, case, alert_ref)
    return _wrap(run)(request)


@router.post("/actions/{action_id}")
def change_action(action_id: int, request: Request, body: dict = Body(...), view: Viewer = Depends(signed_in)):
    def run(s: Session):
        action = s.get(Action, action_id)
        if action is None or not view.access.sees_case(action.case_id):
            raise refuse(404, "no_such_action")
        service.update_action(s, view.access, action, str(body.get("status", "")), str(body.get("outcome", ""))[:1000],
                              str(body["notes"])[:1000] if body.get("notes") else None)
        case = s.get(Case, action.case_id)
        return _workflow(s, view, case, s.get(Detection, case.detection_id).alert_ref)
    return _wrap(run)(request)


@router.get("/notifications")
def notifications(request: Request, view: Viewer = Depends(signed_in)):
    def run(s: Session):
        rows = s.execute(select(Notification, Detection.alert_ref, Customer.name).join(Case, Notification.case_id == Case.id)
                         .join(Detection, Case.detection_id == Detection.id).join(Customer, Detection.customer_id == Customer.id)
                         .where(Notification.user_id == view.user_id, Case.id.in_(view.access.case_ids))
                         .order_by(Notification.id.desc()).limit(100)).all()
        return dict(unread=sum(n.read_at is None for n, _, _ in rows),
                    notifications=[dict(id=n.id, kind=n.kind, case_id=ref, company_name=name, read=n.read_at is not None,
                                        at=n.created_at.isoformat()) for n, ref, name in rows])
    return _wrap(run)(request)


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: int, request: Request, view: Viewer = Depends(signed_in)):
    def run(s: Session):
        n = s.get(Notification, notification_id)
        if n is None or n.user_id != view.user_id:
            raise refuse(404, "no_such_notification")
        n.read_at = n.read_at or now()
        return dict(ok=True)
    return _wrap(run)(request)


@router.get("/customers/{ref}/contacts")
def contacts(ref: str, request: Request, view: Viewer = Depends(signed_in)):
    if not view.customer(ref):
        _audit_now(request, view.user_id, "contacts_read", "customer", ref, "denied", "outside scope")
        raise refuse(404, "customer_not_delivered")
    if not view.access.can("contacts_basic"):
        _audit_now(request, view.user_id, "contacts_read", "customer", ref, "denied", f"role {view.access.user.role}")
        raise refuse(403, "contacts_not_allowed")
    full = view.access.can("contacts_full")

    def run(s: Session):
        rows = s.scalars(select(Contact).join(Customer, Contact.customer_id == Customer.id)
                         .where(Customer.customer_ref == ref, Customer.dataset == view.access.dataset).order_by(Contact.id))
        out = [dict(name=c.name, position=c.position, department=c.department, verified=c.verified_at is not None,
                    **(dict(email=c.email, phone=c.phone) if full else {})) for c in rows]
        audit.record(s, view.user_id, "contacts_read", "customer", ref, detail="full" if full else "names and positions")
        return dict(synthetic=True, restricted=not full, contacts=out)
    return _wrap(run)(request)


@router.get("/customers/{ref}/cases")
def customer_cases(ref: str, request: Request, view: Viewer = Depends(signed_in)):
    """This customer's stored cases that the viewer may open, with status and the recorded outcome (slice d), and the stored
    investigation's verdict and scope, the stored recommendation, the RM's decision and the case's actions (slice e). Codes,
    dates and the people's own notes only: no amounts, and nothing re-derived. Closes recorded before migration 0007 have no
    outcome (null); a case without a stored recommendation has no verdict, scope or action (null); none is inferred."""
    if not view.customer(ref):
        raise refuse(404, "customer_not_delivered")

    def run(s: Session):
        rows = s.execute(select(Case, Detection).join(Detection, Case.detection_id == Detection.id)
                         .join(Customer, Detection.customer_id == Customer.id)
                         .where(Customer.customer_ref == ref, Customer.dataset == view.access.dataset,
                                Case.id.in_(view.access.case_ids)).order_by(Detection.data_month, Case.id)).all()
        out = []
        for c, d in rows:
            closing = recommendations.closing_event(list(s.scalars(select(CaseEvent).where(CaseEvent.case_id == c.id)
                                                                     .order_by(CaseEvent.id)))) if c.status == "closed" else None
            rec = recommendations.current(s, c)
            inv = rec and s.get(Investigation, rec.investigation_id)
            dec = recommendations._latest_decision(s, d)
            acts = s.scalars(select(Action).where(Action.case_id == c.id).order_by(Action.id))
            out.append(dict(case_id=d.alert_ref, data_month=d.data_month.isoformat(), concern=c.concern, status=c.status,
                            closed_at=closing and closing.created_at.isoformat(), resolution=closing and closing.resolution,
                            explanation=closing.note if closing else "",
                            verdict=inv.verdict if inv else None, scope=inv.scope if inv else None,
                            action_id=rec.action_id if rec else None, action_title=rec.title if rec else None,
                            rm_decision=dec and dict(decision=dec.decision, final_action_id=dec.final_action_id,
                                                     final_action_title=PLAYBOOK[dec.final_action_id].title if dec.final_action_id in PLAYBOOK else None,
                                                     action_changed=bool(rec) and dec.final_action_id != rec.action_id),
                            actions=[dict(type=a.type, status=a.status, due_on=a.due_on and a.due_on.isoformat(),
                                          completed_at=a.completed_at and a.completed_at.isoformat(), outcome=a.outcome) for a in acts]))
        # Arabic for the playbook titles and codes, as the engine routes give; people's own notes are left out of the map
        codes = [dict(c, explanation="", actions=[dict(a, outcome="") for a in c["actions"]]) for c in out]
        return dict(synthetic=True, cases=out, _i18n={"ar": i18n.collect(dict(cases=codes))})
    return _wrap(run)(request)


@router.get("/team")
def team(request: Request, view: Viewer = Depends(signed_in)):
    """Counts of cases and outcomes within the viewer's scope (a supervisor's teams, an analyst's sectors)."""
    view.require(request, "team_activity")

    def run(s: Session):
        cases = list(s.scalars(select(Case).where(Case.id.in_(view.access.case_ids))))
        actions = list(s.scalars(select(Action).where(Action.case_id.in_(view.access.case_ids))))
        names = _names(s, [c.rm_user_id for c in cases])
        count = lambda items: {k: items.count(k) for k in sorted(set(items))}
        by_manager = {}
        if view.access.user.role == "supervisor":
            for c in cases:
                by_manager.setdefault(names.get(c.rm_user_id) or "unassigned", []).append(c.status)
        closings = s.scalars(select(CaseEvent.resolution).where(CaseEvent.case_id.in_(view.access.case_ids),
                                                                 CaseEvent.resolution.is_not(None)))
        return dict(cases=len(cases), by_status=count([c.status for c in cases]), actions=count([a.status for a in actions]),
                    by_resolution=count(list(closings)),          # recorded outcomes, counted; never amounts
                    action_types=count([a.type for a in actions]), by_manager={k: count(v) for k, v in sorted(by_manager.items())})
    return _wrap(run)(request)


# ------------------------------------------------------------------------------------------------ administration
def admin_only(request: Request, view: Viewer = Depends(signed_in)) -> Viewer:
    view.require(request, "manage_users")
    return view


def _user_out(s: Session, u: User) -> dict:
    grants = s.scalars(select(Grant).where(Grant.user_id == u.id).order_by(Grant.id))
    return dict(id=u.id, email=u.email, name=u.name, role=u.role, active=u.active,
                grants=[dict(id=g.id, kind=g.kind, value=g.value) for g in grants])


@router.get("/admin/users")
def users(request: Request, view: Viewer = Depends(admin_only)):
    return _wrap(lambda s: dict(roles=list(ROLES), grant_kinds=list(GRANT_KINDS),
                                users=[_user_out(s, u) for u in s.scalars(select(User).order_by(User.id))]))(request)


@router.post("/admin/users")
def create_user(request: Request, body: dict = Body(...), view: Viewer = Depends(admin_only)):
    from washeej.api.auth import hash_password
    email, role, password = str(body.get("email", "")).strip().lower(), body.get("role"), str(body.get("password", ""))
    if role not in ROLES or "@" not in email or len(password) < 10:
        raise refuse(400, "account_fields_needed")

    def run(s: Session):
        if s.scalars(select(User).where(User.email == email)).first():
            raise refuse(400, "email_taken")
        u = User(email=email, name=str(body.get("name") or email)[:120], role=role, password_hash=hash_password(password))
        s.add(u)
        s.flush()
        audit.record(s, view.user_id, "user_created", "user", u.id, detail=role)
        return _user_out(s, u)
    return _wrap(run)(request)


@router.post("/admin/users/{user_id}")
def update_user(user_id: int, request: Request, body: dict = Body(...), view: Viewer = Depends(admin_only)):
    if "role" in body and body["role"] not in ROLES:
        raise refuse(400, "unknown_role")
    if user_id == view.user_id:
        raise refuse(400, "admin_own_account")

    def run(s: Session):
        u = s.get(User, user_id)
        if u is None:
            raise refuse(404, "no_such_user")
        changed = {k: body[k] for k in ("role", "active") if k in body}
        for k, v in changed.items():
            setattr(u, k, bool(v) if k == "active" else v)
        audit.record(s, view.user_id, "user_updated", "user", u.id, detail=str(changed))
        s.flush()
        return _user_out(s, u)
    return _wrap(run)(request)


@router.post("/admin/users/{user_id}/grants")
def add_grant(user_id: int, request: Request, body: dict = Body(...), view: Viewer = Depends(admin_only)):
    kind, value = body.get("kind"), str(body.get("value", "")).strip()
    if kind not in GRANT_KINDS or not value:
        raise refuse(400, "grant_fields_needed", f"kind must be one of {GRANT_KINDS} and value is needed")

    def run(s: Session):
        u = s.get(User, user_id)
        if u is None:
            raise refuse(404, "no_such_user")
        if not s.scalars(select(Grant).filter_by(user_id=user_id, kind=kind, value=value)).first():
            s.add(Grant(user_id=user_id, kind=kind, value=value))
            audit.record(s, view.user_id, "grant_added", "user", user_id, detail=f"{kind}:{value}")
        s.flush()
        return _user_out(s, u)
    return _wrap(run)(request)


@router.delete("/admin/grants/{grant_id}")
def remove_grant(grant_id: int, request: Request, view: Viewer = Depends(admin_only)):
    def run(s: Session):
        g = s.get(Grant, grant_id)
        if g is None:
            raise refuse(404, "no_such_grant")
        audit.record(s, view.user_id, "grant_removed", "user", g.user_id, detail=f"{g.kind}:{g.value}")
        s.delete(g)
        return dict(ok=True)
    return _wrap(run)(request)


@router.get("/admin/audit")
def audit_log(request: Request, limit: int = 200, offset: int = Query(0, ge=0), event: str | None = None,
              object_type: str | None = None, view: Viewer = Depends(signed_in)):
    """Newest first. `limit` is clamped to 1..1000 (as before); `offset`, `event` and `object_type` added in slice e."""
    view.require(request, "read_audit")

    def run(s: Session):
        q = select(AuditEntry)
        if event:
            q = q.where(AuditEntry.event == event)
        if object_type:
            q = q.where(AuditEntry.object_type == object_type)
        rows = list(s.scalars(q.order_by(AuditEntry.id.desc()).offset(offset).limit(max(1, min(limit, 1000)))))
        names = _names(s, [a.actor_id for a in rows])
        return dict(entries=[dict(at=a.created_at.isoformat(), by=names.get(a.actor_id), event=a.event, object=a.object_type,
                                  ref=a.object_ref, outcome=a.outcome, detail=a.detail) for a in rows])
    return _wrap(run)(request)


# ------------------------------------------------------------------------------------------------ switching platform mode
def enable(app: FastAPI, sim, url: str) -> Platform:
    """Turn platform mode on: sign-in against the database, no demo session, every data route filtered."""
    if not getattr(app.state, "ops_routes", False):
        app.include_router(router)
        app.state.ops_routes = True
        # routes added after a catch-all page route would never be reached
        app.router.routes.sort(key=lambda r: getattr(r, "path", "") == "/{path:path}")
    plat = Platform(url, sim)
    auth = app.state.auth
    app.state.platform = plat
    app.state.auth_before_platform = (auth.enabled, auth.demo, auth.lookup, auth.on_login, auth.perspective)
    # RM decisions go to the database, so they survive a restart (Stage 3); off again, the file log comes back
    app.state.decisions_before_platform = sim.decisions
    sim.decision_log = lambda dataset: DbDecisionLog(plat.Session, dataset)
    sim.decisions = sim.decision_log(sim.engine.dataset)

    def lookup(email: str) -> dict | None:
        with plat.Session() as s:
            u = s.scalars(select(User).where(User.email == email, User.active.is_(True))).first()
            return None if u is None else dict(name=u.name, role=u.role, pw=u.password_hash)

    def on_login(email: str, ok: bool) -> None:
        with plat.Session.begin() as s:
            u = s.scalars(select(User).where(User.email == email)).first()
            audit.record(s, u.id if u else None, "login" if ok else "login_failed", "user", u.id if u else "",
                         outcome="ok" if ok else "denied")

    def perspective(key: str) -> dict | None:
        """The fixed demonstration account behind a perspective, if it is still active and still has that role."""
        email = f"{DEMO_ACCOUNTS[key]}@{DOMAIN}"
        with plat.Session.begin() as s:
            u = s.scalars(select(User).where(User.email == email, User.role == key, User.active.is_(True))).first()
            if u is None:
                return None
            audit.record(s, u.id, "login", "user", u.id, detail="demo perspective")
            return dict(email=u.email, name=u.name, role=u.role)

    on = os.environ.get("WASHEEJ_DEMO_PERSPECTIVES", "").lower() in ("1", "on", "true", "yes")
    auth.enabled, auth.demo, auth.lookup, auth.on_login = True, False, lookup, on_login
    auth.perspective = perspective if on else None
    return plat


def disable(app: FastAPI) -> None:
    auth = app.state.auth
    auth.enabled, auth.demo, auth.lookup, auth.on_login, auth.perspective = app.state.auth_before_platform
    sim = app.state.platform.sim
    sim.__dict__.pop("decision_log", None)               # back to the class's file log
    sim.decisions = app.state.decisions_before_platform
    app.state.platform.engine.dispose()
    app.state.platform = None

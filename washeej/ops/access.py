"""Who the request is and what it may see. Imported by the API even when platform mode is off, so it needs no database
library until platform mode is on.

`viewer` is a dependency of every route that returns customer data. With platform mode off it allows everything, so the
application behaves exactly as before. With it on, each request is tied to a database user, re-read every time, and
records outside the user's scope answer 404."""
from __future__ import annotations

from fastapi import HTTPException, Request


class Viewer:
    """What this request may see. `access` (washeej.ops.policy.Access) is None when platform mode is off."""

    def __init__(self, access=None):
        self.access = access

    @property
    def on(self) -> bool:
        return self.access is not None

    @property
    def user_id(self) -> int | None:
        return self.access.user.id if self.access else None

    def customer(self, ref: str) -> bool:
        return not self.access or self.access.sees_customer(ref)

    def alert(self, alert_ref: str, customer_ref: str) -> bool:
        return not self.access or self.access.sees_alert(alert_ref, customer_ref)

    def event(self, ev) -> bool:
        """Engine events about nobody in particular are shown; the rest follow the customer."""
        return not self.access or ev.customer_id is None or (
            self.alert(ev.case_id, ev.customer_id) if ev.case_id else self.customer(ev.customer_id))

    def require(self, request: Request, capability: str) -> None:
        if self.access and not self.access.can(capability):
            audit_now(request, self.user_id, "refused", "route", request.url.path, "denied", capability)
            raise HTTPException(403, "your role may not do this")


def audit_now(request: Request, actor: int | None, event: str, object_type: str = "", object_ref: str = "", outcome: str = "ok",
              detail: str = "") -> None:
    """Its own transaction: a refusal is recorded even though the request then fails."""
    from washeej.ops import audit
    with request.app.state.platform.Session.begin() as s:
        audit.record(s, actor, event, object_type, object_ref, outcome, detail)


def viewer(request: Request) -> Viewer:
    plat = getattr(request.app.state, "platform", None)
    if plat is None:
        return Viewer()
    auth = request.app.state.auth
    cookie = auth.session(request) or auth.print_link(request)
    if not cookie or cookie.get("d") or not cookie.get("u"):
        raise HTTPException(401, "sign in")
    from sqlalchemy import select

    from washeej.ops import policy
    from washeej.ops.models import User
    plat.sync()
    with plat.Session() as s:
        user = s.scalars(select(User).where(User.email == cookie["u"], User.active.is_(True))).first()
        if user is None:
            raise HTTPException(401, "sign in")
        return Viewer(policy.access_for(s, user, plat.sim.engine.dataset))


def customer_or_404(request: Request, view: Viewer, ref: str) -> None:
    if not view.customer(ref):
        audit_now(request, view.user_id, "refused", "customer", ref, "denied", "outside scope")
        raise HTTPException(404, "customer not delivered yet")


def case_or_404(request: Request, view: Viewer, engine, alert_ref: str) -> None:
    """Unknown, not yet processed and out of scope all give the same answer."""
    case = engine.cases.get(alert_ref)
    if case is None or not view.alert(alert_ref, case.customer_id):
        if case is not None:
            audit_now(request, view.user_id, "refused", "alert", alert_ref, "denied", "outside scope")
        raise HTTPException(404, "case not processed yet")

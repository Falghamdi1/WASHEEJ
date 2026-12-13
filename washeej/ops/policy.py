"""The one place that decides who may see and do what (docs/platform/02_Design.md section 3).

A user sees the customers covered by their grants (a portfolio, a sector, named customers). A supervisor also sees what
their team members see. A junior sees only cases assigned to them, within their grants. The administrator manages
users and sees no customer data. A reviewer (Stage 3) sees what its grants cover and changes nothing. No grant, no customers.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from washeej.ops.models import Case, Customer, Detection, Grant, Sector, Team, TeamMember, User

CAPABILITIES: dict[str, frozenset[str]] = {k: frozenset(v) for k, v in {
    "view_customers": {"rm", "supervisor", "analyst", "junior", "reviewer"},   # reviewer: this and nothing else (read-only)
    "contacts_basic": {"rm", "supervisor", "junior"},          # name, position, department
    "contacts_full": {"rm", "supervisor"},                     # adds email and phone
    "escalate": {"rm", "supervisor", "junior"},
    "act": {"rm", "supervisor"},                               # actions, closing, approve / edit / dismiss
    "local_report": {"rm", "supervisor"},
    "team_activity": {"supervisor", "analyst"},
    "evaluation": {"admin", "analyst"},                        # aggregate results measured against ground truth
    "scenario_lab": set(),                                     # nobody: it lists every customer, ignoring grants
    "run_replay": {"admin"},
    "live_lab": {"analyst", "supervisor"},                   # own replay of any synthetic dataset; sees all its customers
    "manage_users": {"admin"},
    "read_audit": {"admin"},
}.items()}


@dataclass(frozen=True)
class Access:
    user: User
    dataset: str
    customer_ids: frozenset[int] = field(default_factory=frozenset)
    customer_refs: frozenset[str] = field(default_factory=frozenset)
    case_ids: frozenset[int] = field(default_factory=frozenset)          # stored cases the user may open
    alert_refs: frozenset[str] = field(default_factory=frozenset)        # the same, as the engine names them
    assigned_only: bool = False

    def can(self, capability: str) -> bool:
        return self.user.active and self.user.role in CAPABILITIES[capability]

    def sees_customer(self, ref: str) -> bool:
        return ref in self.customer_refs

    def sees_case(self, case_id: int) -> bool:
        return case_id in self.case_ids

    def sees_alert(self, alert_ref: str, customer_ref: str) -> bool:
        """An engine case: within the customers, and for a junior also assigned to them."""
        return self.sees_customer(customer_ref) and (not self.assigned_only or alert_ref in self.alert_refs)


def _granting_users(s: Session, user: User) -> list[int]:
    ids = [user.id]
    if user.role == "supervisor":
        ids += list(s.scalars(select(TeamMember.user_id).join(Team, TeamMember.team_id == Team.id).where(Team.supervisor_id == user.id)))
    return ids


def customers_granted(s: Session, user: User, dataset: str) -> list[Customer]:
    if not user.active or user.role not in CAPABILITIES["view_customers"]:
        return []
    grants = list(s.scalars(select(Grant).where(Grant.user_id.in_(_granting_users(s, user)))))
    if not grants:
        return []
    by_kind = {k: {g.value for g in grants if g.kind == k} for k in ("portfolio", "sector", "customer")}
    q = (select(Customer).join(Sector, Customer.sector_id == Sector.id).where(Customer.dataset == dataset)
         .where(Customer.rm_code.in_(by_kind["portfolio"]) | Sector.code.in_(by_kind["sector"])
                | Customer.customer_ref.in_(by_kind["customer"])))
    return list(s.scalars(q))


def access_for(s: Session, user: User, dataset: str) -> Access:
    customers = customers_granted(s, user, dataset)
    ids = frozenset(c.id for c in customers)
    junior = user.role == "junior"
    refs = frozenset(c.customer_ref for c in customers)
    if not ids:
        return Access(user, dataset, assigned_only=junior)
    q = select(Case.id, Detection.alert_ref, Detection.customer_id).join(Detection, Case.detection_id == Detection.id)
    q = q.where(Detection.customer_id.in_(ids))
    if junior:
        q = q.where(Case.assignee_id == user.id)
    rows = s.execute(q).all()
    if junior:                                             # a junior's customers are those of their own cases
        own = {r.customer_id for r in rows}
        ids = frozenset(own)
        refs = frozenset(c.customer_ref for c in customers if c.id in own)
    return Access(user, dataset, customer_ids=ids, customer_refs=refs, case_ids=frozenset(r.id for r in rows),
                  alert_refs=frozenset(r.alert_ref for r in rows), assigned_only=junior)

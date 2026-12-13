"""Database tables (PostgreSQL; SQLite for local development). Schema changes go through washeej/ops/migrations."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, MetaData, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLES = ("admin", "rm", "supervisor", "analyst", "junior", "reviewer")      # reviewer: read-only (Stage 3, P8; migration 0002)
GRANT_KINDS = ("portfolio", "sector", "customer")
CASE_STATUSES = ("new", "in_review", "escalated", "rm_review", "action_open", "monitoring", "with_supervisor", "closed")
ACTION_TYPES = ("contact_customer", "relationship_review", "request_information", "refer_department", "escalate_supervisor",
                "continue_monitoring", "close_with_explanation")
ACTION_STATUSES = ("planned", "in_progress", "done", "cancelled")


def now() -> datetime:
    return datetime.now(timezone.utc)


def _one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=column)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={"pk": "pk_%(table_name)s", "uq": "uq_%(table_name)s_%(column_0_name)s",
                                           "fk": "fk_%(table_name)s_%(column_0_name)s", "ix": "ix_%(table_name)s_%(column_0_name)s",
                                           "ck": "ck_%(table_name)s_%(constraint_name)s"})


class Row:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Row, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (_one_of("role", ROLES),)


class Team(Row, Base):
    __tablename__ = "teams"
    name: Mapped[str] = mapped_column(String(80), unique=True)
    supervisor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class TeamMember(Row, Base):
    __tablename__ = "team_members"
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)


class Sector(Row, Base):
    __tablename__ = "sectors"
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_ar: Mapped[str] = mapped_column(String(80))
    group_name: Mapped[str] = mapped_column(String(60))


class Customer(Row, Base):
    __tablename__ = "customers"
    dataset: Mapped[str] = mapped_column(String(60))
    customer_ref: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    sector_id: Mapped[int] = mapped_column(ForeignKey("sectors.id"))
    size_band: Mapped[str] = mapped_column(String(20))
    rm_code: Mapped[str] = mapped_column(String(20), index=True)
    __table_args__ = (UniqueConstraint("dataset", "customer_ref"),)


class Contact(Row, Base):
    __tablename__ = "contacts"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[str] = mapped_column(String(120))
    department: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str] = mapped_column(String(40))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class Grant(Row, Base):
    __tablename__ = "grants"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    value: Mapped[str] = mapped_column(String(60))
    __table_args__ = (UniqueConstraint("user_id", "kind", "value"), _one_of("kind", GRANT_KINDS))


class MonthlyRecord(Row, Base):
    """The monthly banking figures. The team data holds monthly totals, not a transaction ledger."""
    __tablename__ = "monthly_records"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    month: Mapped[date] = mapped_column(Date)
    inflow_amount: Mapped[float | None] = mapped_column(Float)
    outflow_amount: Mapped[float | None] = mapped_column(Float)
    payroll_amount: Mapped[float | None] = mapped_column(Float)
    avg_balance: Mapped[float | None] = mapped_column(Float)
    digital_logins: Mapped[float | None] = mapped_column(Float)
    active_users: Mapped[float | None] = mapped_column(Float)
    __table_args__ = (UniqueConstraint("customer_id", "month"),)


class LoginSession(Row, Base):
    """Synthetic digital banking sessions (workstream A). Empty until that dataset is loaded."""
    __tablename__ = "login_sessions"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    user_ref: Mapped[str] = mapped_column(String(60))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minutes: Mapped[float | None] = mapped_column(Float)
    channel: Mapped[str] = mapped_column(String(20))
    features: Mapped[str] = mapped_column(Text, default="")
    __table_args__ = (Index("ix_login_sessions_customer_started", "customer_id", "started_at"),)


class Detection(Row, Base):
    __tablename__ = "detections"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    dataset: Mapped[str] = mapped_column(String(60))
    alert_ref: Mapped[str] = mapped_column(String(40))
    data_month: Mapped[date] = mapped_column(Date)
    tier: Mapped[str] = mapped_column(String(10))
    trigger: Mapped[str] = mapped_column(String(80))
    __table_args__ = (UniqueConstraint("dataset", "alert_ref"),)


class EvidenceRow(Row, Base):
    __tablename__ = "evidence_items"
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id"), index=True)
    evidence_ref: Mapped[str] = mapped_column(String(20))
    tool: Mapped[str] = mapped_column(String(60))
    hypothesis: Mapped[str] = mapped_column(String(20))
    direction: Mapped[str] = mapped_column(String(10))
    strength: Mapped[float] = mapped_column(Float)
    values: Mapped[dict] = mapped_column(JSON)
    text: Mapped[str] = mapped_column(Text)
    available: Mapped[bool] = mapped_column(Boolean)


class Case(Row, Base):
    __tablename__ = "cases"
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id"), unique=True)
    verdict: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(10))
    concern: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="new")
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    rm_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    report_sha256: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (_one_of("status", CASE_STATUSES), Index("ix_cases_status_rm", "status", "rm_user_id"),
                      Index("ix_cases_assignee_status", "assignee_id", "status"))


class CaseEvent(Row, Base):
    __tablename__ = "case_events"
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    event: Mapped[str] = mapped_column(String(40))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(Text, default="")


class Escalation(Row, Base):
    __tablename__ = "escalations"
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    from_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Action(Row, Base):
    __tablename__ = "actions"
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    type: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(15), default="planned")
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    due_on: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="")
    outcome: Mapped[str] = mapped_column(Text, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (_one_of("type", ACTION_TYPES), _one_of("status", ACTION_STATUSES))


class Notification(Row, Base):
    __tablename__ = "notifications"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    kind: Mapped[str] = mapped_column(String(30))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "read_at"),)


class AuditEntry(Row, Base):
    """Append only. In PostgreSQL the application role has no UPDATE or DELETE on it (washeej/ops/roles.sql)."""
    __tablename__ = "audit_log"
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    event: Mapped[str] = mapped_column(String(40))
    object_type: Mapped[str] = mapped_column(String(30), default="")
    object_ref: Mapped[str] = mapped_column(String(80), default="")
    outcome: Mapped[str] = mapped_column(String(10), default="ok")
    detail: Mapped[str] = mapped_column(Text, default="")
    __table_args__ = (Index("ix_audit_log_object", "object_type", "object_ref", "created_at"),)

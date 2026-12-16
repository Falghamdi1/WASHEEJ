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
# Stage 3 slice c (migration 0003); the closed lists copy washeej/schemas.py
VERDICTS = ("seasonal", "contraction", "deterioration", "inconclusive")
HYPOTHESES = ("seasonal", "contraction", "deterioration")
CONFIDENCES = ("high", "medium", "low", "n/a")
SCOPES = ("single_product", "multi_product", "relationship_wide", "n/a")
PERSISTENCES = ("one_off", "temporary", "persistent", "unknown")
EVIDENCE_LABELS = ("Strong evidence", "Moderate evidence", "Weak evidence", "Ruled out")
GENERATORS = ("template", "llm")
SCORE_KINDS = ("anomaly_score", "rank", "evidence_balance")        # none of them is a probability (no probability on screen)
# History: the application role may add rows but never change or delete them (roles.sql; migration 0003 for upgrades)
HISTORY_TABLES = ("audit_log", "case_events", "evidence_items", "investigations", "alternative_explanations", "recommendations",
                  "risk_assessments", "model_versions", "prediction_logs", "decisions", "approval_requests", "approval_decisions")
# RM decisions (washeej/workflow.py REASONS, Decision); slice d, migration 0004
DECISIONS = ("approve", "edit", "dismiss")
DECISION_REASONS = ("evidence_convincing", "matches_rm_knowledge", "action_adjusted", "wording_adjusted",
                    "known_seasonal_or_one_off", "customer_already_contacted", "evidence_wrong_or_stale",
                    "business_reason_known", "not_material", "other")
# Stage 5 slice b (migration 0005): priority of a recommendation, taken only from the case's concern level
PRIORITIES = ("high", "medium", "low")
# Stage 5 slice c (migration 0006): steps that wait for a supervisor (S5-4). The kind is the step as it was asked for.
APPROVAL_KINDS = ("close", "close_with_explanation", "refer_department")
APPROVAL_DECISIONS = ("approved", "refused")
# Stage 5 slice d (migration 0007): what closing a case recorded (S5-5). Recorded events, never amounts or retention claims.
RESOLUTIONS = ("seasonal_or_one_off", "customer_explained", "business_contraction_confirmed", "relationship_kept",
               "relationship_reduced", "no_action_needed", "other")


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
    resolution: Mapped[str | None] = mapped_column(String(40))      # 0007: the outcome, on a closing event only
    __table_args__ = (_one_of("resolution", RESOLUTIONS),)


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
    recommendation_id: Mapped[int | None] = mapped_column(ForeignKey("recommendations.id"))      # 0005: what the action carries out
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


# ------------------------------------------------------------------------------------------------ Stage 3 slice c (0003)
# History tables (HISTORY_TABLES): rows are added, never changed. Since Stage 5 slice b, sync_cases writes one investigation,
# its alternative explanations and one recommendation per stored case. Evidence stays in evidence_items.
class ModelVersion(Row, Base):
    """A frozen model's identity, the same fields as a Stage 2 freeze spec. No simulator parameters."""
    __tablename__ = "model_versions"
    name: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(40))
    engine_code_hash: Mapped[str] = mapped_column(String(16))
    spec_sha256: Mapped[str] = mapped_column(String(64))
    file_sha256: Mapped[dict] = mapped_column(JSON)                  # file name -> sha256
    git_ref: Mapped[str] = mapped_column(String(60))
    training_cutoff: Mapped[date | None] = mapped_column(Date)
    synthetic_only: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(Text, default="")
    __table_args__ = (UniqueConstraint("name", "version"),)


class Investigation(Row, Base):
    """One run of the investigation on a detection; a rerun is a new row (run_no)."""
    __tablename__ = "investigations"
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id"), index=True)
    run_no: Mapped[int] = mapped_column(Integer)
    verdict: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(10))
    scope: Mapped[str] = mapped_column(String(20))
    persistence: Mapped[str] = mapped_column(String(20))
    margin: Mapped[float] = mapped_column(Float)
    rule: Mapped[str] = mapped_column(Text)
    generated_by: Mapped[str] = mapped_column(String(10))
    gate_passed: Mapped[bool] = mapped_column(Boolean)
    downgraded: Mapped[bool] = mapped_column(Boolean)
    report_sha256: Mapped[str] = mapped_column(String(64))
    report: Mapped[dict] = mapped_column(JSON)
    engine_code_hash: Mapped[str] = mapped_column(String(16))
    synthetic_data: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("detection_id", "run_no"), _one_of("verdict", VERDICTS), _one_of("confidence", CONFIDENCES),
                      _one_of("scope", SCOPES), _one_of("persistence", PERSISTENCES), _one_of("generated_by", GENERATORS))


class AlternativeExplanation(Row, Base):
    """The score of each hypothesis: an evidence balance from 0 to 1, NOT a calibrated probability."""
    __tablename__ = "alternative_explanations"
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), index=True)
    hypothesis: Mapped[str] = mapped_column(String(20))
    support: Mapped[float] = mapped_column(Float)
    against: Mapped[float] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)
    label: Mapped[str] = mapped_column(String(20))
    __table_args__ = (UniqueConstraint("investigation_id", "hypothesis"), _one_of("hypothesis", HYPOTHESES),
                      _one_of("label", EVIDENCE_LABELS), CheckConstraint("score >= 0 AND score <= 1", name="score"))


class Recommendation(Row, Base):
    """The playbook action proposed by an investigation. A person always decides (human_review_required)."""
    __tablename__ = "recommendations"
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), unique=True)
    action_id: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(200))
    next_investigation: Mapped[str] = mapped_column(Text, default="")
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=True)
    # Stage 5 slice b (0005). Fixed facts only; owner, status and outcome come from the rows that link here
    # (washeej/ops/recommendations.py). reason: verdict, scope, confidence, concern, the playbook rule that chose the action
    # and the rule that set the verdict. evidence: ids for / against, and the items that may not support a claim.
    reason: Mapped[dict] = mapped_column(JSON)
    evidence: Mapped[dict] = mapped_column(JSON)
    priority: Mapped[str] = mapped_column(String(10))
    recommended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # when the case was opened, also when backfilled
    backfilled: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (CheckConstraint("human_review_required", name="human_review"), _one_of("priority", PRIORITIES))


class RiskAssessment(Row, Base):
    """A score for a customer at a date. Never a probability (SCORE_KINDS)."""
    __tablename__ = "risk_assessments"
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    as_of: Mapped[date] = mapped_column(Date)
    model_version_id: Mapped[int | None] = mapped_column(ForeignKey("model_versions.id"))
    score_kind: Mapped[str] = mapped_column(String(20))
    score: Mapped[float] = mapped_column(Float)
    tier: Mapped[str | None] = mapped_column(String(10))
    label: Mapped[str] = mapped_column(String(40), default="")
    __table_args__ = (_one_of("score_kind", SCORE_KINDS), Index("ix_risk_assessments_customer_as_of", "customer_id", "as_of"))


class PredictionLog(Row, Base):
    """What a model output for a customer at a date. No outcome here: outcomes stay in eval/ and are joined after."""
    __tablename__ = "prediction_logs"
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    as_of: Mapped[date] = mapped_column(Date)
    output: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    flagged: Mapped[bool] = mapped_column(Boolean)
    input_sha256: Mapped[str] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("model_version_id", "customer_id", "as_of"),)


# ------------------------------------------------------------------------------------------------ Stage 3 slice d (0004)
class DecisionRecord(Row, Base):
    """An RM decision imported from the JSONL decision log, one row per line (washeej/ops/decisions_import.py).
    History: rows are added, never changed. No foreign key: a logged alert need not be a stored case."""
    __tablename__ = "decisions"
    dataset: Mapped[str] = mapped_column(String(60))
    line_no: Mapped[int] = mapped_column(Integer)                   # physical line in the source file, from 1
    line_sha256: Mapped[str] = mapped_column(String(64))            # of the line without its line ending
    raw: Mapped[str] = mapped_column(Text)                          # the line exactly as written
    alert_ref: Mapped[str] = mapped_column(String(40))
    customer_ref: Mapped[str] = mapped_column(String(40))
    rm_ref: Mapped[str] = mapped_column(String(254))
    decision: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(Text, default="")
    final_action_id: Mapped[str] = mapped_column(String(60))
    report_verdict: Mapped[str] = mapped_column(String(20))
    report_sha256: Mapped[str] = mapped_column(String(64))
    generated_by: Mapped[str] = mapped_column(String(10))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    synthetic_data: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("dataset", "line_no"), Index("ix_decisions_dataset_alert", "dataset", "alert_ref"),
                      _one_of("decision", DECISIONS), _one_of("reason", DECISION_REASONS),
                      _one_of("report_verdict", VERDICTS), _one_of("generated_by", GENERATORS))


# ------------------------------------------------------------------------------------------------ Stage 5 slice c (0006)
class ApprovalRequest(Row, Base):
    """A step that waits for a supervisor of the RM's team (washeej/ops/service.py needs_approval). History: rows are added,
    never changed. The case keeps its status while the request waits; nothing else may move it."""
    __tablename__ = "approval_requests"
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    concern: Mapped[str] = mapped_column(String(30))               # the case's concern level when it was asked
    from_status: Mapped[str] = mapped_column(String(20))           # the case status when it was asked
    note: Mapped[str] = mapped_column(Text)                        # the explanation (closing) or the action notes
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))     # an action: who would carry it out
    due_on: Mapped[date | None] = mapped_column(Date)
    resolution: Mapped[str | None] = mapped_column(String(40))      # 0007: a closing request's outcome, applied on approval
    __table_args__ = (_one_of("kind", APPROVAL_KINDS), _one_of("resolution", RESOLUTIONS))


class ApprovalDecision(Row, Base):
    """The supervisor's answer to one request. History: rows are added, never changed; one answer per request."""
    __tablename__ = "approval_decisions"
    request_id: Mapped[int] = mapped_column(ForeignKey("approval_requests.id"), unique=True)
    decided_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(10))
    note: Mapped[str] = mapped_column(Text, default="")
    action_id: Mapped[int | None] = mapped_column(ForeignKey("actions.id"))   # the action the approval created, if any
    __table_args__ = (_one_of("decision", APPROVAL_DECISIONS),)

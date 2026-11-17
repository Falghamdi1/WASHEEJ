"""Canonical data model (table column contracts) and the structured contracts passed between
detection, diagnosis, the investigation agent, the evidence gate and the UI."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------------------------
# Table contracts. Column -> pandas/arrow dtype. `None` in a nullable column means "not known",
# never a manufactured value. Source adapters must produce exactly these columns.
# ---------------------------------------------------------------------------------------------
TABLES: dict[str, dict[str, str]] = {
    "customers": {
        "customer_id": "string", "sector": "string", "size_band": "string", "rm_id": "string",
        "onboard_date": "date32", "region": "string",
    },
    "accounts": {
        "account_id": "string", "customer_id": "string", "account_type": "string",
        "open_date": "date32", "close_date": "date32",
    },
    "product_holdings": {
        "customer_id": "string", "product_code": "string", "account_id": "string",
        "eligible_date": "date32", "offered_date": "date32", "adopted_date": "date32",
        "closed_date": "date32",
    },
    "transactions": {
        "txn_id": "string", "account_id": "string", "customer_id": "string", "value_date": "date32",
        "flow_type": "string", "product_code": "string", "direction": "string",
        "amount_sar": "float64", "currency": "string", "n_items": "int32", "status": "string", "reversal_of": "string",
        "counterparty_id": "string", "counterparty_bank": "string", "is_own_account": "bool",
        "source_system": "string",
    },
    "balances": {"account_id": "string", "customer_id": "string", "date": "date32", "eod_balance_sar": "float64"},
    "facilities": {
        "facility_id": "string", "customer_id": "string", "product_code": "string",
        "limit_sar": "float64", "start_date": "date32", "end_date": "date32",
    },
}
REQUIRED_NOT_NULL = {
    "transactions": ("txn_id", "account_id", "customer_id", "value_date", "flow_type", "amount_sar", "status"),
    "accounts": ("account_id", "customer_id", "open_date"),
    "customers": ("customer_id", "sector"),
}
TXN_STATUSES = ("posted", "reversal")


# ---------------------------------------------------------------------------------------------
# Investigation contracts
# ---------------------------------------------------------------------------------------------
class Verdict(str, Enum):
    SEASONAL = "seasonal"
    CONTRACTION = "contraction"
    DETERIORATION = "deterioration"
    INCONCLUSIVE = "inconclusive"


HYPOTHESES = ("seasonal", "contraction", "deterioration")


class Window(BaseModel):
    start: date
    end: date


class MeasureChange(BaseModel):
    measure: str
    actual_sar: float
    expected_sar: float
    lower_band_sar: float
    change_pct: float              # actual vs expected over the alert window
    weeks_below_band: int
    weeks_in_window: int


class Alert(BaseModel):
    alert_id: str
    customer_id: str
    as_of: date
    window: Window
    detector: str
    measures: list[MeasureChange]
    trigger_measure: str
    anomaly_score: float           # z-like magnitude of the shortfall; NOT a probability
    history_weeks: int
    calendar_overlap: list[str] = Field(default_factory=list)  # e.g. ["ramadan", "eid_fitr"]
    revenue_at_risk_sar: float | None = None  # shortfall in collections over the window (synthetic)
    tier: Literal["alert", "watch"] = "alert"   # alert = corroborated by two baselines (or product dormancy)
    corroborated_by: list[str] = Field(default_factory=list)  # detectors that fired in the same week


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str
    tool: str
    hypothesis: Literal["seasonal", "contraction", "deterioration", "none"]
    direction: Literal["for", "against", "neutral"]
    strength: float = Field(ge=0.0, le=1.0)
    values: dict[str, float | int | str | None]
    text: str                      # deterministic sentence built from `values`
    available: bool = True         # False -> the data needed was missing; listed as missing evidence


class HypothesisScore(BaseModel):
    name: Literal["seasonal", "contraction", "deterioration"]
    support: float                 # sum of `for` strengths
    against: float                 # sum of `against` strengths
    score: float                   # normalised 0-1 evidence balance; NOT a calibrated probability
    label: Literal["Strong evidence", "Moderate evidence", "Weak evidence", "Ruled out"]


class Statement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    kind: Literal["fact", "assumption", "unknown"]
    evidence_ids: list[str] = Field(default_factory=list)


class Diagnosis(BaseModel):
    """Deterministic output of the diagnosis layer (no LLM)."""
    alert_id: str
    verdict: Verdict
    confidence: Literal["high", "medium", "low", "n/a"]
    scope: Literal["single_product", "multi_product", "relationship_wide", "n/a"]
    persistence: Literal["one_off", "temporary", "persistent", "unknown"]
    hypotheses: list[HypothesisScore]
    evidence: list[EvidenceItem]
    missing_evidence: list[str]
    margin: float
    rule: str                      # human-readable statement of the decision rule applied


class Report(BaseModel):
    """Investigation report: written by the agent (or template), validated by the gate."""
    model_config = ConfigDict(extra="forbid")
    alert_id: str
    customer_id: str
    verdict: Verdict
    confidence: Literal["high", "medium", "low", "n/a"]
    headline: str
    statements: list[Statement]
    missing_evidence: list[str]
    recommended_action_id: str
    next_investigation: str
    human_review_required: bool = True
    generated_by: Literal["template", "llm"]
    synthetic_data: bool = True


class PlaybookAction(BaseModel):
    action_id: str
    verdict: Verdict
    title: str
    steps: list[str]
    never: list[str] = Field(default_factory=list)  # explicitly forbidden actions for this case


class GateResult(BaseModel):
    passed: bool
    failures: list[str]
    final_report: Report
    downgraded: bool = False


def to_jsonable(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")

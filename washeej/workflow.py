"""Phase 5: from diagnosis to action and measurement (RECOMMEND -> MEASURE). Deterministic, no LLM.

1. Business priority and a weekly alert budget per RM (F12). Priority is kept separate from the
   anomaly score and from evidence strength: it answers "what should this RM look at first?".
2. Recommendation context: affected products, products the customer is eligible for but has not
   adopted, financing status. Eligibility shown here is the bank's recorded eligibility; any offer
   still needs the bank's own suitability and credit process (never automatic).
3. RM decision log (F13): approve / edit / dismiss with a reason; append-only JSONL with a hash of the
   report the RM saw, for audit.
4. Intervention and outcome tracking: after an approved action, compare the following weeks with the
   calendar-aware expected range. This MEASURES what happened after the action; it does not show the
   action caused it (no control group in a single customer's history).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from washeej.context import PRIMARY, DataContext
from washeej.playbook import PLAYBOOK
from washeej.schemas import Alert, Diagnosis, Report, Verdict
from washeej.taxonomy import PRODUCTS

# ---------------------------------------------------------------------------------------------
# 1. Priority and weekly budget
# ---------------------------------------------------------------------------------------------
VERDICT_WEIGHT = {Verdict.DETERIORATION: 1.0, Verdict.CONTRACTION: 0.7, Verdict.INCONCLUSIVE: 0.4, Verdict.SEASONAL: 0.0}
CONFIDENCE_WEIGHT = {"high": 1.0, "medium": 0.8, "low": 0.6, "n/a": 0.6}
TIER_WEIGHT = {"alert": 1.0, "watch": 0.5}
DEFAULT_WEEKLY_BUDGET = 5     # alerts per RM per week; ASSUMPTION, to agree with the bank


class QueueItem(BaseModel):
    alert_id: str
    customer_id: str
    rm_id: str
    verdict: Verdict
    confidence: str
    tier: str
    revenue_at_risk_sar: float
    priority: float                 # business priority for ordering; not a probability
    in_budget: bool
    rank_for_rm: int


def priority(alert: Alert, dx: Diagnosis) -> float:
    """Weighted revenue at risk in SAR = collections shortfall over the alert window x verdict weight x
    confidence weight x tier weight. Seasonal -> 0 (no alert). Weights are ASSUMPTIONS to agree with the bank."""
    rar = max(alert.revenue_at_risk_sar or 0.0, 0.0)
    return round(float(rar * VERDICT_WEIGHT[dx.verdict] * CONFIDENCE_WEIGHT.get(dx.confidence, 0.6)
                       * TIER_WEIGHT.get(alert.tier, 0.5)), 2)


def build_queue(items: list[tuple[Alert, Diagnosis]], rm_of: dict[str, str], budget: int = DEFAULT_WEEKLY_BUDGET) -> list[QueueItem]:
    rows = []
    for a, dx in items:
        if dx.verdict == Verdict.SEASONAL:
            continue                                       # seasonal closes with no alert
        rows.append(dict(alert=a, dx=dx, rm=rm_of[a.customer_id], p=priority(a, dx)))
    out = []
    for rm, grp in pd.DataFrame(rows).groupby("rm", sort=True) if rows else []:
        for k, r in enumerate(sorted(grp.to_dict("records"), key=lambda r: (-r["p"], r["alert"].alert_id)), start=1):
            a, dx = r["alert"], r["dx"]
            out.append(QueueItem(alert_id=a.alert_id, customer_id=a.customer_id, rm_id=rm, verdict=dx.verdict,
                                 confidence=dx.confidence, tier=a.tier, revenue_at_risk_sar=round(a.revenue_at_risk_sar or 0.0, 2),
                                 priority=r["p"], in_budget=k <= budget, rank_for_rm=k))
    return out


# ---------------------------------------------------------------------------------------------
# 2. Recommendation context
# ---------------------------------------------------------------------------------------------
class RecommendationContext(BaseModel):
    action_id: str
    action_title: str
    steps: list[str]
    never: list[str]
    affected_products: list[str]
    adopted_products: list[str]
    eligible_not_adopted: list[str]
    facilities: list[dict]
    eligibility_note: str = ("Eligibility is the bank's recorded eligibility only. Any product, pricing or financing "
                             "discussion needs the bank's suitability and credit checks; nothing is offered automatically.")


def recommendation_context(ctx: DataContext, alert: Alert, dx: Diagnosis, report: Report) -> RecommendationContext:
    cid = alert.customer_id
    h = ctx.holdings[ctx.holdings.customer_id == cid]
    adopted = sorted(h[h.adopted_date.notna() & h.closed_date.isna()].product_code)
    eligible = sorted(set(h[h.eligible_date.notna() & h.adopted_date.isna()].product_code) - set(adopted))
    affected = set()
    for e in dx.evidence:
        if e.direction == "for" and e.hypothesis in ("deterioration", "contraction"):
            if "payroll" in json.dumps(e.values).lower() or "payroll" in e.text.lower():
                affected.add("PAYROLL")
            if "pos_change_pct" in e.values:
                affected.add("POS")
            if "facility_closed_date" in e.values or "recent_drawdown_sar" in e.values:
                affected.add("WCF")
            if e.tool == "transfer_destination_check":
                affected.add("XFER")
    if alert.trigger_measure == "pos_collections":
        affected.add("POS")
    if alert.trigger_measure.startswith("product_dormancy:"):
        affected.add(alert.trigger_measure.split(":", 1)[1])
    fac = ctx.facilities[ctx.facilities.customer_id == cid]
    facilities = [dict(product=r.product_code, limit_sar=round(float(r.limit_sar), 0),
                       status="closed" if pd.notna(r.end_date) and pd.Timestamp(r.end_date) <= pd.Timestamp(alert.as_of) else "open")
                  for r in fac.itertuples()]
    act = PLAYBOOK[report.recommended_action_id]
    return RecommendationContext(action_id=act.action_id, action_title=act.title, steps=act.steps, never=act.never,
                                 affected_products=sorted(p for p in affected if p in PRODUCTS),
                                 adopted_products=adopted, eligible_not_adopted=eligible, facilities=facilities)


# ---------------------------------------------------------------------------------------------
# 3. RM decision log
# ---------------------------------------------------------------------------------------------
REASONS = {
    "approve": ["evidence_convincing", "matches_rm_knowledge", "other"],
    "edit": ["action_adjusted", "wording_adjusted", "other"],
    "dismiss": ["known_seasonal_or_one_off", "customer_already_contacted", "evidence_wrong_or_stale",
                "business_reason_known", "not_material", "other"],
}


class Decision(BaseModel):
    alert_id: str
    customer_id: str
    rm_id: str
    decision: Literal["approve", "edit", "dismiss"]
    reason: str
    note: str = ""
    final_action_id: str
    report_verdict: Verdict
    report_sha256: str
    generated_by: str
    decided_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    synthetic_data: bool = True


def report_hash(report: Report) -> str:
    return hashlib.sha256(report.model_dump_json().encode("utf-8")).hexdigest()


class DecisionLog:
    """Append-only JSONL log. A later decision on the same alert supersedes earlier ones; nothing is deleted."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, report: Report, rm_id: str, decision: str, reason: str, note: str = "",
               final_action_id: str | None = None) -> Decision:
        if reason not in REASONS[decision]:
            raise ValueError(f"reason '{reason}' not allowed for {decision}; choose from {REASONS[decision]}")
        action = final_action_id or report.recommended_action_id
        if action not in PLAYBOOK:
            raise ValueError(f"action {action} is not in the playbook")
        if decision == "dismiss":
            action = "DISMISSED"                 # no action taken; the reason feeds tuning
        d = Decision(alert_id=report.alert_id, customer_id=report.customer_id, rm_id=rm_id, decision=decision, reason=reason,
                     note=note[:500], final_action_id=action, report_verdict=report.verdict, report_sha256=report_hash(report),
                     generated_by=report.generated_by)
        self._append(d.model_dump_json())
        return d

    # Where the lines live. Platform mode keeps them in the database instead (washeej/ops/decision_store.py).
    def _append(self, line: str) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _lines(self) -> list[str]:
        return self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []

    def all(self) -> pd.DataFrame:
        lines = [x for x in self._lines() if x.strip()]
        if not lines:
            return pd.DataFrame(columns=list(Decision.model_fields))
        return pd.DataFrame([json.loads(x) for x in lines])

    def latest(self) -> pd.DataFrame:
        df = self.all()
        return df.groupby("alert_id").tail(1).reset_index(drop=True) if len(df) else df

    def summary(self) -> dict:
        """Feedback for tuning: dismiss rate and reasons by verdict (the signal a bank would use to re-weight)."""
        df = self.latest()
        if df.empty:
            return {}
        return {"n": len(df), "by_decision": df.decision.value_counts().to_dict(),
                "dismiss_rate_by_verdict": df.groupby("report_verdict").decision.apply(lambda s: round((s == "dismiss").mean(), 3)).to_dict(),
                "dismiss_reasons": df[df.decision == "dismiss"].reason.value_counts().to_dict()}


# ---------------------------------------------------------------------------------------------
# 4. Intervention outcome
# ---------------------------------------------------------------------------------------------
class Outcome(BaseModel):
    alert_id: str
    customer_id: str
    action_date: date
    follow_up_weeks_available: int
    pre_change_pct: float | None        # alert window: actual vs calendar-aware expected
    post_change_pct: float | None       # follow-up weeks: actual vs calendar-aware expected
    status: Literal["recovered", "stabilised", "continued_decline", "insufficient_follow_up"]
    note: str = "Observed trajectory after the action. Not evidence that the action caused it."


def outcome_after(ctx: DataContext, alert: Alert, action_date: date | None = None, weeks: int = 8,
                  min_weeks: int = 4, measure: str = "collections_total") -> Outcome:
    """Compare the weeks after `action_date` (default: alert date) with the calendar-aware expectation
    built before the alert. recovered: back within 10% of expected; stabilised: shortfall shrank by at
    least a third; continued_decline: otherwise."""
    pp = ctx.preds[PRIMARY]
    s = pp[(pp.customer_id == alert.customer_id) & (pp.measure == measure)]
    act = pd.Timestamp(action_date or alert.as_of)
    ws, we = pd.Timestamp(alert.window.start), pd.Timestamp(alert.window.end)
    pre = s[(s.week_start >= ws) & (s.week_start <= we)]
    post = s[(s.week_start > act) & (s.week_start <= act + pd.Timedelta(weeks=weeks))]
    ch = lambda g: float((g.value_sar.sum() / g.expected_sar.sum() - 1) * 100) if len(g) and g.expected_sar.sum() > 0 else None
    pre_c, post_c = ch(pre), ch(post)
    if len(post) < min_weeks or post_c is None:
        status = "insufficient_follow_up"
    elif post_c >= -10:
        status = "recovered"
    elif pre_c is not None and post_c >= pre_c * (2 / 3):
        status = "stabilised"
    else:
        status = "continued_decline"
    return Outcome(alert_id=alert.alert_id, customer_id=alert.customer_id, action_date=act.date(),
                   follow_up_weeks_available=int(len(post)), pre_change_pct=None if pre_c is None else round(pre_c, 1),
                   post_change_pct=None if post_c is None else round(post_c, 1), status=status)

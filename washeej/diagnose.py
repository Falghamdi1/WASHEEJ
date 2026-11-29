"""Deterministic relationship diagnosis: weigh evidence for and against three hypotheses, then choose
a verdict or INCONCLUSIVE. No LLM is involved; the agent explains this result and cannot change it.

score(h) = clip((sum of 'for' strengths - sum of 'against' strengths) / SCALE, 0, 1)
verdict  = top hypothesis if score_top >= TAU and score_top - score_second >= DELTA, else INCONCLUSIVE
confidence: high if margin >= 0.4 and top score >= 0.6, otherwise medium
Scores are evidence balances, NOT calibrated probabilities.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from washeej.schemas import Alert, Diagnosis, EvidenceItem, HypothesisScore, HYPOTHESES, Verdict

STANDARD_UNKNOWNS = ["The customer's activity at other banks (not visible to this bank)",
                     "The reason behind the change (pricing, service, a competing offer, or business conditions)"]


@dataclass(frozen=True)
class DiagnoseConfig:
    # Start values were tau 0.6 / delta 0.2 (PRODUCT_REQUIREMENTS §2.6). Re-set 17 Nov 2026 by grid search
    # on the SYNTHETIC dev set (scale 0.8-1.2, tau 0.3-0.6, delta 0.15-0.3); holdout not used.
    tau: float = 0.3
    delta: float = 0.2
    scale: float = 1.0
    # Uncorroborated ("watch") detections need stronger evidence before a verdict (same dev grid).
    watch_tau: float = 0.4
    watch_delta: float = 0.3

    def thresholds(self, alert) -> tuple[float, float]:
        return (self.watch_tau, self.watch_delta) if getattr(alert, "tier", "alert") == "watch" else (self.tau, self.delta)


def _label(score: float, against: float) -> str:
    if score >= 0.6:
        return "Strong evidence"
    if score >= 0.3:
        return "Moderate evidence"
    if score > 0:
        return "Weak evidence"
    return "Ruled out" if against > 0 else "Weak evidence"


def _scope(alert: Alert, evidence: list[EvidenceItem]) -> str:
    if alert.trigger_measure.startswith("product_dormancy"):
        return "single_product"
    m = {x.measure: x.change_pct for x in alert.measures}
    if any(e.tool == "product_usage_check" and "pos_change_pct" in e.values and e.direction == "for" for e in evidence):
        return "single_product"
    total = m.get("collections_total", 0)
    families = sum(1 for e in evidence if e.direction == "for" and e.hypothesis == "deterioration"
                   and e.tool in ("product_usage_check", "transfer_destination_check", "counterparty_check"))
    if total <= -15 and families >= 2:
        return "relationship_wide"
    return "multi_product"


def _part_c_on() -> bool:
    """Program Phase 8a switch, off by default and read on every call. The value names the parts that are on."""
    return os.environ.get("WASHEEJ_AGENT_P8") in ("C", "AC", "BC", "ABC")


def _one_product(evidence: list[EvidenceItem]) -> bool:
    """The decline sits in payroll or one lending product and nothing relationship-wide moved
    (deliverables/data_intelligence/28_Phase8_Step3.md). Reads the monthly tools' value keys only."""
    signs = [e for e in evidence if e.direction == "for" and e.hypothesis == "deterioration" and e.available]
    if any(e.tool in ("transfer_destination_check", "engagement_check", "inflow_outflow_compare") for e in signs):
        return False
    usage = [e.values for e in signs if e.tool == "product_usage_check"]
    products = {code for v in usage for code in str(v.get("closed_products") or "").split(", ") if code}
    if any("payroll_headcount_change_pct" in v for v in usage):
        products.add("PAYROLL")
    if any("financing_outstanding_now_sar" in v for v in usage) and not products & {"WCF", "ASSET_FIN"}:
        products.add("LOAN")                # repaid early, with no lending product recorded as closed
    return len(products) == 1 and products <= {"PAYROLL", "WCF", "ASSET_FIN", "LOAN"}


def _persistence(evidence: list[EvidenceItem]) -> str:
    for e in evidence:
        if e.tool == "persistence_check" and e.available:
            z = e.values.get("last_two_weeks_z", e.values.get("last_month_z"))   # weekly ledger / monthly data
            if z is None:
                return "unknown"
            return "temporary" if z > -0.5 else "persistent"
    return "unknown"


def diagnose(alert: Alert, evidence: list[EvidenceItem], cfg: DiagnoseConfig = DiagnoseConfig()) -> Diagnosis:
    scores = []
    for h in HYPOTHESES:
        sup = sum(e.strength for e in evidence if e.hypothesis == h and e.direction == "for" and e.available)
        ag = sum(e.strength for e in evidence if e.hypothesis == h and e.direction == "against" and e.available)
        sc = min(max((sup - ag) / cfg.scale, 0.0), 1.0)
        scores.append(HypothesisScore(name=h, support=round(sup, 2), against=round(ag, 2), score=round(sc, 2), label=_label(sc, ag)))
    ranked = sorted(scores, key=lambda s: s.score, reverse=True)
    top, second = ranked[0], ranked[1]
    margin = round(top.score - second.score, 2)
    tau, delta = cfg.thresholds(alert)
    if top.score >= tau and margin >= delta:
        verdict = Verdict(top.name)
        confidence = "high" if (margin >= 0.4 and top.score >= 0.6) else "medium"
    else:
        verdict, confidence = Verdict.INCONCLUSIVE, "n/a"
    missing = [e.text for e in evidence if not e.available] + STANDARD_UNKNOWNS
    if verdict == Verdict.CONTRACTION:
        missing.append("Recent financial statements or management accounts")
    scope = "n/a" if verdict in (Verdict.SEASONAL, Verdict.INCONCLUSIVE) else _scope(alert, evidence)
    if verdict == Verdict.DETERIORATION and scope == "multi_product" and _part_c_on() and _one_product(evidence):
        scope = "single_product"
    return Diagnosis(alert_id=alert.alert_id, verdict=verdict, confidence=confidence, scope=scope,
                     persistence=_persistence(evidence), hypotheses=scores, evidence=evidence, missing_evidence=missing,
                     margin=margin, rule=f"verdict if top score >= {tau} and margin >= {delta}; else inconclusive")

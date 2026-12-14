"""Phase 3 decision layer: named explanations, signal breadth, concern level, suppression, and the
10-question explanation. SYNTHETIC DATA. Deterministic; no LLM.

It sits ON TOP of the [D] diagnosis (seasonal / contraction / deterioration / inconclusive), which is not
changed. It answers two further questions:
  1. Which named explanation fits best?  Eight are scored from the same evidence items:
       seasonal, business_contraction, financial_distress, channel_migration, temporary_disruption,
       operational_problem, migration_to_other_provider, incomplete_data
     Each gets support (for) and against, a score = clip(for - against, 0, 1), and a status:
       supported >= 0.5 | possible >= 0.25 | not supported (score 0 with evidence against) | insufficient (no evidence)
     Roll-up to the [D] outcomes: seasonal -> Seasonal; business_contraction, financial_distress -> Contraction;
     migration_to_other_provider, operational_problem -> Deterioration; channel_migration, temporary_disruption,
     incomplete_data -> no cause established (reported as a named non-deterioration explanation).
  2. How concerned should the bank be?  One of six levels, by written rules (RULES below).
Breadth = number of DIFFERENT signal families (money in, payroll, cards, liquidity, financing, products,
engagement, service, interactions) with evidence for a move away from the bank. One family alone is
never more than Monitor.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from washeej import s4
from washeej.gate import _check_text
from washeej.playbook import PLAYBOOK
from washeej.schemas import Alert, Diagnosis, EvidenceItem, Report

EXPLANATIONS = ("seasonal", "business_contraction", "financial_distress", "channel_migration", "temporary_disruption",
                "operational_problem", "migration_to_other_provider", "incomplete_data")
ROLL_UP = {"seasonal": "seasonal", "business_contraction": "contraction", "financial_distress": "contraction",
           "migration_to_other_provider": "deterioration", "operational_problem": "deterioration",
           "channel_migration": "none", "temporary_disruption": "none", "incomplete_data": "none"}
LABEL = {"seasonal": "Normal seasonality", "business_contraction": "Business contraction", "financial_distress": "Financial distress",
         "channel_migration": "Channel migration within the bank", "temporary_disruption": "Temporary disruption",
         "operational_problem": "Operational / service problems", "migration_to_other_provider": "Activity moving to another provider",
         "incomplete_data": "Incomplete data"}
LEVELS = ("normal", "contextual_change", "monitor", "early_warning", "high_priority", "inconclusive")
LEVEL_LABEL = {"normal": "Normal", "contextual_change": "Contextual change", "monitor": "Monitor", "early_warning": "Early warning",
               "high_priority": "High-priority investigation", "inconclusive": "Inconclusive"}
RULES = [
    "R1 Incomplete data supported (missing months behind the case) -> Inconclusive; no RM case.",
    "R2 Seasonal verdict, or seasonality / channel migration / temporary disruption supported, stronger than contraction, "
    "distress and service problems, while a move away is not (score < 0.3) -> Contextual change; suppressed (no RM case), "
    "reason logged.",
    "R3 Deterioration with breadth >= 3, an alert-tier case and high confidence -> High-priority investigation.",
    "R4 Deterioration with breadth >= 2, or high confidence on an alert-tier case -> Early warning.",
    "R5 Contraction with financial distress supported -> Early warning (business-health review, credit team).",
    "R6 Any other deterioration or contraction, or an inconclusive case where a move away or a service problem is "
    "possible (>= 0.3) -> Monitor.",
    "R7 Otherwise -> Inconclusive (evidence too thin); listed, not queued.",
    "Cap: a watch-tier case (one baseline, or an interaction / service signal alone) is at most Early warning; breadth 1 is at most Monitor.",
]

FAMILY = {"transfer_destination_check": "liquidity", "engagement_check": "engagement", "service_quality_check": "service",
          "inflow_outflow_compare": "money_in"}


@dataclass
class ExplanationScore:
    name: str
    label: str
    rolls_up_to: str
    support: float
    against: float
    score: float
    status: str
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)


@dataclass
class Assessment:
    alert_id: str
    concern: str
    concern_label: str
    rule: str
    suppressed: bool
    suppression_reason: str | None
    primary_explanation: str
    breadth: int
    families: list[str]
    explanations: list[ExplanationScore]
    questions: dict[str, str]
    questions_checked: bool
    question_failures: list[str]

    def to_json(self) -> dict:
        return asdict(self)


def _family(e: EvidenceItem) -> str | None:
    if e.tool in FAMILY:
        return FAMILY[e.tool]
    if e.tool == "product_usage_check":
        v = e.values
        if "payroll_employees_now" in v:
            return "payroll"
        if "pos_change_pct" in v:
            return "cards"
        if "financing_outstanding_now_sar" in v:
            return "financing"
        if "products_closed_last_6_months" in v:
            return "products"
    if e.tool == "interactions_check":
        v = e.values
        if "service_complaints" in v:
            return "service"
        return "interactions"
    return None


def explanation_items(evidence: list[EvidenceItem]) -> list[tuple[str, str, float, EvidenceItem]]:
    """(explanation, for|against, strength, item): how each evidence item bears on each named explanation."""
    out = []
    for e in evidence:
        if not e.available:
            continue
        v, t, h, d, s = e.values, e.tool, e.hypothesis, e.direction, e.strength
        if t == "data_coverage_check":
            if v.get("months_not_received", 0):
                out.append(("incomplete_data", "for", 0.6, e))
            elif "months_checked" in v:
                out.append(("incomplete_data", "against", 0.3, e))
            continue
        if t == "product_usage_check" and "card_sales_total_change_pct" in v and d == "against" and h == "deterioration":
            out.append(("channel_migration", "for", max(s, 0.55), e))
            continue
        if t == "product_usage_check" and "card_sales_total_change_pct" in v and h == "contraction":
            out.append(("business_contraction", "against", s, e))
            continue
        if t == "product_usage_check" and "pos_change_pct" in v and d == "for":
            out.append(("channel_migration", "against", 0.4, e))
            out.append(("migration_to_other_provider", "for", s, e))
            continue
        if t == "persistence_check":
            if d == "against" and h == "deterioration":
                out.append(("temporary_disruption", "for", 0.45, e))
            elif d == "against" and h == "contraction":
                continue
            elif "months_below_range" in v and v.get("months_below_range", 0) >= 2:
                out.append(("temporary_disruption", "against", 0.35, e))
            continue
        if t == "distress_check":
            if d == "for":
                out.append(("financial_distress", "for", s, e))
            elif d == "against" and h == "contraction":
                out.append(("financial_distress", "against", s + 0.2, e))
            elif d == "against" and h == "deterioration":
                out.append(("migration_to_other_provider", "against", s, e))
            continue
        if t == "product_usage_check" and "payroll_employees_now" in v and h == "contraction" and d == "for":
            out.append(("financial_distress", "for", s, e))
            continue
        if t == "interactions_check" and h == "contraction" and d == "for":
            out.append(("financial_distress", "for", s, e))
            continue
        if t in ("service_quality_check",) or (t == "interactions_check" and "service_complaints" in v):
            if d == "for":
                out.append(("operational_problem", "for", s + 0.1, e))
                out.append(("migration_to_other_provider", "for", s * 0.5, e))
            elif d == "against":
                out.append(("operational_problem", "against", s + 0.1, e))
            continue
        if h == "seasonal":
            out.append(("seasonal", d, s, e))
        elif h == "contraction" and d in ("for", "against"):
            out.append(("business_contraction", d, s, e))
        elif h == "deterioration" and d in ("for", "against"):
            out.append(("migration_to_other_provider", d, s, e))
    return out


def _score_all(evidence: list[EvidenceItem]) -> list[ExplanationScore]:
    items = explanation_items(evidence)
    res = []
    for name in EXPLANATIONS:
        f = [x for x in items if x[0] == name and x[1] == "for"]
        a = [x for x in items if x[0] == name and x[1] == "against"]
        sup, ag = round(sum(x[2] for x in f), 2), round(sum(x[2] for x in a), 2)
        sc = round(min(max(sup - ag, 0.0), 1.0), 2)
        if not f and not a:
            status = "insufficient"
        elif sc >= 0.5:
            status = "supported"
        elif sc >= 0.25:
            status = "possible"
        else:
            status = "not supported"
        res.append(ExplanationScore(name, LABEL[name], ROLL_UP[name], sup, ag, sc, status,
                                    sorted({x[3].evidence_id for x in f}), sorted({x[3].evidence_id for x in a})))
    return res


def assess(alert: Alert, dx: Diagnosis, report: Report) -> Assessment:
    ex = _score_all(dx.evidence)
    by = {e.name: e for e in ex}
    fams = sorted({f for e in dx.evidence if e.available and e.direction == "for" and e.hypothesis == "deterioration"
                   for f in [_family(e)] if f})
    breadth = len(fams)
    v, tier, conf = dx.verdict.value, alert.tier, dx.confidence
    move, svc = by["migration_to_other_provider"].score, by["operational_problem"].score
    benign = max(("seasonal", "channel_migration", "temporary_disruption"), key=lambda n: by[n].score)
    if by["incomplete_data"].score >= 0.5:
        level, rule = "inconclusive", RULES[0]
    elif v == "seasonal" or (by[benign].score >= 0.5 and move < 0.3 and v != "contraction"
                             and by[benign].score > max(by["financial_distress"].score, by["business_contraction"].score, svc)):
        level, rule = "contextual_change", RULES[1]
    elif v == "deterioration" and breadth >= 3 and tier == "alert" and conf == "high":
        level, rule = "high_priority", RULES[2]
    elif v == "deterioration" and (breadth >= 2 or (conf == "high" and tier == "alert")):
        level, rule = "early_warning", RULES[3]
    elif v == "contraction" and by["financial_distress"].score >= 0.5:
        level, rule = "early_warning", RULES[4]
    elif v in ("deterioration", "contraction") or move >= 0.3 or svc >= 0.3:
        level, rule = "monitor", RULES[5]
    else:
        level, rule = "inconclusive", RULES[6]
    if breadth <= 1 and level in ("early_warning", "high_priority") and v == "deterioration" and tier != "alert":
        level, rule = "monitor", RULES[7]
    if tier == "watch" and level == "high_priority":
        level, rule = "early_warning", RULES[7]
    suppressed = level == "contextual_change"
    primary = max(ex, key=lambda e: (e.score, e.support)).name if any(e.score > 0 for e in ex) else "insufficient_evidence"
    reason = f"{LABEL[primary] if primary in LABEL else 'Normal variation'} explains the change; no move away from the bank is supported" \
        if suppressed else None
    q, ok, fails = questions(alert, dx, report, ex, level, rule, fams)
    return Assessment(alert.alert_id, level, LEVEL_LABEL[level], rule, suppressed, reason, primary, breadth, fams, ex, q, ok, fails)


def questions(alert: Alert, dx: Diagnosis, report: Report, ex: list[ExplanationScore], level: str, rule: str, fams: list[str]):
    """The 10 questions every case answers. Built only from evidence texts and detector fields, then checked
    with the evidence gate's own number/date/claim checks against the case evidence."""
    ev = {e.evidence_id: e for e in dx.evidence}
    drops = [m for m in alert.measures if m.change_pct <= -10]
    lead = dx.verdict.value if dx.verdict.value != "inconclusive" else max(dx.hypotheses, key=lambda h: h.score).name
    ok = None
    if s4.on("E"):          # Stage 4 Part E: answers quote no unreliable or tool-error item
        from washeej.evidence_types import claimable
        ok = claimable(dx.evidence)
    usable = [e for e in dx.evidence if ok is None or e.evidence_id in ok]
    fors = sorted([e for e in usable if e.available and e.direction == "for" and e.hypothesis == lead], key=lambda e: -e.strength)
    against = sorted([e for e in usable if e.available and ((e.hypothesis == lead and e.direction == "against")
                      or (e.hypothesis not in (lead, "none") and e.direction == "for"))], key=lambda e: -e.strength)
    unusual = [e for e in usable if e.tool in ("baseline_calendar_check", "sector_compare") and e.available and e.direction != "neutral"]
    alts = sorted([e for e in ex if e.score > 0 or e.status == "not supported"], key=lambda e: -e.score)
    q = {
        "what_changed": "; ".join(f"{m.measure}: {m.change_pct}% against expected over the case window" for m in drops)
                        or f"Signal: {alert.trigger_measure} (detector {alert.detector})",
        "when_started": f"Case window {alert.window.start} to {alert.window.end}; detected at month end {alert.as_of}.",
        "products_affected": ", ".join(fams) if fams else "No product family shows a move away from the bank.",
        "how_unusual": " / ".join(e.text for e in unusual[:2]) or "No expected range available yet (short history).",
        "evidence_for": " / ".join(f"{e.text} [{e.evidence_id}]" for e in fors[:3]) or "None.",
        "evidence_against": " / ".join(f"{e.text} [{e.evidence_id}]" for e in against[:3]) or "None recorded.",
        "alternatives_considered": "; ".join(f"{e.label}: {e.status}" for e in alts) or "No alternative had any evidence.",
        "missing_information": "; ".join(dx.missing_evidence[:4]),
        "why_this_level": f"{LEVEL_LABEL[level]}. {rule}",
        "next_step": PLAYBOOK[report.recommended_action_id].steps[0] if level != "contextual_change" else
                     "No RM action. Re-check automatically next month.",
    }
    # numbers here may only come from evidence values or the detector (alert measures and dates)
    fails: list[str] = []
    dates = frozenset(str(x) for x in (alert.window.start, alert.window.end, alert.as_of))
    pseudo = list(dx.evidence) + [EvidenceItem(evidence_id="DET", tool="detector", hypothesis="none", direction="neutral", strength=0,
                                               values={m.measure: m.change_pct for m in alert.measures}, text="")]
    for k in ("what_changed", "when_started", "how_unusual", "evidence_for", "evidence_against", "next_step"):
        _check_text(q[k], pseudo, k, fails, dates)
    fails = [f for f in fails if "forbidden claim" not in f or k == "next_step"]
    return q, not fails, fails

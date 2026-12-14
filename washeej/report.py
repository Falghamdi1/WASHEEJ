"""Deterministic (template) investigation report built only from the diagnosis and its evidence.
Used when LLM_MODE=template, as the offline fallback, and as the reference the gate is tested on."""
from __future__ import annotations

from washeej import s4
from washeej.playbook import PLAYBOOK, default_action
from washeej.schemas import Alert, Diagnosis, Report, Statement, Verdict

_ASSUMPTION = {
    Verdict.SEASONAL: "The movement reflects the customer's normal calendar pattern rather than a change in the relationship.",
    Verdict.CONTRACTION: "The customer's own business activity appears to be shrinking; this does not indicate a move away from the bank.",
    Verdict.DETERIORATION: "The business appears active while part of its activity no longer runs through this bank; the cause is not known.",
    Verdict.INCONCLUSIVE: "The evidence does not clearly favour one explanation.",
}
_HEAD = {
    Verdict.SEASONAL: "Seasonal movement, no action needed",
    Verdict.CONTRACTION: "Likely business contraction",
    Verdict.DETERIORATION: "Possible relationship deterioration",
    Verdict.INCONCLUSIVE: "Inconclusive: more evidence needed",
}


def fixed_headline(verdict: Verdict, scope: str) -> str:
    """The headline for a verdict and scope. Local-model reports use it too: a model-written headline once stated the
    opposite direction and passed the gate, which checks numbers and banned claims, not meaning."""
    return _HEAD[verdict] + {"single_product": " (single product)", "multi_product": " (several products)",
                             "relationship_wide": " (relationship-wide)"}.get(scope, "")


def template_report(alert: Alert, dx: Diagnosis) -> Report:
    v = dx.verdict
    top = {h.name for h in sorted(dx.hypotheses, key=lambda h: h.score, reverse=True)[:2]}
    statements = []
    ok = None
    if s4.on("E"):          # Stage 4 Part E: missing, unreliable and tool-error items support no claim
        from washeej.evidence_types import claimable
        ok = claimable(dx.evidence)
    for e in sorted(dx.evidence, key=lambda e: e.strength, reverse=True):
        if not e.available or e.direction == "neutral" and e.hypothesis != "none" or ok is not None and e.evidence_id not in ok:
            continue
        if e.direction == "neutral" or e.hypothesis in top or e.strength >= 0.4:
            same = next((s for s in statements if s.text == e.text), None)
            if same:                                   # several tools can report the same data gap: say it once,
                same.evidence_ids.append(e.evidence_id)   # citing all of them (gate rule 8 rejects repetition)
            else:
                statements.append(Statement(text=e.text, kind="fact", evidence_ids=[e.evidence_id]))
    support_ids = [e.evidence_id for e in dx.evidence if e.direction == "for" and e.hypothesis == v.value
                   and (ok is None or e.evidence_id in ok)][:3]
    statements.append(Statement(text=_ASSUMPTION[v], kind="assumption", evidence_ids=support_ids))
    for m in dx.missing_evidence[:4]:
        statements.append(Statement(text=m, kind="unknown"))
    action = default_action(v, dx.scope)
    return Report(alert_id=alert.alert_id, customer_id=alert.customer_id, verdict=v, confidence=dx.confidence,
                  headline=fixed_headline(v, dx.scope), statements=statements, missing_evidence=dx.missing_evidence,
                  recommended_action_id=action, next_investigation=PLAYBOOK[action].steps[0], generated_by="template")

"""Print one investigation (SYNTHETIC data).

Usage: python -m washeej.investigate dev [ALERT_ID] [--mode template|local] [--lang en|ar]
Without ALERT_ID, lists the first corroborated alerts.
"""
from __future__ import annotations

import argparse

from washeej import config
from washeej.agent import investigate
from washeej.context import DataContext
from washeej.playbook import PLAYBOOK


def render(inv) -> str:
    r, dx = inv.report, inv.diagnosis
    lines = [config.SYNTHETIC_LABEL, f"{r.alert_id} | customer {r.customer_id} | mode {inv.mode}"
             + (f" ({inv.llm_error})" if inv.llm_error else ""),
             f"VERDICT: {r.verdict.value.upper()} (confidence {r.confidence}, scope {dx.scope}, persistence {dx.persistence})",
             f"{r.headline}", "", "Competing explanations:"]
    lines += [f"  {h.name:13s} score {h.score:.2f}  for {h.support:.2f} / against {h.against:.2f}  {h.label}" for h in dx.hypotheses]
    lines += ["", "Statements:"] + [f"  [{s.kind}] {s.text}  {s.evidence_ids or ''}" for s in r.statements]
    lines += ["", "Missing evidence:"] + [f"  - {m}" for m in r.missing_evidence]
    act = PLAYBOOK[r.recommended_action_id]
    lines += ["", f"Recommended action ({act.action_id}, human decides): {act.title}"] + [f"  - {s}" for s in act.steps]
    lines += ["", f"Evidence gate: {'PASSED' if inv.gate.passed else 'BLOCKED'}"] + [f"  ! {f}" for f in inv.gate.failures]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    ap.add_argument("alert_id", nargs="?")
    ap.add_argument("--mode", default=None)
    ap.add_argument("--lang", default="en", choices=["en", "ar"])
    a = ap.parse_args()
    ctx = DataContext.load(a.dataset)
    if not a.alert_id:
        for x in [x for x in ctx.alerts if x.tier == "alert"][:20]:
            print(x.alert_id, x.customer_id, x.as_of, x.trigger_measure, x.calendar_overlap)
    else:
        print(render(investigate(ctx, ctx.alert(a.alert_id), mode=a.mode, language=a.lang)))

"""Program Phase 8a step 3: what the Part C scope rule did on development data, and what the one allowed revision would
have done. SYNTHETIC DATA ONLY.

  # at commit f3acd0d (the commit that holds the rule):
  python -m eval.p8_agent cases --split dev --switch C && python -m eval.p8_agent judge --split dev --switch C
  # then, at any later commit:
  python -m eval.p8_step3          # needs p8_step2_items.parquet from python -m eval.p8_step2

The revision only adds "wider sign" conditions, so it can only move fewer cases: its effect is counted exactly by removing
the matched cases from those the first rule moved. Hidden labels select and score cases, after the verdicts.
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from eval import agent_eval_v3 as A
from eval import p8_agent as P


def main() -> None:
    off, on = (pd.read_parquet(P.cases_path("dev", s)) for s in ("off", "C"))
    judged = json.loads((P.OUT / "p8_judge_dev_C.json").read_text(encoding="utf-8"))
    m = off.merge(on, on=["customer_id", "alert_id"], suffixes=("", "_on"), validate="1:1")
    assert len(m) == len(off) == len(on)
    res = dict(label=judged["label"], part_c=judged["parts"]["C"], broken_guardrails=judged["broken_guardrails"],
               alerts=len(m), differs={c: int((m[c] != m[c + "_on"]).sum()) for c in ("verdict", "concern", "primary", "breadth", "scope")},
               gate_failed=int((~on.gate_passed).sum()), forbidden=int(on.forbidden.sum()),
               scope_values_switch_off=off.scope.value_counts().to_dict())

    items = pd.read_parquet(P.OUT / "p8_step2_items.parquet")
    items = items[items.available & (items.direction == "for")]
    keys = lambda d: set(zip(d.dataset, d.alert_id))
    payroll = keys(items[(items.tool == "product_usage_check") & (items.hypothesis == "deterioration")
                         & items["values"].astype(str).str.contains("payroll_headcount_change_pct")])
    money_in = keys(items[items.tool == "inflow_outflow_compare"])          # filed as contraction when payments fall too
    service = keys(items[(items.tool == "service_quality_check") & (items.hypothesis == "deterioration")])
    revisions = {"first rule": set(), "plus money in falling": money_in, "plus failed transactions": service,
                 "plus both": money_in | service}

    u0, u1 = (P.units(x, P.NAMES["dev"]) for x in (off, on))
    j = u0.merge(u1[["unit", "customer_id", "scope"]], on=["unit", "customer_id"], suffixes=("", "_on"), validate="1:1")
    j["key"] = list(zip(j.customer_id.str.split(":").str[0], j.alert_id))
    for unit in ("after", "first"):
        a = j[j.unit == unit]
        single = (a.role == "decline") & a.scenario_id.isin(A.SINGLE)
        wide = (a.role == "decline") & ~a.scenario_id.isin(A.SINGLE)
        moved = a.scope != a.scope_on
        det = a.verdict == "deterioration"
        r = dict(single_cases=int(single.sum()), single_correct_off=int((single & det & (a.scope == "single_product")).sum()),
                 wider_cases=int(wide.sum()), wider_correct_off=int((wide & det & (a.scope != "single_product")).sum()),
                 moved_by_scenario=a[moved].scenario_id.value_counts().to_dict(),
                 wider_losses_with_a_payroll_headcount_item=int(a[moved & wide].key.isin(payroll).sum()))
        for name, drop in revisions.items():
            kept = moved & ~a.key.isin(drop)
            r[name] = dict(single_gain=int((kept & single).sum()), single_gain_points=round(100 * float((kept & single).sum() / single.sum()), 1),
                           wider_loss=int((kept & wide).sum()), wider_loss_points=round(100 * float((kept & wide).sum() / wide.sum()), 1),
                           healthy_moved=int((kept & (a.role == "healthy")).sum()))
        res[unit] = r
    (P.OUT / "p8_step3.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

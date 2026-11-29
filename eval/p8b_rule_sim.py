"""Program Phase 8b: three candidate rules so a missing source cannot create a verdict. SYNTHETIC DATA ONLY.

  python -m eval.p8b_rule_sim run        # one pass over the audit's removals with switch D; about an hour
  python -m eval.p8b_rule_sim judge      # computes every candidate from the saved sums

Design: deliverables/data_intelligence/31_Phase8b_Missing_Source_Rule.md. Nothing under washeej/ changes. Hidden labels
only give each case its role, in `judge`, after the verdicts.
"""
from __future__ import annotations

import json
import os
import sys

import pandas as pd

from eval import p8_agent as P
from eval import p8b_audit as B
from washeej import config
from washeej.diagnose import DiagnoseConfig, diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.schemas import HYPOTHESES, Verdict
from washeej.team.tools import _trigger
from washeej.tools import run_all

CFG = DiagnoseConfig()
ROWS = P.OUT / "p8b_rule_rows.parquet"


# ------------------------------------------------------------------------------------------ the missing items of one case
def missing_kind(tool: str, text: str) -> str:
    """Which check could not run. Only used on items that are unavailable without the source and were not with it."""
    if tool in ("baseline_calendar_check", "sector_compare", "persistence_check"):
        return tool
    if tool == "product_usage_check":
        for key, kind in (("Days past due", "arrears"), ("Payroll headcount", "payroll"), ("POS sales", "pos"), ("E-commerce", "pos"),
                          ("interactions", "renewal_notes")):
            if key in text:
                return f"usage:{kind}"
        return "usage:other"                      # loan balances, register, recorded headcount: nothing counts against
    if tool == "distress_check":
        return "distress:credit_use" if "Credit limit" in text else "distress:arrears"
    if tool == "service_quality_check":
        return "service:complaints" if "complaints" in text else "service:failed_txns"
    return tool


# C: the most each missing check could have counted AGAINST a hypothesis, from the strength limits in washeej/team/tools.py
AGAINST_AT_MOST = {
    "baseline_calendar_check": {"seasonal": 0.9 + 0.35},
    "sector_compare": {"seasonal": 0.8},
    "persistence_check": {"contraction": 0.3, "deterioration": 0.3},
    "inflow_outflow_compare": {"contraction": 0.7 * 0.6, "deterioration": 0.2},
    "transfer_destination_check": {"deterioration": 0.15},
    "usage:arrears": {"contraction": 0.25},
    "usage:payroll": {"contraction": 0.25},
    "usage:pos": {"deterioration": 0.55, "contraction": 0.3},
    "usage:renewal_notes": {"deterioration": 0.5},
    "distress:arrears": {"deterioration": 0.4, "contraction": 0.2},
    "engagement_check": {"deterioration": 0.1},
    "interactions_check": {"deterioration": 0.15},
    "service:failed_txns": {"deterioration": 0.1},
}


# ------------------------------------------------------------------------------------------ verdict from sums
def verdict_from(sums: dict, tier: str, extra_against: dict | None = None) -> str:
    """washeej.diagnose.diagnose's rule on (support, against) sums; `extra_against` per hypothesis."""
    tau, delta = (CFG.watch_tau, CFG.watch_delta) if tier == "watch" else (CFG.tau, CFG.delta)
    scores = [(h, round(min(max((sums[h][0] - sums[h][1] - (extra_against or {}).get(h, 0)) / CFG.scale, 0.0), 1.0), 2))
              for h in HYPOTHESES]
    ranked = sorted(scores, key=lambda s: s[1], reverse=True)
    return ranked[0][0] if ranked[0][1] >= tau and round(ranked[0][1] - ranked[1][1], 2) >= delta else "inconclusive"


def candidate(name: str, row: dict) -> str:
    verdict, kinds = row["verdict"], row["missing"]
    if not kinds:
        return verdict
    sums = row["sums"]
    if name == "A_blunt":
        out = verdict_from(sums, row["tier"], {h: 0.5 for h in HYPOTHESES})
    elif name == "B_veto":
        blocked = set()
        if "distress:arrears" in kinds or "usage:arrears" in kinds:
            blocked.add("contraction")
        if {"inflow_outflow_compare", "transfer_destination_check", "service:failed_txns"} & set(kinds):
            blocked.add("deterioration")
        if {"baseline_calendar_check", "sector_compare"} <= set(kinds):
            blocked.add("seasonal")
        out = "inconclusive" if verdict in blocked else verdict
    else:                                          # C_worst_case
        if verdict == "inconclusive":
            return verdict
        bound = sum(AGAINST_AT_MOST.get(k, {}).get(verdict, 0) for k in set(kinds))
        out = verdict if verdict_from(sums, row["tier"], {verdict: bound}) == verdict else "inconclusive"
    return out


# ------------------------------------------------------------------------------------------ one run
def look(ctx, a):
    items = run_all(ctx, a)
    dx = diagnose(a, items)
    sums = {h: [sum(e.strength for e in items if e.available and e.hypothesis == h and e.direction == d) for d in ("for", "against")]
            for h in HYPOTHESES}
    return items, dx, sums


def main_run() -> None:
    os.environ["WASHEEJ_AGENT_P8"] = "D"
    base = B.TeamContext.load(B.DATASET)
    sample = B.sample_alerts(base.alerts)
    full, complete = {}, 0
    for alerts in sample.values():
        for a in alerts:
            items, dx, _ = look(base, a)
            full[a.alert_id] = (dx.verdict.value, {(e.tool, e.text) for e in items if not e.available})
            complete += any("not received" in t or "interactions were received" in t for _, t in full[a.alert_id][1])
    rows = []
    variants = [(s, m) for s in B.SOURCES for m in ("never", "stopped") if not (m == "stopped" and s in B.NO_STOPPED)]
    for source, mode in variants:
        ctx = None
        for month, alerts in sample.items():
            if mode == "stopped" or ctx is None:
                ctx = B.remove(base, source, None if mode == "never" else month)
                B.predict(ctx)
            for a in alerts:
                items, dx, sums = look(ctx, a)
                verdict_full, unavailable_full = full[a.alert_id]
                kinds = sorted({missing_kind(e.tool, e.text) for e in items if not e.available and (e.tool, e.text) not in unavailable_full})
                forced = dx.model_copy(update=dict(verdict=Verdict.INCONCLUSIVE, confidence="n/a", scope="n/a"))
                assert verdict_from(sums, a.tier) == dx.verdict.value, ("control", a.alert_id)
                rows.append(dict(source=source, mode=mode, alert_id=a.alert_id, customer_id=a.customer_id, tier=a.tier,
                                 trigger=_trigger(a), full=verdict_full, verdict=dx.verdict.value, sums=json.dumps(sums),
                                 missing=json.dumps(kinds), gate_inconclusive=apply_gate(template_report(a, forced), forced, a).passed))
        pd.DataFrame(rows).to_parquet(ROWS)
        print(source, mode, len(rows), flush=True)
    (P.OUT / "p8b_rule_run.json").write_text(json.dumps(dict(cases=len(full), full_data_cases_with_a_not_received_item=int(complete))),
                                             encoding="utf-8")


# ------------------------------------------------------------------------------------------ judge
def main_judge() -> None:
    d = pd.read_parquet(ROWS)
    d["sums"], d["missing"] = d.sums.map(json.loads), d.missing.map(json.loads)
    truth = P.load_truth((B.DATASET,))[["customer_id", "role"]]
    d["customer_id"] = B.DATASET + ":" + d.customer_id
    d = d.merge(truth, on="customer_id", how="left")
    assert d.role.notna().all()
    res = dict(label=config.SYNTHETIC_LABEL, dataset=B.DATASET, rows=len(d), **json.loads((P.OUT / "p8b_rule_run.json").read_text(encoding="utf-8")))
    records = d.to_dict("records")
    for name in ("none_switch_D_today", "A_blunt", "B_veto", "C_worst_case"):
        d["out"] = d.verdict if name.startswith("none") else [candidate(name, r) for r in records]
        created = d[(d.out != d.full) & (d.out != "inconclusive")]
        lost = d[(d.full != "inconclusive") & (d.out == "inconclusive")]
        extra = d[(d.verdict == d.full) & (d.full != "inconclusive") & (d.out == "inconclusive")]
        r = dict(created=int(len(created)),
                 created_by_source={f"{s}|{m}|{v}": int(n) for (s, m, v), n in created.groupby(["source", "mode", "out"]).size().items()},
                 full_verdicts_lost=int(len(lost)), lost_by_role=lost.role.value_counts().to_dict(),
                 right_verdicts_the_rule_withholds=int(len(extra)),
                 withheld_by_role_and_verdict={f"{a}|{b}": int(n) for (a, b), n in extra.groupby(["role", "full"]).size().items()},
                 withheld_by_source={s: int(n) for s, n in extra[extra["mode"] == "never"].source.value_counts().items()},
                 rule_changed=int((d.out != d.verdict).sum()),
                 gate_failed_on_changed=int((~d[d.out != d.verdict].gate_inconclusive).sum()))
        res[name] = r
    res["full_verdicts_times_removals"] = int((d.full != "inconclusive").sum())
    (P.OUT / "p8b_rule_judge.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dict(run=main_run, judge=main_judge)[sys.argv[1]]()

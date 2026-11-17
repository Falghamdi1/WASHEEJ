"""Diagnosis-stage evaluation on a SYNTHETIC dataset (reads hidden labels only after diagnosing).

For each customer's first tier-"alert" (and separately first alert-or-watch), compare the deterministic
verdict with the scenario's expected outcome.
  correct for positives: verdict == expected outcome (contraction / deterioration / inconclusive)
  acceptable for alerted negatives: seasonal or inconclusive (not escalated as contraction/deterioration)

Usage: python -m eval.diagnosis_eval dev [--tau 0.5 --delta 0.2]
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from washeej import config
from washeej.context import DataContext
from washeej.diagnose import DiagnoseConfig, diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.tools import run_all


def investigate_all(ctx: DataContext, cfg: DiagnoseConfig, tiers=("alert", "watch")):
    rows, evidence = [], {}
    seen = set()
    for a in ctx.alerts:
        if a.tier not in tiers or (a.customer_id, a.tier) in seen:
            continue
        seen.add((a.customer_id, a.tier))
        ev = evidence.get(a.alert_id) or run_all(ctx, a)
        evidence[a.alert_id] = ev
        dx = diagnose(a, ev, cfg)
        g = apply_gate(template_report(a, dx), dx, a, cfg)
        rows.append(dict(alert_id=a.alert_id, customer_id=a.customer_id, tier=a.tier, as_of=a.as_of, verdict=dx.verdict.value,
                         confidence=dx.confidence, scope=dx.scope, persistence=dx.persistence, margin=dx.margin,
                         gate_passed=g.passed, gate_failures="; ".join(g.failures),
                         **{f"s_{h.name}": h.score for h in dx.hypotheses}))
    return pd.DataFrame(rows), evidence


def score(df: pd.DataFrame, name: str) -> dict:
    h = pd.read_parquet(config.dataset_dir(name) / "scenarios_hidden.parquet")
    d = df.merge(h[["customer_id", "scenario", "expected_outcome", "expected_scope"]], on="customer_id")
    pos = d.expected_outcome != "no_alert"
    d["correct"] = (pos & (d.verdict == d.expected_outcome)) | (~pos & d.verdict.isin(["seasonal", "inconclusive"]))
    out = {"n": len(d), "correct_rate": round(d.correct.mean(), 3),
           "correct_rate_positives": round(d[pos].correct.mean(), 3) if pos.any() else None,
           "acceptable_rate_negatives": round(d[~pos].correct.mean(), 3) if (~pos).any() else None,
           "gate_pass_rate": round(d.gate_passed.mean(), 3),
           "confusion": pd.crosstab(d.scenario, d.verdict).to_dict(orient="index")}
    det = d[(d.expected_outcome == "deterioration") & (d.verdict == "deterioration")]
    if len(det):
        out["scope_match_on_correct_deterioration"] = round((det.scope == det.expected_scope).mean(), 3)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    ap.add_argument("--tau", type=float, default=DiagnoseConfig.tau)
    ap.add_argument("--delta", type=float, default=DiagnoseConfig.delta)
    a = ap.parse_args()
    ctx = DataContext.load(a.dataset)
    df, _ = investigate_all(ctx, DiagnoseConfig(tau=a.tau, delta=a.delta))
    print(f"SYNTHETIC benchmark, dataset={a.dataset}, diagnosis stage (template reports)")
    for tier in ("alert", "watch"):
        print(tier, json.dumps(score(df[df.tier == tier], a.dataset), indent=1, default=str))
    bad = df[~df.gate_passed]
    if len(bad):
        print("GATE FAILURES:", bad.gate_failures.head(10).tolist())

"""Phase 5 measurement on a SYNTHETIC dataset: RM workload vs the weekly budget, and what happened to
customers in the weeks after an alert (by verdict, and by hidden scenario - read only here, after
diagnosis). The simulator models NO interventions, so this measures natural trajectories: it is the
baseline any future intervention effect would have to beat, not an intervention effect.

Usage: python -m eval.workflow_eval dev
"""
from __future__ import annotations

import argparse
import json

import pandas as pd

from washeej import config
from washeej.agent import investigate
from washeej.context import DataContext
from washeej.workflow import DEFAULT_WEEKLY_BUDGET, build_queue, outcome_after


def main(name: str) -> dict:
    ctx = DataContext.load(name)
    rm_of = ctx.customers.set_index("customer_id").rm_id.to_dict()
    invs = [investigate(ctx, a, mode="template") for a in ctx.alerts]
    by_week: dict = {}
    for inv in invs:
        by_week.setdefault(inv.alert.as_of, []).append((inv.alert, inv.diagnosis))
    load = []
    for wk, items in sorted(by_week.items()):
        q = build_queue(items, rm_of, DEFAULT_WEEKLY_BUDGET)
        for rm, g in pd.DataFrame([x.model_dump() for x in q]).groupby("rm_id") if q else []:
            load.append(dict(week=str(wk), rm=rm, items=len(g), over_budget=int((~g.in_budget).sum())))
    load = pd.DataFrame(load)
    outs = []
    hidden = pd.read_parquet(config.dataset_dir(name) / "scenarios_hidden.parquet").set_index("customer_id")   # after diagnosis
    for inv in invs:
        if inv.alert.tier != "alert":
            continue
        o = outcome_after(ctx, inv.alert)
        outs.append(dict(verdict=inv.diagnosis.verdict.value, scenario=hidden.scenario[inv.alert.customer_id], status=o.status))
    o = pd.DataFrame(outs)
    res = {"label": config.SYNTHETIC_LABEL, "weekly_budget_per_rm": DEFAULT_WEEKLY_BUDGET,
           "rm_weeks_with_items": int(len(load)), "median_items_per_rm_week": float(load["items"].median()) if len(load) else 0,
           "max_items_per_rm_week": int(load["items"].max()) if len(load) else 0,
           "rm_weeks_over_budget": int((load.over_budget > 0).sum()) if len(load) else 0,
           "outcome_8w_after_alert_by_verdict": pd.crosstab(o.verdict, o.status).to_dict(orient="index"),
           "outcome_8w_after_alert_by_scenario": pd.crosstab(o.scenario, o.status).to_dict(orient="index")}
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    r = main(ap.parse_args().dataset)
    out = config.RESULTS / f"synthetic_workflow_{ap.parse_args().dataset}.json"
    out.write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
    print(json.dumps(r, indent=1, default=str))

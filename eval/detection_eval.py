"""Detection-stage evaluation on a SYNTHETIC dataset. The only module family allowed to read hidden
labels, and it does so only after all predictions are made.

Customer-level scoring over the test year (2024-07-07 .. 2025-06-28):
  positive = scenario expected to need attention (contraction, deterioration, ambiguous -> inconclusive)
  negative = no_alert scenarios (normal, seasonal, growth, sparse history, one-off shock, temporary disruption)
  TP = positive customer alerted on/after (scenario start - 14 days)
  FP = negative customer alerted at any time, or positive customer alerted only before its change began
  delay = weeks from scenario start to first valid alert

Usage: python -m eval.detection_eval dev [--methods lag52,greg,...]
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd

from washeej import config
from washeej.baselines import METHODS, FitConfig, build_context, predict, prepare
from washeej.detect import DetectConfig, detect, detect_tiered, dormancy_events

TEST_START, TEST_END = pd.Timestamp("2024-07-07"), pd.Timestamp("2025-06-28")


def load(name):
    d = config.dataset_dir(name)
    return dict(panel=pd.read_parquet(d / "clean" / "weekly_panel.parquet"),
                customers=pd.read_parquet(d / "customers.parquet"),
                holdings=pd.read_parquet(d / "product_holdings.parquet"),
                txns=pd.read_parquet(d / "clean" / "transactions.parquet", columns=["customer_id", "product_code", "value_date", "flow_type"]))


def run_methods(name, methods, fcfg=FitConfig(), dcfg=DetectConfig(), use_dormancy=True):
    data = load(name)
    p = prepare(data["panel"], data["customers"], fcfg)
    ctx = build_context(p, methods)
    weeks = pd.date_range(TEST_START, TEST_END, freq="7D")
    dorm = dormancy_events(data["txns"], data["holdings"], weeks, pd.Timestamp(fcfg.fit_end), dcfg) if use_dormancy else None
    out = {}
    for m in methods:
        t0 = time.time()
        pred = predict(p, m, fcfg, ctx)
        alerts = detect(pred, dcfg, dorm)
        out[m] = dict(pred=pred, alerts=alerts, secs=time.time() - t0)
    return out, dorm


def score(alerts, name) -> dict:
    hidden = pd.read_parquet(config.dataset_dir(name) / "scenarios_hidden.parquet")   # read AFTER prediction
    hidden["positive"] = hidden.expected_outcome.isin(["contraction", "deterioration", "inconclusive"])
    hidden["start"] = pd.to_datetime(hidden.start_date)
    a = pd.DataFrame([dict(customer_id=x.customer_id, as_of=pd.Timestamp(x.as_of), detector=x.detector,
                           event=bool(x.calendar_overlap)) for x in alerts]) if alerts else \
        pd.DataFrame(columns=["customer_id", "as_of", "detector", "event"])
    a = a.merge(hidden[["customer_id", "positive", "start", "scenario"]], on="customer_id")
    a["valid"] = a.positive & (a.as_of >= a.start - pd.Timedelta(days=14))
    first_valid = a[a.valid].groupby("customer_id").as_of.min()
    any_alert = a.groupby("customer_id").as_of.min()
    h = hidden.set_index("customer_id")
    h["alerted"] = h.index.isin(any_alert.index)
    h["tp"] = h.positive & h.index.isin(first_valid.index)
    h["delay_w"] = ((first_valid.reindex(h.index) - h.start).dt.days / 7)
    tp = int(h.tp.sum())
    fn = int((h.positive & ~h.tp).sum())
    fp_cust = int((~h.positive & h.alerted).sum())
    tn = int((~h.positive & ~h.alerted).sum())
    fp_alerts = a[~a.valid]
    res = dict(tp=tp, fn=fn, fp=fp_cust, tn=tn,
               precision=round(tp / max(tp + fp_cust, 1), 3), recall=round(tp / max(tp + fn, 1), 3),
               fpr=round(fp_cust / max(fp_cust + tn, 1), 3),
               median_delay_weeks=round(float(h.loc[h.tp, "delay_w"].median()), 1) if tp else None,
               false_alerts_in_hijri_window=int(fp_alerts.event.sum()),
               false_alerts_outside=int((~fp_alerts.event).sum()))
    res["alert_rate_by_scenario"] = h.groupby("scenario").alerted.mean().round(2).to_dict()
    res["recall_by_scenario"] = h[h.positive].groupby("scenario").tp.mean().round(2).to_dict()
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--no-dormancy", action="store_true")
    a = ap.parse_args()
    methods = a.methods.split(",")
    runs, dorm = run_methods(a.dataset, methods, use_dormancy=not a.no_dormancy)
    table = {m: score(r["alerts"], a.dataset) | {"n_alerts": len(r["alerts"]), "secs": round(r["secs"], 1)} for m, r in runs.items()}
    if {"pooled_hijri", "lag52"} <= set(runs):
        tiered = detect_tiered(runs["pooled_hijri"]["pred"], runs["lag52"]["pred"], DetectConfig(), dorm)
        table["washeej_tier_alert"] = score([x for x in tiered if x.tier == "alert"], a.dataset) | {"n_alerts": sum(x.tier == "alert" for x in tiered)}
        table["washeej_alert_or_watch"] = score(tiered, a.dataset) | {"n_alerts": len(tiered)}
    print(f"SYNTHETIC benchmark, dataset={a.dataset}, detection stage only")
    print(json.dumps(table, indent=1))

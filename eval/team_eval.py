"""Evaluation of the monthly WASHEEJ pipeline on team-schema datasets. SYNTHETIC DATA ONLY.

  python -m eval.team_eval team_v1 team_gen_dev team_gen_holdout

Order of work (no leakage): detection -> evidence -> diagnosis -> gate run on PUBLIC data first; only then
is hidden/truth_hidden.parquet joined. Nothing is trained, so there is no fit/score split inside a dataset;
separation comes from (a) walk-forward detection that only uses months before the predicted month, and
(b) independent datasets: team_gen_holdout is a different seed and different customers, scored once after the
design was frozen. team_v1 and team_gen_dev were looked at while designing (development sets).

Metrics
  customer level  early recall: share of decline customers (S01-S08) with a DETERIORATION verdict on an
                  alert dated no later than the onset month (and no later than onset + 3 months)
                  lead time: days from that alert to the onset month, and to the first visible change month
                  false alarms: non-decline customers (S10-S13) with an 'alert'-tier case or a deterioration /
                  contraction verdict; S09 judged on 'contraction, not deterioration'
  month level     precision / recall of an open deterioration case against decline_next_90d (team label)
  baselines       detection-only recall and false alarms for each single baseline (lag12 = same months last
                  year; level6 = own recent level; level6_sector = + sector peers), CLAUDE.md rule 7
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

from washeej import config
from washeej.agent import investigate
from washeej.context import PRIMARY, SECONDARY
from washeej.detect import breach_table
from washeej.schemas import Verdict
from washeej.team.context import LAG, TeamContext
from washeej.team.monthly import CORE_MEASURES, MONTHLY_DETECT

DECLINE = [f"S0{i}" for i in range(1, 9)]
NON_DECLINE = ["S10", "S11", "S12", "S13"]
KEY = {"S01": [("payroll_employees", -1)], "S02": [("own_transfer_out_other_banks", +1), ("avg_balance", -1)],
       "S03": [("card_sales", -1), ("active_pos_terminals", -1)], "S04": [("loan_outstanding", -1)],
       "S05": [("failed_txn_count", +1), ("inflow_amount", -1)], "S06": [("inflow_amount", -1)],
       "S07": [("digital_logins", -1), ("inflow_amount", -1)], "S08": [("payroll_employees", -1), ("own_transfer_out_other_banks", +1)],
       "S09": [("inflow_amount", -1), ("dpd_days", +1)]}


def first_visible_change(m: pd.DataFrame, scen: str, onset: pd.Timestamp) -> pd.Timestamp | None:
    """First month (from onset-8) where a scenario key metric moved past the threshold against the customer's
    median of months onset-12..onset-6, two months running. Falls: 15%; rises: doubling (counts and
    transfers are small and noisy). An evaluation definition, written down before scoring."""
    if scen not in KEY or pd.isna(onset):
        return None
    m = m.assign(card_sales=m.pos_volume + m.ecom_volume).set_index("month").sort_index()
    base = m[(m.index >= onset - pd.DateOffset(months=12)) & (m.index <= onset - pd.DateOffset(months=6))]
    months = m.index[(m.index >= onset - pd.DateOffset(months=8)) & (m.index <= onset + pd.DateOffset(months=2))]
    hits = pd.Series(False, index=months)
    for col, sign in KEY[scen]:
        b = base[col].median()
        x = m.loc[months, col]
        if sign < 0 and b > 0:
            hits |= x <= 0.85 * b
        elif sign > 0:
            hits |= x >= 2 * max(b, 1.0)
    two = hits & hits.shift(-1, fill_value=False)
    return two.idxmax() if two.any() else None


def run(name: str) -> dict:
    ctx = TeamContext.load(name)
    rows = []
    for a in ctx.alerts:
        inv = investigate(ctx, a, mode="template")
        rows.append(dict(alert_id=a.alert_id, customer_id=a.customer_id, as_of=pd.Timestamp(a.as_of), month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(),
                         tier=a.tier, trigger=a.trigger_measure, verdict=inv.report.verdict.value, dx_verdict=inv.diagnosis.verdict.value,
                         gate_passed=inv.gate.passed))
    al = pd.DataFrame(rows)
    # ---------------- ground truth joined only now -------------------------------------------------------
    hid = config.SYNTH / name / "hidden"
    truth = pd.read_parquet(hid / "truth_hidden.parquet")
    labels = pd.read_parquet(hid / "labels_hidden.parquet")
    truth["first_change"] = [first_visible_change(ctx.monthly[ctx.monthly.customer_id == r.customer_id], r.scenario_id, r.change_onset_month)
                             for r in truth.itertuples()]
    al = al.merge(truth[["customer_id", "scenario_id"]], on="customer_id")
    res = dict(dataset=name, label=config.SYNTHETIC_LABEL, customers=int(len(truth)), alerts=int(len(al)),
               gate_pass_rate=round(float(al.gate_passed.mean()), 3) if len(al) else None,
               scenario_counts=truth.scenario_id.value_counts().sort_index().to_dict())
    # ---------------- customer level -----------------------------------------------------------------------
    per = []
    for r in truth.itertuples():
        a = al[al.customer_id == r.customer_id].sort_values("as_of")
        det = a[a.verdict == "deterioration"]
        con = a[a.verdict == "contraction"]
        on = r.change_onset_month
        first_det = det.month.min() if len(det) else pd.NaT
        per.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, onset=on, first_change=r.first_change,
                        any_case=len(a) > 0, alert_tier=bool((a.tier == "alert").any()),
                        first_case=a.month.min() if len(a) else pd.NaT, first_det=first_det,
                        first_det_asof=det.as_of.min() if len(det) else pd.NaT, any_det=len(det) > 0, any_con=len(con) > 0,
                        flag_by_onset=bool(pd.notna(on) and len(a[(a.verdict != "seasonal") & (a.month <= on)])),
                        det_by_onset=bool(len(det) and pd.notna(on) and first_det <= on),
                        det_by_onset_3m=bool(len(det) and pd.notna(on) and first_det <= on + pd.DateOffset(months=3)),
                        verdicts="|".join(sorted(set(a.verdict)))))
    pc = pd.DataFrame(per)
    d = pc[pc.scenario.isin(DECLINE)]
    lead_onset = (d.onset + pd.offsets.MonthEnd(0) - d.first_det_asof).dt.days.where(d.det_by_onset)
    lead_change = (d.first_det_asof - (d.first_change + pd.offsets.MonthEnd(0))).dt.days.where(d.any_det & d.first_change.notna())
    res["decline_customers"] = int(len(d))
    res["early_recall_by_onset"] = round(float(d.det_by_onset.mean()), 3) if len(d) else None
    res["early_flag_by_onset"] = round(float(d.flag_by_onset.mean()), 3) if len(d) else None   # any open case (watch or alert, not seasonal) by onset
    res["recall_by_onset_plus_3m"] = round(float(d.det_by_onset_3m.mean()), 3) if len(d) else None
    res["median_days_before_onset_month_end"] = None if lead_onset.dropna().empty else float(lead_onset.median())
    res["median_days_after_first_visible_change"] = None if lead_change.dropna().empty else float(lead_change.median())
    res["recall_by_scenario"] = d.groupby("scenario").agg(n=("customer_id", "size"), flag_by_onset=("flag_by_onset", "mean"),
                                                         by_onset=("det_by_onset", "mean"), by_onset_3m=("det_by_onset_3m", "mean")).round(2).to_dict("index")
    pc["det_or_con"] = pc.any_det | pc.any_con
    nd = pc[pc.scenario.isin(NON_DECLINE)]
    res["non_decline_customers"] = int(len(nd))
    res["false_alarm_alert_tier"] = round(float(nd.alert_tier.mean()), 3) if len(nd) else None
    res["false_alarm_deterioration_or_contraction"] = round(float((nd.any_det | nd.any_con).mean()), 3) if len(nd) else None
    res["false_alarms_by_scenario"] = nd.groupby("scenario").agg(n=("customer_id", "size"), any_case=("any_case", "mean"),
                                                                alert_tier=("alert_tier", "mean"), det_or_con=("det_or_con", "mean")).round(2).to_dict("index")
    s9 = pc[pc.scenario == "S09"]
    res["distress_S09"] = dict(n=int(len(s9)), contraction=round(float(s9.any_con.mean()), 2) if len(s9) else None,
                               deterioration=round(float(s9.any_det.mean()), 2) if len(s9) else None)
    if "S14" in set(pc.scenario):
        s14 = pc[pc.scenario == "S14"]
        res["warning_then_recovery_S14"] = dict(n=int(len(s14)), warned=round(float(s14.any_det.mean()), 2))
    cust_pos = pc[pc.any_det]
    res["customer_precision_deterioration"] = round(float(cust_pos.scenario.isin(DECLINE + ["S14"]).mean()), 3) if len(cust_pos) else None
    res["alert_verdict_by_scenario"] = pd.crosstab(al.scenario_id, al.verdict).to_dict("index") if len(al) else {}
    # ---------------- month level vs the team label --------------------------------------------------------
    open_det = al[al.verdict == "deterioration"][["customer_id", "month"]]
    lab = labels[["customer_id", "as_of_month", "decline_next_90d", "scenario_id"]].copy()
    lab = lab[lab.scenario_id.isin(DECLINE + ["S09", "S10", "S11"])]   # team-catalogue scenarios only; S12-S14 reported separately
    lab["pred"] = False
    for r in open_det.itertuples():   # a deterioration case stays open for its month and the next 2 (one monthly window)
        m = (lab.customer_id == r.customer_id) & (lab.as_of_month >= r.month) & (lab.as_of_month <= r.month + pd.DateOffset(months=2))
        lab.loc[m, "pred"] = True
    tp = int((lab.pred & (lab.decline_next_90d == 1)).sum()); fp = int((lab.pred & (lab.decline_next_90d == 0)).sum())
    fn = int((~lab.pred & (lab.decline_next_90d == 1)).sum())
    res["month_level_vs_decline_next_90d"] = dict(tp=tp, fp=fp, fn=fn, precision=round(tp / max(tp + fp, 1), 3), recall=round(tp / max(tp + fn, 1), 3),
                                                  note="label months stop at onset for S01-S08, so cases opened after onset are not counted as FP here")
    # ---------------- detection-only baselines -------------------------------------------------------------
    base = {}
    for key, nm in ((LAG, "lag12 (same months last year)"), (SECONDARY, "level6 (own recent level, no calendar)"),
                    (PRIMARY, "level6_sector (+ sector peers, WASHEEJ primary)")):
        p = ctx.preds[key]
        bt = breach_table(p[p.measure.isin(CORE_MEASURES)], MONTHLY_DETECT)
        fires = bt[bt.fire].groupby("customer_id").week_start.min()
        x = truth.assign(first=truth.customer_id.map(fires))
        dd = x[x.scenario_id.isin(DECLINE)]
        nn = x[x.scenario_id.isin(NON_DECLINE)]
        base[nm] = dict(recall_by_onset=round(float((dd["first"] <= dd.change_onset_month).mean()), 3) if len(dd) else None,
                        recall_by_onset_3m=round(float((dd["first"] <= dd.change_onset_month + pd.DateOffset(months=3)).mean()), 3) if len(dd) else None,
                        false_alarm_customers=round(float(nn["first"].notna().mean()), 3) if len(nn) else None)
    res["detection_only_baselines"] = base
    # ---------------- missing data: the same pipeline trusting the reported zeros ---------------------------
    if ctx.coverage is not None and (ctx.coverage.status != "received").any():
        naive = TeamContext.load(name, ignore_coverage=True)
        gap_ids = set(truth[truth.scenario_id == "S13"].customer_id)
        gap_months = ctx.coverage[ctx.coverage.status != "received"].groupby("customer_id").month.min()
        def gap_alerts(c):
            return [a for a in c.alerts if a.customer_id in gap_ids and pd.Timestamp(a.as_of) >= gap_months.get(a.customer_id, pd.Timestamp.max)
                    and pd.Timestamp(a.as_of) <= gap_months.get(a.customer_id, pd.Timestamp.max) + pd.DateOffset(months=4)]
        n_aware = gap_alerts(ctx)
        n_naive = gap_alerts(naive)
        nv = [investigate(naive, a, mode="template").report.verdict.value for a in n_naive]
        res["missing_data_S13"] = dict(customers=len(gap_ids), cases_during_gap_with_coverage=len(n_aware),
                                       cases_during_gap_trusting_zeros=len(n_naive),
                                       verdicts_trusting_zeros=pd.Series(nv).value_counts().to_dict() if nv else {})
    out = config.RESULTS / "team"
    out.mkdir(parents=True, exist_ok=True)
    pc.to_csv(out / f"customers_{name}.csv", index=False)
    al.to_csv(out / f"alerts_{name}.csv", index=False)
    (out / f"team_eval_{name}.json").write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("datasets", nargs="+")
    for n in ap.parse_args().datasets:
        print(json.dumps(run(n), indent=1, default=str, ensure_ascii=False))

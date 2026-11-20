"""Phase 3 evaluation: does the concern layer make WASHEEJ smarter? SYNTHETIC DATA ONLY.

  python -m eval.phase3_eval team_v1 team_gen_dev [team_gen_holdout2] [--latency]

All detection, investigation and assessment run first on PUBLIC data; hidden truth is joined afterwards.
Compared with the Stage 2 results saved in analysis_results/team/team_eval_<dataset>.json.

Definitions (written before scoring)
  RM case  = concern in {monitor, early_warning, high_priority}   (enters the RM's list)
  warning  = concern in {early_warning, high_priority}            (asks for RM action)
  decline customers = S01-S08; non-decline = S10-S13; S09 distress judged on 'contraction-type warning, not a move';
  S14 (warning then recovery) reported separately.
  first visible change: eval.team_eval.first_visible_change (unchanged from Stage 2).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np
import pandas as pd

from eval.team_eval import DECLINE, NON_DECLINE, first_visible_change
from washeej import config
from washeej.agent import investigate
from washeej.team.concern import assess
from washeej.team.context import TeamContext

RM = {"monitor", "early_warning", "high_priority"}
WARN = {"early_warning", "high_priority"}
EXPECTED_EXPLANATION = {"S09": "financial_distress", "S10": "seasonal", "S12": "channel_migration", "S13": "incomplete_data",
                        **{s: "migration_to_other_provider" for s in DECLINE}, "S05": "operational_problem|migration_to_other_provider"}


def run(name: str, latency: bool = False) -> dict:
    t0 = time.perf_counter()
    ctx = TeamContext.load(name)
    t_detect = time.perf_counter() - t0
    rows, t_inv = [], []
    for a in ctx.alerts:
        t1 = time.perf_counter()
        inv = investigate(ctx, a, mode="template")
        s = assess(a, inv.diagnosis, inv.report)
        t_inv.append(time.perf_counter() - t1)
        rows.append(dict(alert_id=a.alert_id, customer_id=a.customer_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(),
                         as_of=pd.Timestamp(a.as_of), tier=a.tier, verdict=inv.report.verdict.value, concern=s.concern,
                         primary=s.primary_explanation, breadth=s.breadth, suppressed=s.suppressed, gate=inv.gate.passed,
                         questions_ok=s.questions_checked))
    al = pd.DataFrame(rows)
    # ------------------------------------------------ truth joined only now
    hid = config.SYNTH / name / "hidden"
    truth = pd.read_parquet(hid / "truth_hidden.parquet")
    truth["first_change"] = [first_visible_change(ctx.monthly[ctx.monthly.customer_id == r.customer_id], r.scenario_id, r.change_onset_month)
                             for r in truth.itertuples()]
    al = al.merge(truth[["customer_id", "scenario_id"]], on="customer_id")
    per = []
    for r in truth.itertuples():
        a = al[al.customer_id == r.customer_id].sort_values("as_of")
        on = r.change_onset_month
        w, c = a[a.concern.isin(WARN)], a[a.concern.isin(RM)]
        per.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, onset=on, first_change=r.first_change,
                        warn_by_onset=bool(len(w) and pd.notna(on) and w.month.min() <= on),
                        warn_by_onset_3m=bool(len(w) and pd.notna(on) and w.month.min() <= on + pd.DateOffset(months=3)),
                        rm_by_onset=bool(len(c) and pd.notna(on) and c.month.min() <= on),
                        first_warn_asof=w.as_of.min() if len(w) else pd.NaT, any_warn=len(w) > 0, any_rm=len(c) > 0,
                        any_case=len(a) > 0, n_suppressed=int(a.suppressed.sum()),
                        wrong_suppression=bool(pd.notna(on) and len(a[a.suppressed & (a.month >= on - pd.DateOffset(months=3))])),
                        contraction_warn=bool(len(a[a.concern.isin(WARN) & (a.verdict == "contraction")])),
                        deterioration_warn=bool(len(a[a.concern.isin(WARN) & (a.verdict == "deterioration")]))))
    pc = pd.DataFrame(per)
    d, nd = pc[pc.scenario.isin(DECLINE)], pc[pc.scenario.isin(NON_DECLINE)]
    lead_on = (d.onset + pd.offsets.MonthEnd(0) - d.first_warn_asof).dt.days.where(d.warn_by_onset)
    after_change = (d.first_warn_asof - (d.first_change + pd.offsets.MonthEnd(0))).dt.days.where(d.any_warn & d.first_change.notna())
    s9 = pc[pc.scenario == "S09"]
    rate = lambda x: round(float(x.mean()), 3) if len(x) else None
    res = dict(dataset=name, label=config.SYNTHETIC_LABEL, customers=int(len(truth)), cases=int(len(al)),
               concern_distribution=al.concern.value_counts().to_dict(),
               warning_by_onset=rate(d.warn_by_onset), warning_by_onset_3m=rate(d.warn_by_onset_3m), rm_case_by_onset=rate(d.rm_by_onset),
               median_days_before_onset_month_end=None if lead_on.dropna().empty else float(lead_on.median()),
               median_days_first_change_to_warning=None if after_change.dropna().empty else float(after_change.median()),
               non_decline_with_rm_case=rate(nd.any_rm), non_decline_with_warning=rate(nd.any_warn),
               customer_precision_warning=rate(pc[pc.any_warn].scenario.isin(DECLINE + ["S09", "S14"])),
               suppressed_cases=int(al.suppressed.sum()), decline_customers_with_suppression_near_onset=int(d.wrong_suppression.sum()),
               inconclusive_cases=int((al.concern == "inconclusive").sum()),
               distress_S09=dict(n=int(len(s9)), contraction_warning=rate(s9.contraction_warn), deterioration_warning=rate(s9.deterioration_warn)),
               gate_pass=rate(al.gate), explanation_check_pass=rate(al.questions_ok),
               by_scenario=pc.groupby("scenario").agg(n=("customer_id", "size"), warn_by_onset=("warn_by_onset", "mean"),
                                                     any_rm=("any_rm", "mean"), any_warn=("any_warn", "mean"),
                                                     suppressed=("n_suppressed", "sum")).round(2).to_dict("index"),
               concern_by_scenario=pd.crosstab(al.scenario_id, al.concern).to_dict("index"))
    # explanation accuracy: most common primary explanation on cases of each named scenario
    acc = {}
    for scn, exp in EXPECTED_EXPLANATION.items():
        x = al[al.scenario_id == scn]
        if len(x):
            acc[scn] = dict(cases=int(len(x)), expected=exp, share_matching=round(float(x.primary.isin(exp.split("|")).mean()), 2),
                            most_common=x.primary.value_counts().index[0])
    res["explanation_accuracy"] = acc
    res["timing"] = dict(detect_seconds=round(t_detect, 2), investigate_assess_median_ms=round(float(np.median(t_inv)) * 1000, 1) if t_inv else None)
    if latency:
        from washeej.live.engine import Engine
        e = Engine(name)
        days = []
        while not e.finished:
            t1 = time.perf_counter()
            e.step_day()
            days.append(time.perf_counter() - t1)
        days = np.array(days)
        res["timing"].update(engine_days=int(len(days)), engine_total_seconds=round(float(days.sum()), 1),
                             engine_day_p50_ms=round(float(np.percentile(days, 50)) * 1000, 1),
                             engine_snapshot_day_p95_ms=round(float(np.percentile(days, 95)) * 1000, 1),
                             engine_max_ms=round(float(days.max()) * 1000, 1))
    s2 = config.RESULTS / "team" / f"team_eval_{name}.json"
    if s2.exists():
        r2 = json.loads(s2.read_text(encoding="utf-8"))
        res["stage2_for_comparison"] = {k: r2.get(k) for k in ("early_recall_by_onset", "recall_by_onset_plus_3m", "early_flag_by_onset",
                                                               "false_alarm_alert_tier", "false_alarm_deterioration_or_contraction",
                                                               "median_days_after_first_visible_change")}
    out = config.RESULTS / "phase3"
    out.mkdir(parents=True, exist_ok=True)
    al.to_csv(out / f"cases_{name}.csv", index=False)
    pc.to_csv(out / f"customers_{name}.csv", index=False)
    (out / f"phase3_eval_{name}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("datasets", nargs="+")
    ap.add_argument("--latency", action="store_true")
    a = ap.parse_args()
    for n in a.datasets:
        print(json.dumps(run(n, a.latency), indent=1, default=str))

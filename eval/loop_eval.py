"""Detection loop evaluation: preregistered cumulative-window metrics. SYNTHETIC DATA ONLY.

  python -m eval.loop_eval run --datasets team_v2x_dev1 team_v2x_dev2 --tag base_dev --groups v2
  python -m eval.loop_eval run --datasets team_bench_s1001 ... --tag base_phaseA --groups v1

Definitions (fixed in deliverables/detection_loop/00_Protocol.md before any result on the loop's datasets)
  Data are MONTHLY snapshots; a warning dated for data month m is available at the end of month m.
  Valid detection window for a declining customer: data months onset-6 .. onset+2 (a flag before onset-6 is noise
  on that customer, counted as `too_early`, never as a prediction).
  pre90   a valid warning in data months onset-3 .. onset-1        the predictive metric (fixed 90-day horizon)
  pre6    a valid warning in onset-6 .. onset-1                    wider predictive window
  w30     ... through the ONSET month        (within about 30 days of onset)
  w60     ... through onset+1                (within about 60 days)
  w90     ... through onset+2                (within about 90 days)
  legacy_3m  ... through onset+3             the Phase A "by onset +3 months" window, for reconciliation only
  All windows are cumulative: a warning before onset also counts in w30, w60 and w90.
  False alarm (healthy customers): any warning at any time in 24 months. Precision: measured on the set, and estimated at
  an ASSUMED 5% declining share from recall(w90) and the false-alarm rate (the assumption is hypothetical, not an STC figure).
Systems: WASHEEJ warning (early_warning|high_priority), WASHEEJ any RM case (monitor and above), WASHEEJ high priority only,
the simple RM rules and the detector-only baselines of eval/benchmark.py, on identical data and windows.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from eval import benchmark as B
from washeej import config

WINDOW_BEFORE, HORIZON = 6, 3
PREVALENCE = 0.05
OUT = config.RESULTS / "detection_loop"
GROUPS = {
    "v1": dict(decline=[f"S0{i}" for i in range(1, 9)], healthy=["S10", "S11", "S12", "S13"], other=["S09", "S14"]),
    "v2": dict(decline=["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"],
               healthy=["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 16)], other=["S09", "S14"]),
    # stress data (early-detection experiments E1/E2): L16 a healthy contraction joins the healthy group; L17 a payroll split
    # across banks is a partial move whose label is a judgement, so it is reported apart (protocol 00_Protocol.md)
    "v2s": dict(decline=["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"],
                healthy=["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 17)], other=["S09", "S14", "L17"]),
}


def _mi(m, base) -> int:
    return (m.year - base.year) * 12 + m.month - base.month


def precision_at_prevalence(recall: float, fpr: float, prevalence: float = PREVALENCE):
    num = recall * prevalence
    den = num + fpr * (1 - prevalence)
    return None if den == 0 else num / den


def windows(fire_months, onset) -> dict:
    """Cumulative detection windows for one declining customer. Months are first-of-month Timestamps."""
    k = [_mi(m, onset) for m in fire_months]                 # months relative to onset (negative = before)
    valid = sorted(x for x in k if x >= -WINDOW_BEFORE)
    first = valid[0] if valid else None
    return dict(
        pre90=any(-HORIZON <= x <= -1 for x in valid), pre6=any(-WINDOW_BEFORE <= x <= -1 for x in valid),
        w30=any(x <= 0 for x in valid), w60=any(x <= 1 for x in valid), w90=any(x <= 2 for x in valid), legacy_3m=any(x <= 3 for x in valid),
        too_early=any(x < -WINDOW_BEFORE for x in k), first_valid=None if first is None else onset + pd.DateOffset(months=first),
        lead_months=float(-first) if first is not None else np.nan)


def _ci(k: int, n: int) -> dict:
    lo, hi = B.wilson(int(k), int(n))
    return dict(k=int(k), n=int(n), rate=round(k / n, 4) if n else None, ci95=[lo, hi])


def summarise_system(fires: pd.DataFrame, truth: pd.DataFrame, decline, healthy, other=("S09", "S14"), fvc: dict | None = None) -> dict:
    by = fires.groupby("customer_id").month.apply(list).to_dict()
    dec = truth[truth.scenario_id.isin(decline)]
    rows = []
    for r in dec.itertuples():
        w = windows(by.get(r.customer_id, []), r.change_onset_month)
        rows.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, **w))
    d = pd.DataFrame(rows, columns=["customer_id", "scenario", "pre90", "pre6", "w30", "w60", "w90", "legacy_3m", "too_early", "first_valid", "lead_months"])
    hl = truth[truth.scenario_id.isin(healthy)]
    fa = hl.customer_id.isin(by)
    flagged = set(by)
    flagged_decline = len(flagged & set(dec.customer_id))
    flagged_other = len(flagged & set(truth[truth.scenario_id.isin(other)].customer_id))
    recall = {k: _ci(d[k].sum(), len(d)) for k in ("pre90", "pre6", "w30", "w60", "w90", "legacy_3m")}
    fpr = _ci(fa.sum(), len(hl))
    first = d.dropna(subset=["lead_months"])
    timing = dict(
        detected_before_onset=int((first.lead_months > 0).sum()), detected_at_onset=int((first.lead_months == 0).sum()),
        detected_after_onset=int((first.lead_months < 0).sum()), not_detected_in_window=int(len(d) - len(first)),
        late_after_90_days_or_never=int(len(d) - d.w90.sum()),
        median_lead_months_when_before=float(first[first.lead_months > 0].lead_months.median()) if (first.lead_months > 0).any() else None,
        lead_distribution={str(int(k)): int(v) for k, v in first.lead_months.value_counts().sort_index(ascending=False).items()},
        decline_customers_with_a_too_early_flag=int(d.too_early.sum()))
    if fvc:
        lag = [_mi(r.first_valid, fvc[r.customer_id]) for r in d.itertuples() if r.customer_id in fvc and fvc[r.customer_id] is not None and pd.notna(r.first_valid)]
        timing["median_months_first_visible_change_to_first_warning"] = float(np.median(lag)) if lag else None
        timing["first_warning_not_after_first_visible_change"] = int(sum(x <= 0 for x in lag)) if lag else 0
    by_sc = {s: {k: round(float(g[k].mean()), 3) for k in ("pre90", "w30", "w60", "w90")} | {"n": int(len(g))} for s, g in d.groupby("scenario")}
    fa_sc = {s: _ci(g.customer_id.isin(by).sum(), len(g)) for s, g in hl.groupby("scenario_id")}
    prec_est = precision_at_prevalence(recall["w90"]["rate"] or 0.0, fpr["rate"] or 0.0)
    return dict(recall=recall, false_alarm=fpr, false_alarm_by_scenario=fa_sc, by_scenario=by_sc, timing=timing,
                flagged_customers=len(flagged), flagged_decline=flagged_decline, flagged_distress_or_recovery=flagged_other,
                precision_empirical=_ci(flagged_decline, len(flagged)),
                precision_empirical_with_distress=_ci(flagged_decline + flagged_other, len(flagged)),
                precision_estimated_at_5pct=None if prec_est is None else round(prec_est, 4))


def extra_flags(cases: pd.DataFrame) -> dict:
    return {"WASHEEJ high priority": B._wflags(cases, {"high_priority"})}


def run(datasets: list[str], tag: str, groups: str) -> dict:
    g = GROUPS[groups]
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    for name in datasets:
        r = B.score_dataset(name)
        flags = dict(r["flags"]) | extra_flags(r["cases"])
        parts.append((name, r, flags))
        print(f"  scored {name}: {len(r['cases'])} cases, {r['seconds']} s", flush=True)
    systems = list(parts[0][2])
    pre = lambda n, df: df.assign(customer_id=n + ":" + df.customer_id.astype(str))
    truth = pd.concat([pre(n, r["truth"]) for n, r, _ in parts], ignore_index=True)
    fvc = {f"{n}:{k}": v for n, r, _ in parts for k, v in r["first_visible_change"].items()}
    res = dict(label=config.SYNTHETIC_LABEL, datasets=datasets, groups=groups, customers=int(len(truth)),
               decline=int(truth.scenario_id.isin(g["decline"]).sum()), healthy=int(truth.scenario_id.isin(g["healthy"]).sum()),
               other=int(truth.scenario_id.isin(g["other"]).sum()), systems={}, per_dataset={})
    for s in systems:
        fires = pd.concat([pre(n, fl[s]) for n, _, fl in parts], ignore_index=True)
        res["systems"][s] = summarise_system(fires, truth, g["decline"], g["healthy"], g["other"], fvc)
        for n, r, fl in parts:
            res["per_dataset"].setdefault(s, {})[n] = {k: v for k, v in summarise_system(fl[s], r["truth"], g["decline"], g["healthy"], g["other"]).items()
                                                      if k in ("recall", "false_alarm", "precision_empirical")}
    (OUT / f"loop_{tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return res


def brief(res: dict) -> str:
    out = []
    for s in ("WASHEEJ warning", "WASHEEJ any RM case", "WASHEEJ high priority", "RM rule: money in -20%", "RM rules combined (any of the four)", "Detector only: level6"):
        v = res["systems"].get(s)
        if not v:
            continue
        r = v["recall"]
        out.append(f"{s[:38]:38s} pre90 {r['pre90']['rate']:.3f} w30 {r['w30']['rate']:.3f} w60 {r['w60']['rate']:.3f} w90 {r['w90']['rate']:.3f} | "
                   f"FA {v['false_alarm']['rate']:.4f} {v['false_alarm']['ci95']} | prec {v['precision_empirical']['rate']:.3f} est5% {v['precision_estimated_at_5pct']} | flagged {v['flagged_customers']}")
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--groups", choices=sorted(GROUPS), default="v2")
    a = ap.parse_args()
    print(brief(run(a.datasets, a.tag, a.groups)))

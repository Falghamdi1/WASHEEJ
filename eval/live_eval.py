"""Score a finished live-lab replay against the dataset's answer key. SYNTHETIC DATA ONLY.

The lab (washeej/live/lab.py) never opens hidden/. This module does, and only after the replay: it takes the cases the
lab produced and joins hidden/truth_hidden.parquet afterwards. Results are written to
data/processed/analysis_results/live_lab/<run_id>.json (a new folder: no earlier result is overwritten).

Definitions (fixed before scoring, the same idea as eval/phase3_eval.py, generalised to any generator):
  decline customer     truth `positives` > 0 (the generator marked at least one month as "declines within 90 days")
  healthy customer     positives == 0
  RM case              concern in {monitor, early_warning, high_priority}
  warning              concern in {early_warning, high_priority}
  warned in time       first warning in a month no later than 3 months after the change-onset month
"""
from __future__ import annotations

import json

import pandas as pd

from washeej import config

RM = {"monitor", "early_warning", "high_priority"}
WARN = {"early_warning", "high_priority"}


def evaluate(engine, save: bool = True) -> dict:
    name = engine.dataset
    truth_path = config.SYNTH / name / "hidden" / "truth_hidden.parquet"
    base = dict(dataset=name, run_id=engine.run_id, label=config.SYNTHETIC_LABEL, finished=bool(engine.finished),
                replay=dict(start=str(engine.start.date()), end=str(engine.end.date()), records=engine.stats["records_processed"]))
    if not truth_path.exists():
        return dict(base, answer_key=False, note="This dataset has no answer key (for example an imported file): nothing to score.")
    rows = [dict(customer_id=c.customer_id, month=pd.Timestamp(c.data_month).to_period("M").to_timestamp(), concern=c.concern,
                 verdict=c.verdict, status=c.status) for c in engine.cases.values()]
    al = pd.DataFrame(rows, columns=["customer_id", "month", "concern", "verdict", "status"])
    truth = pd.read_parquet(truth_path)                               # joined only now, after every prediction
    truth = truth[truth.customer_id.isin(set(engine.source["customers"].customer_id))]
    truth["decline"] = truth.positives.fillna(0) > 0
    per = []
    for r in truth.itertuples():
        a = al[al.customer_id == r.customer_id]
        w, c = a[a.concern.isin(WARN)], a[a.concern.isin(RM)]
        on = pd.Timestamp(r.change_onset_month) if pd.notna(r.change_onset_month) else None
        per.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, decline=bool(r.decline), any_case=len(a) > 0,
                        any_rm=len(c) > 0, any_warn=len(w) > 0,
                        warned_in_time=bool(len(w) and on is not None and w.month.min() <= on + pd.DateOffset(months=3)),
                        inconclusive=int((a.concern == "inconclusive").sum())))
    pc = pd.DataFrame(per)
    d, h = pc[pc.decline], pc[~pc.decline]
    rate = lambda x: None if len(x) == 0 else round(float(x.mean()), 3)
    warned = pc[pc.any_warn]
    res = dict(base, answer_key=True, customers=int(len(pc)), decline_customers=int(len(d)), healthy_customers=int(len(h)),
               cases=int(len(al)), concern_distribution={k: int(v) for k, v in al.concern.value_counts().items()},
               decline_warned_in_time=rate(d.warned_in_time), decline_any_warning=rate(d.any_warn), decline_any_rm_case=rate(d.any_rm),
               healthy_with_rm_case=rate(h.any_rm), healthy_with_warning=rate(h.any_warn),
               warning_precision=rate(warned.decline) if len(warned) else None, inconclusive_cases=int((al.concern == "inconclusive").sum()),
               by_scenario={k: dict(n=int(len(g)), decline=bool(g.decline.iloc[0]), any_rm=rate(g.any_rm), any_warn=rate(g.any_warn))
                            for k, g in pc.groupby("scenario")},
               definitions=__doc__.split("Definitions", 1)[1].strip())
    if not engine.finished:
        res["note"] = "Replay not finished: these figures cover the months processed so far only."
    if save:
        out = config.RESULTS / "live_lab"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{engine.run_id}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return res

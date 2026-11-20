"""Scenario Lab: expected scenario vs what WASHEEJ concluded. EVALUATION ONLY. SYNTHETIC DATA.

The engine runs first, on public data only, exactly as in Live Monitoring. Only then is the hidden answer
key joined here, for comparison. Nothing computed here is fed back to the engine or the agent.
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from washeej import config
from washeej.team.fieldmap import SCENARIOS

EXPECTED = {**{f"S0{i}": "warning (early warning or high priority) by the onset month" for i in range(1, 9)},
            "S09": "contraction-type warning (financial distress), never a move",
            "S10": "no RM case (contextual change or nothing)", "S11": "no RM case", "S12": "no RM case (channel migration named)",
            "S13": "no RM case during the gap (incomplete data)", "S14": "warning, then recovery measured"}
WARN = {"early_warning", "high_priority"}
RM = WARN | {"monitor"}


@lru_cache(maxsize=4)
def _run(dataset: str):
    from washeej.live.engine import Engine
    e = Engine(dataset)
    e.run_until()
    return e


def lab_report(dataset: str, scenario: str | None = None) -> dict:
    """Cached on disk per dataset (the full engine run takes about 40 s); filtered by scenario on read."""
    import json
    cache = config.RESULTS / "phase3" / f"lab_{dataset}.json"
    if cache.exists():
        full = json.loads(cache.read_text(encoding="utf-8"))
    else:
        full = _compute(dataset)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(full, default=str), encoding="utf-8")
    if not scenario:
        return full
    out = dict(full)
    out["customers"] = [r for r in full["customers"] if r["scenario"] == scenario]
    out["summary"] = [r for r in full["summary"] if r["scenario"] == scenario]
    return out


def _compute(dataset: str, scenario: str | None = None) -> dict:
    e = _run(dataset)
    truth = pd.read_parquet(config.SYNTH / dataset / "hidden" / "truth_hidden.parquet")
    cases = pd.DataFrame([dict(case_id=c.case_id, customer_id=c.customer_id, month=c.data_month, concern=c.concern, verdict=c.verdict,
                               status=c.status, primary=e.assessments[c.case_id].primary_explanation, opened_on=c.opened_on)
                          for c in e.cases.values()])
    rows = []
    for t in truth.itertuples():
        if scenario and t.scenario_id != scenario:
            continue
        cs = cases[cases.customer_id == t.customer_id].sort_values("month") if len(cases) else cases
        warn = cs[cs.concern.isin(WARN)] if len(cs) else cs
        rmc = cs[cs.concern.isin(RM)] if len(cs) else cs
        on = t.change_onset_month
        first_w = pd.Timestamp(warn.month.min()) if len(warn) else None
        if t.scenario_id in [f"S0{i}" for i in range(1, 9)]:
            met = bool(first_w is not None and pd.notna(on) and first_w <= on + pd.offsets.MonthEnd(0))
        elif t.scenario_id == "S09":
            met = bool(len(warn[warn.verdict == "contraction"])) and not bool(len(warn[warn.verdict == "deterioration"]))
        elif t.scenario_id in ("S10", "S11", "S12", "S13"):
            met = len(rmc) == 0
        else:
            met = len(warn) > 0
        rows.append(dict(customer_id=t.customer_id, scenario=t.scenario_id, scenario_name=SCENARIOS.get(t.scenario_id, ("?",))[0],
                         expected=EXPECTED.get(t.scenario_id, ""), onset=None if pd.isna(on) else str(on.date()),
                         cases=cs[["case_id", "month", "concern", "verdict", "primary", "status"]].to_dict("records") if len(cs) else [],
                         first_warning=None if first_w is None else str(first_w.date()),
                         days_before_onset=None if first_w is None or pd.isna(on) else int(((on + pd.offsets.MonthEnd(0)) - first_w).days),
                         met_expectation=met))
    df = pd.DataFrame(rows)
    summary = (df.groupby(["scenario", "scenario_name", "expected"]).agg(customers=("customer_id", "size"), met=("met_expectation", "mean"))
               .round(2).reset_index().to_dict("records")) if len(df) else []
    return dict(dataset=dataset, label=config.SYNTHETIC_LABEL, note="Evaluation only: the answer key is joined after the engine run "
                "and never reaches the engine or the agent.", summary=summary, customers=rows,
                scenarios=sorted(truth.scenario_id.unique().tolist()))

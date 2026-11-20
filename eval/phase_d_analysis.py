"""Phase D error analysis on DEVELOPMENT data only. SYNTHETIC DATA.

  python -m eval.phase_d_analysis team_v2_dev team_v2_dev_high

For every case: the trigger, the signal families behind it, the rule that set the level, the verdict, and the
leading named explanation. Hidden truth is joined only afterwards. The holdout datasets (team_v2_h3*) are refused.
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from eval import benchmark as B
from eval import benchmark_v2 as B2
from washeej import config
from washeej.agent import investigate
from washeej.team.concern import assess
from washeej.team.context import TeamContext

DEV_ONLY = ("team_v2_dev", "team_v2_dev_high")
OUT = config.RESULTS / "phase_d"


def case_table(name: str) -> pd.DataFrame:
    if name not in DEV_ONLY:
        raise SystemExit(f"{name} is not a development dataset; Phase D analysis may only read {DEV_ONLY}")
    ctx = TeamContext.load(name)
    rows = []
    for a in ctx.alerts:
        inv = investigate(ctx, a, mode="template")
        s = assess(a, inv.diagnosis, inv.report)
        ex = {e.name: e.score for e in s.explanations}
        rows.append(dict(dataset=name, customer_id=a.customer_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(), tier=a.tier,
                         trigger=a.trigger_measure, corroborated_by=",".join(a.corroborated_by), verdict=inv.diagnosis.verdict.value,
                         confidence=inv.diagnosis.confidence, concern=s.concern, rule=s.rule[:3], breadth=s.breadth,
                         families=",".join(s.families), primary=s.primary_explanation, move=ex.get("migration_to_other_provider", 0.0),
                         contraction=ex.get("business_contraction", 0.0), operational=ex.get("operational_problem", 0.0)))
    cases = pd.DataFrame(rows)
    truth = pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    extra = pd.read_parquet(config.SYNTH / name / "hidden" / "v2_extra_hidden.parquet")[["customer_id", "group", "strength", "strength_value"]]
    return cases.merge(truth, on="customer_id").merge(extra, on="customer_id")


def main(names: list[str]) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    cases = pd.concat([case_table(n) for n in names], ignore_index=True)
    cases.to_csv(OUT / "dev_case_table.csv", index=False)
    warn = cases[cases.concern.isin(B.WARN)]
    nd = B2.NON_DECLINE
    fw = warn[warn.scenario_id.isin(nd)]
    res = dict(label=config.SYNTHETIC_LABEL, datasets=names, cases=int(len(cases)))
    res["false_warnings"] = dict(
        n=int(len(fw)), customers=int(fw.customer_id.nunique()),
        by_scenario=fw.groupby("scenario_id").customer_id.nunique().sort_values(ascending=False).to_dict(),
        by_rule=fw.rule.value_counts().to_dict(), by_trigger=fw.trigger.value_counts().to_dict(),
        by_families=fw.families.value_counts().head(12).to_dict(), by_primary=fw.primary.value_counts().to_dict(),
        by_verdict_confidence=(fw.verdict + "/" + fw.confidence).value_counts().to_dict(), by_tier=fw.tier.value_counts().to_dict(),
        L05_families=fw[fw.scenario_id == "L05"].families.value_counts().head(8).to_dict(),
        S11_families=fw[fw.scenario_id == "S11"].families.value_counts().head(8).to_dict(),
        S11_trigger=fw[fw.scenario_id == "S11"].trigger.value_counts().to_dict())
    # best case per declining customer, and what the missed ones looked like
    dec = cases[cases.scenario_id.isin(B2.DECLINE)].copy()
    dec["onset"] = pd.to_datetime(dec.change_onset_month)
    dec["rel"] = (dec.month.dt.to_period("M") - dec.onset.dt.to_period("M")).map(lambda x: x.n)
    win = dec[dec.rel.between(-B.WINDOW_BEFORE, 0)]
    rank = {lv: i for i, lv in enumerate(["normal", "contextual_change", "inconclusive", "monitor", "early_warning", "high_priority"])}
    best = win.assign(r=win.concern.map(rank)).sort_values("r").groupby("customer_id").tail(1)
    res["declining_best_level_by_onset"] = best.groupby("scenario_id").concern.value_counts().unstack(fill_value=0).to_dict("index")
    miss = win[~win.customer_id.isin(set(win[win.concern.isin(B.WARN)].customer_id))]
    res["missed_by_onset_at_monitor"] = dict(
        by_rule=miss[miss.concern == "monitor"].rule.value_counts().to_dict(),
        by_breadth=miss[miss.concern == "monitor"].breadth.value_counts().to_dict(),
        by_verdict=miss.verdict.value_counts().to_dict(), by_primary=miss.primary.value_counts().to_dict(),
        by_trigger=miss.trigger.value_counts().to_dict())
    (OUT / "dev_error_analysis.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(main(sys.argv[1:] or list(DEV_ONLY)), indent=1, ensure_ascii=False, default=str))

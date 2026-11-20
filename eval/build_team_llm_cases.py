"""Build the frozen local-LLM case set on the TEAM dataset (SYNTHETIC): eval/cases/llm_cases_team_v1.json.

The first LLM evaluation (llm_cases_v1.json) used the older weekly ledger. This set uses the monthly
team-schema data the product actually runs on, from team_gen_holdout2 (frozen; never used to tune a
prompt or a model). Cases are picked deterministically by concern level, in alert order:
  high_priority 3, early_warning 3, monitor 4, inconclusive 3, contextual_change 2 (non-seasonal verdict)
plus Arabic-output variants of the first high-priority, monitor and inconclusive case (18 in total).
Seasonal verdicts are excluded because they close before the LLM is called (seasonal pre-check).
Every model receives byte-identical inputs. Hidden scenario labels are stored under `eval_only` only.

Usage: python -m eval.build_team_llm_cases
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from eval.build_llm_cases import key_tools
from washeej import config
from washeej.agent import investigate
from washeej.schemas import Verdict
from washeej.team.concern import assess
from washeej.team.context import TeamContext

DATASET = "team_gen_holdout2"
OUT = Path(__file__).parent / "cases" / "llm_cases_team_v1.json"
QUOTA = {"high_priority": 3, "early_warning": 3, "monitor": 4, "inconclusive": 3, "contextual_change": 2}
ARABIC_FROM = ("high_priority", "monitor", "inconclusive")


def main():
    ctx = TeamContext.load(DATASET)
    truth = pd.read_parquet(config.SYNTH / DATASET / "hidden" / "truth_hidden.parquet").set_index("customer_id")   # eval only
    got = {k: 0 for k in QUOTA}
    used, cases = set(), []
    for a in ctx.alerts:
        if a.customer_id in used:
            continue
        inv = investigate(ctx, a, mode="template")
        dx = inv.diagnosis
        if dx.verdict == Verdict.SEASONAL:
            continue
        lvl = assess(a, dx, inv.report).concern
        if got.get(lvl, 99) >= QUOTA.get(lvl, 0):
            continue
        got[lvl] += 1
        used.add(a.customer_id)
        cust = ctx.customer(a.customer_id)
        cases.append(dict(case_id=f"T{len(cases) + 1:02d}", language="en", source=DATASET, concern=lvl,
                          sector=str(cust.sector), size_band=str(cust.size_band), grain="month",
                          tool_descriptions=ctx.tool_descriptions,
                          alert=a.model_dump(mode="json"), diagnosis=dx.model_dump(mode="json"), key_tools=key_tools(dx),
                          eval_only=dict(scenario=truth.scenario_id[a.customer_id], expected=truth.expected_verdict[a.customer_id])))
        if all(got[k] >= v for k, v in QUOTA.items()):
            break
    for lvl in ARABIC_FROM:
        base = next(c for c in cases if c["concern"] == lvl)
        cases.append(dict(base, case_id=f"TA{len(cases) + 1:02d}", language="ar"))
    OUT.write_text(json.dumps(dict(version=1, dataset=DATASET, label=config.SYNTHETIC_LABEL, cases=cases), indent=1, ensure_ascii=False),
                   encoding="utf-8")
    print(f"wrote {len(cases)} cases to {OUT}; by level {got}")
    for c in cases:
        print(c["case_id"], c["language"], c["concern"], c["eval_only"]["scenario"], c["diagnosis"]["verdict"], c["key_tools"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

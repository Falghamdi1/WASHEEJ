"""Build the frozen WASHEEJ local-LLM evaluation case set (SYNTHETIC).

Every candidate model receives byte-identical inputs: the alert, the deterministic diagnosis and all
evidence items are serialised once into eval/cases/llm_cases_v1.json. `key_tools` (the tools whose
evidence matters most for the case) is derived from the deterministic evidence, not from any model.
The hidden scenario label is stored under `eval_only` and is never shown to a model.

Usage: python -m eval.build_llm_cases
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.context import DataContext
from washeej.diagnose import diagnose
from washeej.schemas import Verdict
from washeej.tools import run_all

OUT = Path(__file__).parent / "cases" / "llm_cases_v1.json"

# (scenario, wanted deterministic verdict or None, how many) picked from the dev set's corroborated alerts
WANT = [("contraction", "contraction", 2), ("migration_gradual", "deterioration", 1), ("migration_abrupt", "deterioration", 1),
        ("migration_partial", "deterioration", 1), ("product_decline", "deterioration", 2), ("contraction", "inconclusive", 1),
        ("product_decline", "inconclusive", 1), ("ambiguous_mixed", "deterioration", 1), ("ambiguous_mixed", "inconclusive", 1),
        ("none", None, 1)]
ARABIC_VARIANTS = 3


def key_tools(dx) -> list[str]:
    """Tools with an available item of strength >= 0.4 for the verdict or the runner-up hypothesis."""
    ranked = [h.name for h in sorted(dx.hypotheses, key=lambda h: h.score, reverse=True)]
    focus = {dx.verdict.value} if dx.verdict != Verdict.INCONCLUSIVE else set(ranked[:2])
    focus |= {ranked[1]}
    return sorted({e.tool for e in dx.evidence if e.available and e.strength >= 0.4 and e.hypothesis in focus})


def main():
    ctx = DataContext.load("dev")
    hidden = pd.read_parquet(config.dataset_dir("dev") / "scenarios_hidden.parquet").set_index("customer_id")   # eval only
    seen, cases = set(), []
    pool = []
    for a in ctx.alerts:
        if a.tier != "alert" or a.customer_id in seen:
            continue
        seen.add(a.customer_id)
        pool.append(a)
    used = set()
    for scen, verdict, n in WANT:
        k = 0
        for a in pool:
            if k >= n or a.customer_id in used or hidden.scenario[a.customer_id] != scen:
                continue
            ev = run_all(ctx, a)
            dx = diagnose(a, ev)
            if dx.verdict == Verdict.SEASONAL or (verdict and dx.verdict.value != verdict):
                continue
            cust = ctx.customer(a.customer_id)
            cases.append(dict(case_id=f"D{len(cases) + 1:02d}", language="en", source="dev",
                              sector=str(cust.sector), size_band=str(cust.size_band),
                              alert=a.model_dump(mode="json"), diagnosis=dx.model_dump(mode="json"),
                              key_tools=key_tools(dx),
                              eval_only=dict(scenario=hidden.scenario[a.customer_id], expected=hidden.expected_outcome[a.customer_id])))
            used.add(a.customer_id)
            k += 1
    # hand-written fixtures (same as tests/test_diagnosis_gate.py)
    from tests.test_diagnosis_gate import B_CONTRACTION, C_DETERIORATION, MIXED, _alert
    for name, evs, exp in (("fixture_B_contraction", B_CONTRACTION, "contraction"), ("fixture_C_deterioration", C_DETERIORATION, "deterioration"),
                           ("fixture_mixed_insufficient", MIXED, "inconclusive")):
        a = _alert()
        dx = diagnose(a, evs)
        cases.append(dict(case_id=f"F{len(cases) + 1:02d}", language="en", source=name, sector="logistics", size_band="M",
                          alert=a.model_dump(mode="json"), diagnosis=dx.model_dump(mode="json"), key_tools=key_tools(dx),
                          eval_only=dict(scenario=name, expected=exp)))
    # Arabic variants of the first contraction, deterioration and inconclusive dev cases
    for v in ("contraction", "deterioration", "inconclusive"):
        base = next(c for c in cases if c["source"] == "dev" and c["diagnosis"]["verdict"] == v)
        cases.append(dict(base, case_id=f"A{len(cases) + 1:02d}", language="ar"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(version=1, label=config.SYNTHETIC_LABEL, cases=cases), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(cases)} cases to {OUT}")
    for c in cases:
        print(c["case_id"], c["language"], c["eval_only"]["scenario"], c["diagnosis"]["verdict"], c["key_tools"])


if __name__ == "__main__":
    main()

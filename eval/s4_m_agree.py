"""Program Stage 4 Part M: does the built rule C give the simulated rule C's verdicts? SYNTHETIC DATA ONLY.

  python -m eval.s4_m_agree        # after `WASHEEJ_AGENT_S4=M python -m eval.p8b_audit`

Compares, for every (source, mode, alert) of the doc 31 simulation, the verdict the audit recorded with Part M against
candidate("C_worst_case", row). The simulation ran with F1 (Phase 8 switch D), so card-sales alerts are reported apart.
No hidden label is read.
"""
from __future__ import annotations

import json
import sys
from collections import Counter

import pandas as pd

from eval import p8_agent as P
from eval import p8b_rule_sim as R
from washeej import config


def main() -> None:
    audit = json.loads((P.OUT / "p8b_audit_S4M.json").read_text(encoding="utf-8"))
    part = P.OUT / "p8b_audit_S4M_part.json"                     # a source rerun after a fix replaces its earlier rows
    results = audit["results"]
    if part.exists():
        redo = json.loads(part.read_text(encoding="utf-8"))["results"]
        keys = {(r["source"], r["mode"]) for r in redo}
        results = [r for r in results if (r["source"], r["mode"]) not in keys] + redo
    built = {(r["source"], r["mode"], a): v for r in results for a, v in r["verdicts"].items()}
    d = pd.read_parquet(R.ROWS)
    d["sums"], d["missing"] = d.sums.map(json.loads), d.missing.map(json.loads)
    d["simulated_c"] = [R.candidate("C_worst_case", r) for r in d.to_dict("records")]
    d["built"] = [built.get((s, m, a)) for s, m, a in zip(d.source, d["mode"], d.alert_id)]
    assert d.built.notna().all(), "the audit must cover every simulated row"
    res = dict(label=config.SYNTHETIC_LABEL, rows=len(d))
    for name, part in (("not_card_sales", d[d.trigger != "card_sales"]), ("card_sales", d[d.trigger == "card_sales"])):
        diff = part[part.built != part.simulated_c]
        res[name] = dict(rows=len(part), differ=len(diff),
                         by_source_and_verdicts=dict(Counter(f"{s}|{m}|sim {a}|built {b}" for s, m, a, b in
                                                             zip(diff.source, diff["mode"], diff.simulated_c, diff.built)).most_common()),
                         created_built=int(((part.built != part.full) & (part.built != "inconclusive")).sum()),
                         created_simulated_c=int(((part.simulated_c != part.full) & (part.simulated_c != "inconclusive")).sum()))
    (P.OUT / "s4_m_agree.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

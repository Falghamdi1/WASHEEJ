"""Program Phase 8b acceptance item 5: F1, F2 and F6 on development data. SYNTHETIC DATA ONLY.

  python -m eval.p8_agent cases --split dev --switch D && python -m eval.p8_agent judge --split dev --switch D
  python -m eval.p8b_dev

With every source present only F1, F2 and F6 can change a case. Hidden labels give each changed case a role, after the
verdicts. A scope that moved between "multi_product" and "relationship_wide" is counted apart: Phase 8b cannot do that.
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from eval import p8_agent as P
from washeej import config
from washeej.team.context import TeamContext
from washeej.team.tools import _trigger

SEVERAL = {"multi_product", "relationship_wide"}


def card_sales_alerts() -> set[tuple[str, str]]:
    """(dataset, alert_id) of every card-sales alert; one dataset in memory at a time."""
    out: set[tuple[str, str]] = set()
    for name in P.NAMES["dev"]:
        out |= {(name, a.alert_id) for a in TeamContext.load(name).alerts if _trigger(a) == "card_sales"}
    return out


def main() -> None:
    off, on = (pd.read_parquet(P.cases_path("dev", s)) for s in ("off", "D"))
    judged = json.loads((P.OUT / "p8_judge_dev_D.json").read_text(encoding="utf-8"))
    m = off.merge(on, on=["customer_id", "alert_id"], suffixes=("", "_on"), validate="1:1")
    assert len(m) == len(off) == len(on)
    relabel = m.scope.isin(SEVERAL) & m.scope_on.isin(SEVERAL) & (m.scope != m.scope_on)
    truth = P.load_truth(P.NAMES["dev"])[["customer_id", "role"]]
    j = m.merge(truth, on="customer_id", how="left")
    res = dict(label=config.SYNTHETIC_LABEL, alerts=len(m), broken_guardrails=judged["broken_guardrails"],
               alerts_differing={c: int((m[c] != m[c + "_on"]).sum()) for c in ("verdict", "concern", "primary", "breadth")},
               scope_differing=int(((m.scope != m.scope_on) & ~relabel).sum()),
               scope_relabelled_several_to_wide=int(relabel.sum()))
    for c in ("verdict", "concern"):
        d = j[j[c] != j[c + "_on"]]
        res[f"{c}_moves_by_role"] = {f"{r.role}: {a} -> {b}": int(n) for (r_, a, b), n in d.groupby(["role", c, c + "_on"]).size().items()
                                     for r in [pd.Series({"role": r_})]}
    u0, u1 = (P.units(x, P.NAMES["dev"]) for x in (off, on))
    k = u0.merge(u1[["unit", "customer_id", "verdict", "concern"]], on=["unit", "customer_id"], suffixes=("", "_on"), validate="1:1")
    moved = k[(k.verdict != k.verdict_on) | (k.concern != k.concern_on)]
    res["unit_cases_changed"] = {f"{u}: {r}: {a} -> {b}": int(n) for (u, r, a, b), n in
                                 moved.groupby(["unit", "role", "verdict", "verdict_on"]).size().items()}
    res["decliners_newly_seasonal"] = int(((k.role == "decline") & (k.verdict != "seasonal") & (k.verdict_on == "seasonal")).sum())
    # F1 (card-sales alerts) apart from F2 and F6 (every other changed alert)
    card = card_sales_alerts()
    cause = lambda d: ["F1 card sales" if (c.split(":")[0], a) in card else "F2/F6 missing month" for c, a in zip(d.customer_id, d.alert_id)]
    d = j[(j.verdict != j.verdict_on) | (j.concern != j.concern_on)]
    d = d.assign(cause=cause(d))
    res["alert_moves_by_cause_and_role"] = {f"{c} | {r} | {a} -> {b}": int(n) for (c, r, a, b), n in
                                            d.groupby(["cause", "role", "verdict", "verdict_on"]).size().items()}
    u = moved.merge(u1[["unit", "customer_id", "alert_id"]], on=["unit", "customer_id"], suffixes=("", "_u"), validate="1:1")
    u = u.assign(cause=cause(u))
    res["unit_cases_by_cause"] = {f"{n_} | {c} | {r} | {a} -> {b}": int(n) for (n_, c, r, a, b), n in
                                  u.groupby(["unit", "cause", "role", "verdict", "verdict_on"]).size().items()}
    (P.OUT / "p8b_dev.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

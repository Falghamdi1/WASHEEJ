"""Program Stage 4 Part X, step 4: is there a usable public signal for each candidate explanation? SYNTHETIC DATA ONLY.

  python -m eval.s4_x_signal dump      # features and evidence items of every development unit case (switch off)
  python -m eval.s4_x_signal signal    # one- and two-threshold search per candidate, folds, overlap
  python -m eval.s4_x_signal null      # same search on shuffled features (20 shuffles), per candidate

Protocol `docs/program/17_Stage4_Protocol.md` section 4 Part X and section 6, in the style of Phase 8 step 2
(`deliverables/data_intelligence/27_Phase8_Step2.md` section 1, `eval/p8_step2_signal.py`). Changes nothing under washeej/.
Hidden labels (scenario, role) select and score cases only; they are never atoms.

Written and committed before any result was seen (15 Dec 2026):

A condition is one public threshold or two together (public measures as of the alert month, evidence-item strengths, the
alert's trigger and tier, and the product's own verdict and scope, which `assess` already knows). It is scored by assuming
the candidate becomes the primary explanation on exactly the cases it matches.

Bar per candidate (section 6, X):
- Gain: on the "after" unit, matched cases of its mapped scenarios whose primary is not already the candidate, as a share
  of all its mapped cases: at least 15 points. Payment-channel change is a refinement of `channel_migration`, so its
  gain counts T_channel cases matched whose primary is not already `channel_migration` (today 40 of 78).
- Look-alikes, "after" unit: each look-alike scenario ON ITS OWN, matched cases whose primary is not already the
  candidate: at most 5 points (main reading). The pooled reading is reported beside it, not used.
- Guardrails by roll-up, on both units ("after" and "first"):
  - Rolls up to deterioration (product-specific, payer migration, payroll change; they feed a breadth family): healthy
    and recovery cases not already reaching an RM that are matched: at most 0.5 points (guardrail 5, upper bound).
  - Rolls up to no cause established (payment channel, refinancing, recovery): matched decliners whose primary does not
    already roll up to a non-deterioration outcome: at most 2 points (guardrail 9); matched decliners now reaching an RM:
    at most 2 points (guardrail 2, upper bound); matched decliners at the two highest concern levels: at most 2 points
    (guardrail 10, upper bound).
- Rule R2 (contextual change, suppressed) keeps its benign set (seasonal, channel migration, temporary disruption).
  Refinancing and recovery do NOT join it (the conservative reading; the protocol does not say). A payment-channel match
  on a deterioration verdict can therefore be suppressed by R2: the decliner limits above cover that.

Usable signal (stricter than doc 27 section 1, because Part X searches six bars and recovery has 13 cases):
1. a condition meets the bar on all development data (in-sample); and
2. a condition chosen on two datasets meets the bar on the third, for each of the three folds; and
3. its in-sample gain is above every one of 20 shuffles (features shuffled among cases with the same unit, verdict and
   scope; same search, same bar).
A candidate with no usable signal is not built and is reported. Overlap: each candidate's best condition is also
measured on every other candidate's cases.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

from eval import agent_eval_v3 as A
from eval import p8_agent as P8
from eval import p8_step2 as D
from eval import p8_step2_signal as S
from eval import s4_agent as S4

OUT = S4.OUT
NEED, LOOK_MAX, HEALTHY_RM_MAX, DECL_MAX = 0.15, 0.05, 0.005, 0.02
ROLL = {"product_specific_decline": "deterioration", "payer_migration": "deterioration", "payroll_change": "deterioration",
        "payment_channel_change": "none", "refinancing": "none", "recovery": "none"}
ALREADY = {"payment_channel_change": "channel_migration"}       # the refinement is measured against today's name
NON_DET = {"seasonal", "business_contraction", "financial_distress", "channel_migration", "temporary_disruption", "incomplete_data"}
TOP2 = ("early_warning", "high_priority")
N_NULL, NULL_SEED = 20, 20261215


def all_units() -> pd.DataFrame:
    names = S4.NAMES["dev"]
    cases = pd.read_parquet(S4.cases_path("dev"))
    u = P8.units(cases, names)
    rec = S4.x_units(cases, names)
    rec = rec[rec.role == "recovery"]
    u = pd.concat([u[~((u.unit == "after") & (u.role == "recovery"))], rec], ignore_index=True)
    u["dataset"] = u.customer_id.str.split(":").str[0]
    return u


def main_dump(_) -> None:
    assert os.environ.get("WASHEEJ_AGENT_P8") is None and os.environ.get(S4.SWITCH) is None, "switches off"
    u = all_units()
    alerts, items = [], []
    for n in S4.NAMES["dev"]:                       # one dataset in memory at a time
        want = u[u.dataset == n].drop_duplicates("alert_id")
        a, i = D.dump_one(n, want)
        alerts += a
        items += i
        print(n, len(a), "alerts", flush=True)
    al = pd.DataFrame(alerts)
    j = u.merge(al, on=["dataset", "alert_id"], validate="m:1")
    assert len(j) == len(u) and (j.verdict == j.verdict_again).all() and (j.scope == j.scope_again).all()
    j.to_parquet(OUT / "s4_x_units.parquet")
    pd.DataFrame(items).to_parquet(OUT / "s4_x_items.parquet")
    print("units", len(j), "items", len(items))


def load() -> pd.DataFrame:
    u = pd.read_parquet(OUT / "s4_x_units.parquet").reset_index(drop=True)
    it = pd.read_parquet(OUT / "s4_x_items.parquet")
    it = it[it.available & (it.direction != "neutral")]
    ev = it.assign(k=it.tool + "|" + it.hypothesis + "|" + it.direction).pivot_table(
        index=["dataset", "alert_id"], columns="k", values="strength", aggfunc="sum")
    ev.columns = [f"ev:{c}" for c in ev.columns]
    u = u.join(ev, on=["dataset", "alert_id"])
    u[ev.columns] = u[ev.columns].fillna(0.0)
    fam = u.trigger.str.split(":").str[0].where(u.trigger.str.startswith(("transfer_surge", "product_")), u.trigger)
    for t in sorted(fam.unique()):
        u[f"trigger={t}"] = (fam == t).astype(float)
    for t in sorted(u.trigger[u.trigger.str.startswith("product_")].unique()):
        u[f"trigger={t}"] = (u.trigger == t).astype(float)
    u["tier=alert"] = (u.tier == "alert").astype(float)
    for v in ("deterioration", "contraction", "inconclusive", "seasonal"):
        u[f"verdict={v}"] = (u.verdict == v).astype(float)
    u["scope=single_product"] = (u.scope == "single_product").astype(float)
    return u


def make_bars(u: pd.DataFrame) -> dict:
    after, first = (u.unit == "after").to_numpy(), (u.unit == "first").to_numpy()
    sc, role, prim = u.scenario_id.to_numpy(), u.role.to_numpy(), u.primary.to_numpy()
    rm, top2 = u.concern.isin(A.RM).to_numpy(), u.concern.isin(TOP2).to_numpy()
    decl, hr = role == "decline", np.isin(role, ["healthy", "recovery"])
    bars, pooled = {}, {}
    for cand, m in S4.X_MAP.items():
        new = prim != ALREADY.get(cand, cand)                         # primary not already the candidate
        cases = after & np.isin(sc, m["cases"])
        lim = [(f"after: look-alike {s}", after & (sc == s) & new, after & (sc == s), LOOK_MAX)
               for s in m["look_alikes"] if (after & (sc == s)).any()]
        for unit, U in (("after", after), ("first", first)):
            if ROLL[cand] == "deterioration":
                lim.append((f"{unit}: healthy and recovery newly reaching an RM (g5)", U & hr & ~rm, U & hr, HEALTHY_RM_MAX))
            else:
                lim += [(f"{unit}: decliners to a non-deterioration primary (g9)", U & decl & ~np.isin(prim, list(NON_DET)), U & decl, DECL_MAX),
                        (f"{unit}: decliners reaching an RM (g2)", U & decl & rm, U & decl, DECL_MAX),
                        (f"{unit}: decliners at the two highest levels (g10)", U & decl & top2, U & decl, DECL_MAX)]
        bars[cand] = S.Bar(cases & new, cases, NEED, lim)
        look = after & np.isin(sc, m["look_alikes"])
        pooled[cand] = (look & new, look)
    return bars, pooled


def main_signal(_) -> None:
    u = load()
    M, names = S.atoms(u)
    bars, pooled = make_bars(u)
    res = dict(label="SYNTHETIC DATA", units=int(len(u)), atoms=int(M.shape[1]),
               look_alike_scenarios_with_no_after_case={c: [s for s in m["look_alikes"] if not ((u.unit == "after") & (u.scenario_id == s)).any()]
                                                        for c, m in S4.X_MAP.items()},
               start_primary={c: u[(u.unit == "after") & u.scenario_id.isin(m["cases"])].primary.value_counts().to_dict()
                              for c, m in S4.X_MAP.items()},
               candidates={})
    best = {}
    for cand, bar in bars.items():
        r = S.evaluate(cand, bar, M, names, u)
        folds_ok = {k: all(f is not None and f["meets"] for f in r[k]["chosen_on_two_measured_on_third"].values()) for k in ("one", "two")}
        pick = "one" if r["one"]["meets_bar"] else "two"
        b = r[pick]["best_within_limits"]
        if b is not None:
            mask = np.ones(len(u), dtype=bool)
            for atom in b["condition"].split(" AND "):
                mask &= M[:, names.index(atom)]
            best[cand] = mask
            hit, grp = pooled[cand]
            b["look_alikes_pooled"] = float((mask & hit).sum() / max(grp.sum(), 1))
        r["in_sample_meets"] = bool(r["one"]["meets_bar"] or r["two"]["meets_bar"])
        r["all_three_folds_meet"] = folds_ok
        res["candidates"][cand] = r
    after = (u.unit == "after").to_numpy()
    res["overlap"] = {c: {o: round(float((mask & after & u.scenario_id.isin(m["cases"]).to_numpy()).sum()
                                         / max((after & u.scenario_id.isin(m["cases"]).to_numpy()).sum(), 1)), 3)
                          for o, m in S4.X_MAP.items()} for c, mask in best.items()}
    (OUT / "s4_x_signal.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({c: dict(in_sample=r["in_sample_meets"], folds=r["all_three_folds_meet"]) for c, r in res["candidates"].items()}, indent=1))


def main_null(_) -> None:
    u = load()
    M, names = S.atoms(u)
    bars, _ = make_bars(u)
    strata = u.unit + "|" + u.verdict + "|" + u.scope
    groups = [np.flatnonzero((strata == s).to_numpy()) for s in sorted(strata.unique())]
    keep = np.ones(len(u), dtype=bool)
    res = {}
    for cand, bar in bars.items():
        rng = np.random.default_rng(NULL_SEED)
        gains = []
        for k in range(N_NULL):
            order = np.arange(len(u))
            for g in groups:
                order[g] = rng.permutation(g)
            X = M[order]
            _, b = bar.search(X, keep, pairs=True)
            gains.append(0.0 if b is None else bar.measure(X[:, list(b)].all(axis=1), keep)["gain"])
        _, b = bar.search(M, keep, pairs=True)
        real = 0.0 if b is None else bar.measure(M[:, list(b)].all(axis=1), keep)["gain"]
        res[cand] = dict(real_gain=real, shuffles=N_NULL, shuffled_gain_median=float(np.median(gains)),
                         shuffled_gain_max=float(max(gains)), shuffles_reaching_the_need=int(sum(g >= NEED - 1e-9 for g in gains)),
                         real_above_every_shuffle=bool(real > max(gains)))
        print(cand, json.dumps(res[cand]), flush=True)
    (OUT / "s4_x_null.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dict(dump=main_dump, signal=main_signal, null=main_null)[sys.argv[1]](sys.argv[2:])

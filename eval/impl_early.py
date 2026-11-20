"""Early detection, candidates A and B: evaluation harness. SYNTHETIC DATA ONLY. Protocol: deliverables/early_detection_impl/00_Protocol.md.

  python -m eval.impl_early signs <dataset> [...]          # walk-forward sign panel per dataset (no hidden data)
  python -m eval.impl_early cases <dataset> [...] [--reassess]   # per-alert case table; --reassess turns candidate B on
  python -m eval.impl_early review --groups v2s --datasets d1 d2 --tag name     # E1/E2: variants of the REVIEW tier
  python -m eval.impl_early b --groups v2 --base d1 d2 --tag name               # candidate B (needs the rejected patch applied) against the same code with B off

Hidden truth is joined only in the evaluation steps, after every case and sign has been produced.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from eval import benchmark as B
from eval import loop_eval as L
from eval import research_early as R
from washeej import config
from eval import early_signs as RV

OUT = config.RESULTS / "early_impl"


# ================================================================================================ build
def build_signs(ds: str) -> None:
    from washeej.team.context import TeamContext
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = TeamContext.load(ds, run_detection=False)
    RV.sign_panel(ctx.monthly, ctx.events, ctx.coverage).to_parquet(OUT / f"signs_{ds}.parquet", index=False)
    print(f"  signs {ds}", flush=True)


def build_cases(ds: str, reassess: bool) -> None:
    from washeej.team.context import TeamContext
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = TeamContext.load(ds, run_detection=False)
    if reassess:
        if not hasattr(ctx, "reassess_on_specific"):
            raise SystemExit("candidate B was rejected and reverted: apply deliverables/early_detection_impl/rejected/B_reassess_on_specific.patch first")
        ctx.reassess_on_specific = True
    ctx.run_detection()
    R.case_table(ctx).to_parquet(OUT / f"cases_{ds}{'_B' if reassess else ''}.parquet", index=False)
    print(f"  cases {ds} reassess={reassess}: {len(ctx.alerts)} alerts", flush=True)


def _truth(ds: str) -> pd.DataFrame:
    return pd.read_parquet(config.SYNTH / ds / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]


def _pre(n: str, df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(customer_id=n + ":" + df.customer_id.astype(str))


def _pre90(fires: pd.DataFrame, decl: pd.DataFrame) -> set:
    by = fires.groupby("customer_id").month.apply(list).to_dict()
    return {r.customer_id for r in decl.itertuples() if L.windows(by.get(r.customer_id, []), r.change_onset_month)["pre90"]}


def _rate(k: int, n: int) -> dict:
    lo, hi = B.wilson(int(k), int(n))
    return dict(k=int(k), n=int(n), rate=round(k / n, 4) if n else None, ci95=[lo, hi])


# ================================================================================================ A: E1/E2
def evaluate_review(datasets: list[str], group: str, cases_suffix: str = "") -> dict:
    g = L.GROUPS[group]
    parts = []
    for n in datasets:
        c = pd.read_parquet(OUT / f"cases_{n}{cases_suffix}.parquet") if (OUT / f"cases_{n}{cases_suffix}.parquet").exists() else pd.read_parquet(R.OUT / f"cases_{n}.parquet")
        parts.append((n, c, pd.read_parquet(OUT / f"signs_{n}.parquet"), _truth(n)))
    truth = pd.concat([_pre(n, t) for n, _, _, t in parts], ignore_index=True)
    decl = truth[truth.scenario_id.isin(g["decline"])]
    healthy = set(truth[truth.scenario_id.isin(g["healthy"])].customer_id)
    others = {k: set(truth[truth.scenario_id == k].customer_id) for k in g["other"]}
    w = pd.concat([_pre(n, c[c.concern.isin(B.WARN)][["customer_id", "month"]]) for n, c, _, _ in parts], ignore_index=True)
    w_pre = _pre90(w, decl)
    w_healthy = set(w.customer_id) & healthy
    base = L.summarise_system(w, truth, g["decline"], g["healthy"], g["other"])
    out = dict(datasets=datasets, group=group, customers=int(len(truth)), declining=int(len(decl)), healthy=int(len(healthy)),
               other_counts={k: len(v) for k, v in others.items()},
               warning_tier=dict(pre90=base["recall"]["pre90"], w90=base["recall"]["w90"], healthy_flagged=base["false_alarm"],
                                 warning_pre90_customers=len(w_pre)))
    # the stress groups, for the report: how many of each healthy kind
    out["healthy_by_kind"] = {k: int(v) for k, v in truth[truth.customer_id.isin(healthy)].scenario_id.value_counts().items()}
    variants = {}
    for vname in list(RV.VARIANTS):
        fl = pd.concat([_pre(n, s[RV.variant_flags(s, vname).to_numpy()][["customer_id", "month"]]) for n, _, s, _ in parts], ignore_index=True)
        v_pre = _pre90(fl, decl)
        extra = v_pre - w_pre
        v_h = set(fl.customer_id) & healthy
        review_only = v_h - w_healthy
        per_ds = {}
        for n, c, s, t in parts:
            t2 = _pre(n, t)
            hn = set(t2[t2.scenario_id.isin(g["healthy"])].customer_id)
            f_n = fl[fl.customer_id.str.startswith(n + ":")]
            w_n = _pre(n, c[c.concern.isin(B.WARN)][["customer_id", "month"]])
            per_ds[n] = round(len((set(f_n.customer_id) & hn) - set(w_n.customer_id)) / max(len(hn), 1), 4)
        s_all = L.summarise_system(fl, truth, g["decline"], g["healthy"], g["other"])
        variants[vname] = dict(
            pre90_alone=_rate(len(v_pre), len(decl)), extra_pre90_customers=len(extra),
            extra_pre90_points=round(100 * len(extra) / max(len(decl), 1), 1), pre90_with_warning=_rate(len(v_pre | w_pre), len(decl)),
            healthy_flagged=_rate(len(v_h), len(healthy)), review_volume=_rate(len(review_only), len(healthy)),
            review_volume_by_dataset=per_ds,
            false_reviews_by_kind={k: int(v) for k, v in truth[truth.customer_id.isin(review_only)].scenario_id.value_counts().items()},
            median_lead_months=s_all["timing"]["median_lead_months_when_before"],
            by_scenario_pre90_alone=s_all["by_scenario"] and {k: v["pre90"] for k, v in s_all["by_scenario"].items()},
            other_groups_flagged={k: _rate(len(set(fl.customer_id) & ids), len(ids)) for k, ids in others.items()})
        if group == "v2s":                                   # sensitivity: count L17 (payroll split) as healthy
            h2 = healthy | others.get("L17", set())
            ro2 = (set(fl.customer_id) & h2) - (set(w.customer_id) & h2)
            variants[vname]["sensitivity_L17_counted_healthy_review_volume"] = _rate(len(ro2), len(h2))
    out["variants"] = variants
    return out


def decide_a(res: dict) -> dict:
    """Protocol decision rule for A, applied mechanically to the pooled stress confirmation result."""
    verdicts = {}
    x1_false = res["variants"]["X1"]["healthy_flagged"]["rate"]          # payroll-sign false reviews = healthy flagged by X1
    for v in ("X4", "X5", "X1"):
        r = res["variants"][v]
        e1 = (r["extra_pre90_points"] >= 10.0 and r["review_volume"]["rate"] <= 0.03 and all(x <= 0.04 for x in r["review_volume_by_dataset"].values()))
        e2 = (x1_false <= 0.02) if "x1" in RV.VARIANTS[v] else True
        verdicts[v] = dict(E1_pass=bool(e1), E2_pass=bool(e2), passes=bool(e1 and e2), extra_pre90_points=r["extra_pre90_points"],
                           review_volume=r["review_volume"]["rate"], payroll_false_review_rate=x1_false if "x1" in RV.VARIANTS[v] else 0.0)
    passing = [v for v, d in verdicts.items() if d["passes"]]
    chosen = max(passing, key=lambda v: verdicts[v]["extra_pre90_points"]) if passing else None
    return dict(verdicts=verdicts, chosen=chosen)


# ================================================================================================ B
def evaluate_b(datasets: list[str], group: str) -> dict:
    g = L.GROUPS[group]
    res = {}
    for label, suffix in (("B_off", ""), ("B_on", "_B")):
        parts = [(n, pd.read_parquet(OUT / f"cases_{n}{suffix}.parquet"), _truth(n)) for n in datasets]
        truth = pd.concat([_pre(n, t) for n, _, t in parts], ignore_index=True)
        out = {}
        for tier, sel in (("warning", B.WARN), ("any_rm_case", B.RM)):
            fires = pd.concat([_pre(n, c[c.concern.isin(sel)][["customer_id", "month"]]) for n, c, _ in parts], ignore_index=True)
            s = L.summarise_system(fires, truth, g["decline"], g["healthy"], g["other"])
            out[tier] = dict(pre90=s["recall"]["pre90"], w30=s["recall"]["w30"], w90=s["recall"]["w90"], healthy_flagged=s["false_alarm"],
                             precision=s["precision_empirical"], median_lead_months=s["timing"]["median_lead_months_when_before"],
                             alerts=int(sum(len(c) for _, c, _ in parts)))
        res[label] = out
    return dict(datasets=datasets, group=group, **res)


def decide_b(res: dict) -> dict:
    """Protocol rule for B on one pooled set (rule 1 and 2). Rules 3 to 5 are checked by the caller on their own sets."""
    a, b = res["B_off"]["warning"], res["B_on"]["warning"]
    d = lambda k: round(100 * (b[k]["rate"] - a[k]["rate"]), 2)
    d_w90, d_pre90 = d("w90"), d("pre90")
    d_fp = round(100 * (b["healthy_flagged"]["rate"] - a["healthy_flagged"]["rate"]), 2)
    gain = d_w90 >= 2 or d_pre90 >= 2 or d_fp <= -0.3
    harm = d_w90 < -2 or d_pre90 < -2 or d_fp > 0.2
    return dict(delta_w90_points=d_w90, delta_pre90_points=d_pre90, delta_false_positive_points=d_fp, gain=bool(gain), harm=bool(harm), keep=bool(gain and not harm))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["signs", "cases", "review", "b"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--reassess", action="store_true")
    ap.add_argument("--groups", default="v2s")
    ap.add_argument("--datasets", nargs="*", default=[])
    ap.add_argument("--tag", default="run")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "signs":
        for d in a.names:
            build_signs(d)
    elif a.cmd == "cases":
        for d in a.names:
            build_cases(d, a.reassess)
    elif a.cmd == "review":
        res = evaluate_review(a.datasets, a.groups)
        res["decision_rule_A"] = decide_a(res)
        (OUT / f"review_{a.tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps(B._jsonable(res["decision_rule_A"]), indent=1))
    else:
        res = evaluate_b(a.datasets, a.groups)
        res["decision_rule_B"] = decide_b(res)
        (OUT / f"b_{a.tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps(B._jsonable(res["decision_rule_B"]), indent=1))

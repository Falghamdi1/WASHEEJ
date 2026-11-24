"""C3: a discrete-time hazard score for early60 (experiment only, never in the product path). SYNTHETIC DATA ONLY.

  python -m eval.early_model dev --target team_v2s_dev1 team_v2s_dev2

Customer-month rows, features from data up to the as-of month only (the customer's own baseline = median of months t-8..t-3,
the product's level6 window), sector-adjusted by the same-month median of sector peers so that the calendar is neutralised.
No notes, no scenario ids, no month-of-year, no hidden columns as features. Label of a decliner's month m: the ground-truth
onset falls 60..150 calendar days after m is available (the early60 horizon); its later months are dropped (the existing detector's
job); healthy and S14 months are negatives; S09 and L17 are not used. Evaluated out-of-fold BY DATASET: a dataset is never scored by a
model that saw it. Output: extra flags added to the frozen warning-tier flags (eval/early_exp.score).
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from eval import early_eval as E
from eval import early_exp as X
from washeej import config

FIELDS = ["inflow_amount", "outflow_amount", "avg_balance", "payroll_employees", "payroll_amount", "own_transfer_out_other_banks",
          "card_sales", "digital_logins", "active_users", "failed_txn_count", "loan_outstanding", "utilization", "active_products"]
ELIGIBLE = E.ELIGIBLE_FROM


NOTE_KINDS = ["costcut", "payroll_offer", "price", "service_fail", "minor_complaint", "distress", "deposit_rate", "statement",
              "mgmt", "users_removed", "positive", "benign_other_bank", "negation", "seasonal", "credit_inquiry", "clearance"]
USE_NOTES = False        # C3b: counts of dated RM notes by kind over the last 4 months (text -> generator kind; no hidden columns)


def note_features(name: str, months, customers) -> pd.DataFrame:
    from washeej.sim import team_generator_v2 as G
    t2k = {t: k for k in NOTE_KINDS for _, t in G.TXT.get(k, [])}
    ev = pd.read_parquet(config.SYNTH / name / "public" / "events.parquet", columns=["customer_id", "event_date", "text_ar"])
    ev["kind"] = ev.text_ar.map(t2k)
    ev = ev.dropna(subset=["kind"])
    ev["month"] = ev.event_date.dt.to_period("M").dt.to_timestamp()
    w = ev.groupby(["customer_id", "month", "kind"]).size().unstack("kind", fill_value=0)
    w = w.reindex(columns=NOTE_KINDS, fill_value=0)
    idx = pd.MultiIndex.from_product([customers, months], names=["customer_id", "month"])
    w = w.reindex(idx, fill_value=0)
    r = w.groupby(level=0).rolling(4, min_periods=1).sum().droplevel(0)
    r.columns = [f"note_{c}" for c in r.columns]
    return r.reset_index()


def features(name: str) -> pd.DataFrame:
    m = X._masked(name)
    m = m.assign(card_sales=m.pos_volume + m.ecom_volume).sort_values(["customer_id", "month"]).reset_index(drop=True)
    cust = pd.read_parquet(config.SYNTH / name / "public" / "customers.parquet", columns=["customer_id", "sector"])
    m = m.merge(cust, on="customer_id", how="left")
    g = m.groupby("customer_id", sort=False)
    out = m[["customer_id", "month", "sector"]].copy()
    out["mi"] = g.cumcount()
    for c in FIELDS:
        x = np.log1p(m[c].clip(lower=0))
        gx = x.groupby(m.customer_id, sort=False)
        base = gx.transform(lambda s: s.shift(3).rolling(6, min_periods=4).median())
        r1 = x - base
        r2 = r1.groupby(m.customer_id, sort=False).transform(lambda s: s.rolling(2, min_periods=1).mean())
        out[f"{c}_r2"] = r2
        out[f"{c}_slope"] = x - gx.shift(2)
        out[f"{c}_r2_adj"] = r2 - r2.groupby([m.sector, m.month]).transform("median")
    hb = m.payroll_employees.groupby(m.customer_id, sort=False).transform(lambda s: s.shift(3).rolling(6, min_periods=4).median())
    out["headcount_drop"] = hb - m.payroll_employees
    if USE_NOTES:
        out = out.merge(note_features(name, sorted(m.month.unique()), m.customer_id.unique()), on=["customer_id", "month"], how="left")
    return out


def labelled(name: str, roles: dict) -> pd.DataFrame:
    f = features(name)
    t = pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    f = f.merge(t, on="customer_id", how="left")
    f["role"] = f.scenario_id.map(lambda s: E._role(s, roles))
    f["lead"] = [E.lead_days(m, o) if pd.notna(o) else np.nan for m, o in zip(f.month, f.change_onset_month)]
    f["y"] = np.where(f.role == "decline", ((f.lead >= 60) & (f.lead <= 150)).astype(int), 0)
    f["train_ok"] = (f.mi >= ELIGIBLE) & (f.role.isin(["healthy", "recovery"]) | ((f.role == "decline") & (f.lead >= 60)))
    f["dataset"] = name
    return f


def feature_cols(f: pd.DataFrame) -> list[str]:
    return [c for c in f.columns if c.endswith(("_r2_adj", "_slope", "_r2")) or c == "headcount_drop" or c.startswith("note_")]


def make_model(kind: str, seed: int = 0):
    if kind == "hgb":
        return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                              min_samples_leaf=40, class_weight="balanced", random_state=seed)
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=500))


def oof_scores(train_sets: list[str], target_sets: list[str], groups: str, kind: str) -> pd.DataFrame:
    roles = E.GROUPS[groups]
    data = {n: labelled(n, roles) for n in set(train_sets) | set(target_sets)}
    cols = feature_cols(next(iter(data.values())))
    outs = []
    for tgt in target_sets:
        tr = pd.concat([data[n][data[n].train_ok] for n in train_sets if n != tgt], ignore_index=True)
        X_tr = tr[cols].fillna(0.0) if kind == "lr" else tr[cols]
        mdl = make_model(kind).fit(X_tr, tr.y)
        te = data[tgt][data[tgt].mi >= ELIGIBLE].copy()
        te["p"] = mdl.predict_proba(te[cols].fillna(0.0) if kind == "lr" else te[cols])[:, 1]
        outs.append(te[["dataset", "customer_id", "month", "p", "y", "role"]])
    return pd.concat(outs, ignore_index=True)


def fires_from(scores: pd.DataFrame, thr: float) -> pd.DataFrame:
    rows = []
    for (ds, cid), g in scores[scores.p >= thr].sort_values("month").groupby(["dataset", "customer_id"], sort=False):
        last = None
        for mo in g.month:
            if last is not None and mo < last + pd.DateOffset(months=3):
                continue
            last = mo
            rows.append((f"{ds}:{cid}", mo))
    return pd.DataFrame(rows, columns=["customer_id", "month"])


def threshold_grid(scores: pd.DataFrame, target: list[str], groups: str, qs=(0.995, 0.99, 0.98, 0.97, 0.95)) -> list[dict]:
    base = X.score(target, groups, None)
    res = [dict(name="original", r=base)]
    neg = scores[scores.role.isin(["healthy", "recovery"])].p
    for q in qs:
        thr = float(neg.quantile(q))
        res.append(dict(name=f"p>={thr:.3f} (neg q{q})", thr=thr, r=X.score(target, groups, fires_from(scores, thr))))
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dev"])
    ap.add_argument("--target", nargs="+", default=["team_v2s_dev1", "team_v2s_dev2"])
    ap.add_argument("--train", nargs="+", default=["team_v2s_dev1", "team_v2s_dev2", "team_v2x_dev1", "team_v2x_dev2", "team_v2x_dev3"])
    ap.add_argument("--kind", choices=["hgb", "lr"], default="hgb")
    a = ap.parse_args()
    sc = oof_scores(a.train, a.target, "v2s", a.kind)
    for row in threshold_grid(sc, a.target, "v2s"):
        print(X.line(f"{a.kind} {row['name']}", row["r"]), "| healthy FP k", row["r"]["healthy_fp"]["k"])


# ===================================================================================== validation (one score per candidate version)
def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts (b: candidate only, c: original only)."""
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def validate(train: list[str], val: list[str], kind: str, thr: float, groups: str = "v2s") -> dict:
    """Model trained on development only; threshold FIXED beforehand from development. Original vs candidate on the same customers."""
    roles = E.GROUPS[groups]
    tr = pd.concat([labelled(n, roles).query("train_ok") for n in train], ignore_index=True)
    cols = feature_cols(tr)
    mdl = make_model(kind).fit(tr[cols].fillna(0.0) if kind == "lr" else tr[cols], tr.y)
    outs = []
    for n in val:
        te = labelled(n, roles).query(f"mi >= {ELIGIBLE}").copy()
        te["p"] = mdl.predict_proba(te[cols].fillna(0.0) if kind == "lr" else te[cols])[:, 1]
        outs.append(te[["dataset", "customer_id", "month", "p", "y", "role"]])
    sc = pd.concat(outs, ignore_index=True)
    base = X.score(val, groups, None)
    cand = X.score(val, groups, fires_from(sc, thr))
    ob, oc = base["outcomes"].set_index("customer_id"), cand["outcomes"].set_index("customer_id")
    dec = ob.index[ob.role == "decline"]
    b = int((oc.loc[dec, "early60"] & ~ob.loc[dec, "early60"]).sum())
    c = int((~oc.loc[dec, "early60"] & ob.loc[dec, "early60"]).sum())
    return dict(base=base, cand=cand, discordant=dict(candidate_only=b, original_only=c), mcnemar_p=mcnemar_exact(b, c))

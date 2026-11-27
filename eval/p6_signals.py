"""Program Phase 6: signal AVAILABILITY and DISCRIMINATION on generator v4 development data. SYNTHETIC DATA ONLY.

  python -m eval.p6_signals run         (development data only; validation and test are never read here)

AVAILABILITY (hidden truth, a property of the generator): for each decliner, the first day any affected component's latent
loss exceeds 2 x that customer's noise (v4_observable_hidden). Reported as lead before onset.
DISCRIMINATION (observed data, what a model could use): customer-level AUC between decliners and healthy customers in
matched windows, from the Phase 4.2 indicators built only from rows available at the time:
  pre-onset, horizon h  months whose data are available at least h days before onset, within 6 months of that point;
                        healthy customers get a pseudo-onset drawn from the same dataset's decliner onsets
  after onset           months from the onset month to 3 months later (NOT early warning)
Single indicators: the larger of AUC(max) and AUC(1 - min) inside the window, so the direction is chosen after looking
(slightly optimistic; reported as such). Combined: logistic, fitted on two seeds and scored on the third.
Each bank only uses the sources it delivers (data condition): B monthly table only, D no payroll files or notes.
Nothing here changes the generator (non-goal, 15 section 1).
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from eval import event_features as F
from washeej import config

BANKS, REGIMES, SEEDS = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable"), (1, 2, 3)
HORIZONS = (30, 60, 90)
WINDOW_DAYS = 180
OUT = config.ROOT / "data" / "processed" / "analysis_results" / "data_intelligence"
CACHE = OUT / "p6_features"
NO_PAYROLL_NOTES = [c for c in F.ALL if c not in F.CATEGORIES["payroll"] + F.CATEGORIES["notes"]]
COLS = {"a": F.ALL, "c": F.ALL, "d": NO_PAYROLL_NOTES, "b": F.MONTHLY_ONLY}
SIZE = {"صغيرة": "small", "متوسطة": "medium", "كبيرة": "large", "متناهية الصغر": "micro"}


def name(b, r, i):
    return f"p6v4_{b}_{r}_dev{i}"


def _empty(cols: dict) -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=t) for c, t in cols.items()})


def features(n: str, bank: str) -> pd.DataFrame:
    path = CACHE / f"{n}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    d = config.SYNTH / n
    pub = lambda t: pd.read_parquet(d / "public" / f"{t}.parquet")
    ev = lambda t: pd.read_parquet(d / "events" / f"{t}.parquet") if (d / "events" / f"{t}.parquet").exists() else None
    cov = ev("coverage")
    cust = pub("customers")[["customer_id", "sector"]]
    if bank == "b":
        f = F.monthly_only(pub("monthly"), cov, cust)
    else:
        dt, s = "datetime64[ns]", "object"
        bal = ev("balances")
        bal = bal[bal.available_at <= bal.date.dt.to_period("M").dt.to_timestamp() + pd.offsets.MonthEnd(0)]
        f = F.build(dict(
            transactions=ev("transactions"), balances=bal, coverage=cov, monthly=pub("monthly"), customers=cust,
            payroll_files=ev("payroll_files") if ev("payroll_files") is not None else
            _empty(dict(customer_id=s, cycle=dt, submitted_at=dt, due_date=dt, available_at=dt, beneficiaries=float)),
            facility_events=ev("facility_events"),
            interactions=ev("interactions") if ev("interactions") is not None else
            _empty(dict(customer_id=s, available_at=dt, text=s, event_type=s))))
    CACHE.mkdir(parents=True, exist_ok=True)
    f.to_parquet(path, index=False)
    return f


def frame(bank: str, regime: str, i: int) -> pd.DataFrame:
    n = name(bank, regime, i)
    f = features(n, bank)
    t = pd.read_parquet(config.SYNTH / n / "hidden" / "v3_truth_hidden.parquet").set_index("customer_id")
    rng = np.random.default_rng(i)
    onsets = t.onset_at.where(t.role == "decline")
    pool = onsets.dropna().to_numpy()
    pseudo = pd.Series(rng.choice(pool, size=len(t)), index=t.index)
    f = f[f.customer_id.isin(t.index[t.role.isin(["decline", "healthy"])])].copy()
    f["role"] = f.customer_id.map(t.role)
    f["onset"] = pd.to_datetime(np.where(f.role == "decline", f.customer_id.map(onsets), f.customer_id.map(pseudo)))
    f["lead"] = (f.onset - (f.month + pd.DateOffset(months=1))).dt.days
    f["after"] = (f.month >= f.onset.dt.to_period("M").dt.to_timestamp()) & (f.month <= f.onset.dt.to_period("M").dt.to_timestamp() + pd.DateOffset(months=3))
    f["seed"] = i
    f["customer_id"] = n + ":" + f.customer_id.astype(str)
    cust = pd.read_parquet(config.SYNTH / n / "public" / "customers.parquet").set_index("customer_id")
    key = f.customer_id.str.split(":").str[1]
    f["scenario"] = key.map(t.scenario_id)
    f["sector"] = key.map(cust.sector)
    f["size"] = key.map(cust.size_band).map(SIZE).fillna(key.map(cust.size_band))
    return f[f.received]


def window(f: pd.DataFrame, h: int | None) -> pd.DataFrame:
    return f[f.after] if h is None else f[(f.lead >= h) & (f.lead < h + WINDOW_DAYS)]


def _neutral(X: pd.DataFrame) -> pd.DataFrame:
    for c in X.columns:
        X[c] = X[c].fillna(1.0 if c.endswith("_ratio") and c not in ("collections_ratio", "card_ratio", "inflow_ratio", "outflow_ratio") else 0.0)
    return X


def single(w: pd.DataFrame, cols) -> dict:
    y = (w.groupby("customer_id").role.first() == "decline").astype(int)
    out = {}
    for c in cols:
        g = w.groupby("customer_id")[c]
        hi, lo = g.max().reindex(y.index), g.min().reindex(y.index)
        ok = hi.notna()
        if ok.sum() < 20 or y[ok].nunique() < 2:
            continue
        a_hi, a_lo = roc_auc_score(y[ok], hi[ok]), roc_auc_score(y[ok], -lo[ok])
        out[c] = round(float(max(a_hi, a_lo)), 3)
    return out


def combined(fs: dict[int, pd.DataFrame], cols, h, groups: list[str] | None = None) -> dict:
    """Logistic fitted on two seeds, scored on the third; customer score = max in window. Pooled AUC and AUC by group."""
    scored = []
    for i in SEEDS:
        tr = pd.concat([window(fs[k], h) for k in SEEDS if k != i])
        te = window(fs[i], h)
        if tr.empty or te.empty:
            continue
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000))
        m.fit(_neutral(tr[cols].copy()), (tr.role == "decline").astype(int))
        scored.append(te.assign(p=m.predict_proba(_neutral(te[cols].copy()))[:, 1]))
    s = pd.concat(scored)
    c = s.groupby("customer_id").agg(p=("p", "max"), role=("role", "first"), scenario=("scenario", "first"), sector=("sector", "first"),
                                     size=("size", "first"))
    c["y"] = (c.role == "decline").astype(int)
    out = dict(auc=round(float(roc_auc_score(c.y, c.p)), 3), decliners=int(c.y.sum()), healthy=int((1 - c.y).sum()))
    for g in groups or []:
        h_ = c[c.y == 0]
        by = {}
        for v, d in c[c.y == 1].groupby(g):
            if len(d) >= 10:
                ref = h_ if g == "scenario" else h_[h_[g] == v]
                if len(ref) >= 20:
                    by[str(v)] = dict(auc=round(float(roc_auc_score(np.r_[np.ones(len(d)), np.zeros(len(ref))], np.r_[d.p, ref.p])), 3), n=len(d))
        out[f"by_{g}"] = by
    return out


def availability() -> dict:
    out = {}
    for r in REGIMES:
        rows = []
        for b in BANKS:
            for i in SEEDS:
                n = name(b, r, i)
                t = pd.read_parquet(config.SYNTH / n / "hidden" / "v3_truth_hidden.parquet").set_index("customer_id")
                ob = pd.read_parquet(config.SYNTH / n / "hidden" / "v4_observable_hidden.parquet")
                d = t[t.role == "decline"]
                first = ob.groupby("customer_id").first_observable_at.min().reindex(d.index)
                rows.append(pd.DataFrame(dict(bank=b, scenario=d.scenario_id, lead=(d.onset_at - first).dt.days, footprint=d.has_footprint)))
        x = pd.concat(rows)
        k = lambda z: {f">={h}d": round(float((z.lead >= h).mean()), 3) for h in (7, 30, 60, 90)} | \
            dict(never=round(float(z.lead.isna().mean()), 3), n=int(len(z)))
        out[r] = dict(all=k(x), by_scenario={s: k(g) for s, g in x.groupby("scenario")}, by_bank={b: k(g) for b, g in x.groupby("bank")})
    return out


def discrimination() -> dict:
    out = {}
    for b in BANKS:
        for r in REGIMES:
            fs = {i: frame(b, r, i) for i in SEEDS}
            cols = COLS[b]
            pooled = pd.concat(fs.values())
            res = dict(single_pre60=single(window(pooled, 60), cols), single_after=single(window(pooled, None), cols))
            for h in HORIZONS:
                res[f"combined_pre{h}"] = combined(fs, cols, h, groups=["scenario", "sector", "size"] if (r == "central" and h == 60) else None)
            res["combined_after"] = combined(fs, cols, None, groups=["scenario"] if r == "central" else None)
            out[f"{b}_{r}"] = res
            print(b, r, {k: v["auc"] for k, v in res.items() if k.startswith("combined")}, flush=True)
    return out


def run() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, availability=availability())
    print(json.dumps({r: v["all"] for r, v in res["availability"].items()}), flush=True)
    res["discrimination"] = discrimination()
    (OUT / "p6_signals.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run}[sys.argv[1]]()

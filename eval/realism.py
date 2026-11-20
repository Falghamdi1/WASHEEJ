"""Phase C realism checks: do the synthetic customers behave like real monthly series? SYNTHETIC vs FOREIGN REAL data.

  python -m eval.realism stats                 # feature medians: Berka, UCI Online Retail II, v1, v2
  python -m eval.realism discriminate          # can a classifier tell real series from synthetic ones?

The real panels are NOT Saudi and NOT corporate banking (CLAUDE.md): Berka = Czech retail bank accounts, 1993-98
(public research dataset, licence not stated); UCI Online Retail II = UK wholesale customers' monthly purchases
(Chen 2012, CC BY 4.0). They are used only to check structure: month-to-month variability, mean reversion,
tail frequency, quiet months. A synthetic set that is closer to them on these is more realistic in that narrow
sense; none of this validates any result about STC Bank customers.

Features are scale-free (they describe the shape of a series, not its size):
  sd_dlog         spread of the monthly log change
  ac1_dlog        lag-1 autocorrelation of the log change (negative = noise reverts, positive = momentum)
  tail30 / tail70 share of months with a log change beyond +-0.30 / +-0.70
  zero_share      share of months with no flow
  cv_level        coefficient of variation of the level
  skew_dlog       skew of the log change
  max_drop        largest single-month log fall
  ratio_min_mean  lowest month as a share of the mean

What was and was not fitted
  Nothing in generator v2 was fitted to these panels. After seeing that v1's spread was 5-8x below both, the two v2
  noise regimes ("moderate", "high") were chosen as a range between v1 and the real panels, because the panels are
  not corporate bank inflows (Berka = individual accounts; UCI = one buyer's orders to a wholesaler, while a bank sees
  the sum over many payers) and cannot fix the absolute level. The comparison therefore shows where v1 and v2 sit.
Three discriminator views (AUC 0.5 = the classifier cannot tell real from synthetic):
  all features        includes the volatility itself, which differs by design and dominates the result
  shape features      without sd_dlog and tail30
  volatility-matched  both sides restricted to series with sd_dlog in [0.15, 0.60], shape features only: given the
                      same variability, does the noise have a real-looking shape?
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score

from washeej import config

FEATURES = ["sd_dlog", "ac1_dlog", "tail30", "tail70", "zero_share", "cv_level", "skew_dlog", "max_drop", "ratio_min_mean"]
VOLATILITY = ["sd_dlog", "tail30"]
SHAPE = [f for f in FEATURES if f not in VOLATILITY]
MATCH_RANGE = (0.15, 0.60)
MIN_MONTHS = 12
BERKA = config.EXTERNAL / "berka_pkdd99" / "processed" / "berka_account_month_panel.csv"
UCI = config.EXTERNAL / "uci_online_retail_ii" / "processed" / "retail_customer_month_panel.csv"


def series_features(x: np.ndarray) -> dict | None:
    """Shape features of one monthly series, or None if it is too short or has no flow."""
    x = np.asarray(x, dtype=float)
    if len(x) < MIN_MONTHS or not (x > 0).any() or np.nanmean(x) <= 0:
        return None
    pos = x > 0
    both = pos[1:] & pos[:-1]
    d = np.log(x[1:][both] / x[:-1][both])
    if len(d) < 6:
        return None
    # lag-1 autocorrelation of consecutive changes (pairs of adjacent changes both defined)
    adj = both[1:] & both[:-1]
    full = np.full(len(x) - 1, np.nan)
    full[both] = d
    a, b = full[:-1][adj], full[1:][adj]
    ac1 = float(np.corrcoef(a, b)[0, 1]) if len(a) >= 5 and a.std() > 0 and b.std() > 0 else np.nan
    m = float(x.mean())
    return dict(sd_dlog=float(d.std(ddof=1)), ac1_dlog=ac1, tail30=float((np.abs(d) > 0.30).mean()), tail70=float((np.abs(d) > 0.70).mean()),
                zero_share=float((x <= 0).mean()), cv_level=float(x.std(ddof=1) / m), skew_dlog=float(stats.skew(d)),
                max_drop=float(d.min()), ratio_min_mean=float(x.min() / m))


def panel_features(df: pd.DataFrame, entity: str, month: str, value: str, min_active: float = 0.7) -> pd.DataFrame:
    """One feature row per entity: months are filled in between the entity's first and last month (a missing month is
    a zero month); entities with fewer than MIN_MONTHS months or fewer than `min_active` months with flow are dropped."""
    rows = []
    for e, g in df.groupby(entity):
        s = g.set_index(month)[value].astype(float)
        s = s.groupby(level=0).sum()
        full = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"), fill_value=0.0)
        if len(full) < MIN_MONTHS or (full > 0).mean() < min_active:
            continue
        f = series_features(full.to_numpy())
        if f:
            rows.append(dict(entity=e, **f))
    return pd.DataFrame(rows, columns=["entity", *FEATURES])


def discriminator_auc(real: pd.DataFrame, synth: pd.DataFrame, features: list[str] | None = None, seed: int = 0, n_max: int = 1500) -> dict:
    """Cross-validated AUC of a gradient-boosted classifier that tells real from synthetic series. 0.5 = cannot tell."""
    feats = features or FEATURES
    n = min(len(real), len(synth), n_max)
    r = real.sample(n, random_state=seed)[feats]
    s = synth.sample(n, random_state=seed + 1)[feats]
    X = pd.concat([r, s]).fillna(0.0).to_numpy()
    y = np.r_[np.ones(n), np.zeros(n)]
    clf = GradientBoostingClassifier(n_estimators=120, max_depth=3, random_state=seed)
    p = cross_val_predict(clf, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=seed), method="predict_proba")[:, 1]
    clf.fit(X, y)
    imp = dict(sorted(zip(feats, clf.feature_importances_.round(3)), key=lambda kv: -kv[1])[:4])
    return dict(n_each=int(n), auc=round(float(roc_auc_score(y, p)), 3), top_features=imp)


# ============================================================================================ loaders
def real_berka() -> pd.DataFrame:
    d = pd.read_csv(BERKA, usecols=["account_id", "month", "inflow"])
    d["month"] = pd.PeriodIndex(d.month, freq="M")
    return panel_features(d, "account_id", "month", "inflow")


def real_uci() -> pd.DataFrame:
    d = pd.read_csv(UCI, usecols=["customer_id", "month", "gross_sales"])
    d["month"] = pd.PeriodIndex(d.month, freq="M")
    return panel_features(d, "customer_id", "month", "gross_sales")


def synthetic_features(datasets: str | list[str], healthy_only: bool = True, measure: str = "inflow_amount") -> pd.DataFrame:
    """Features of the synthetic customers' monthly money in, pooled over one or more datasets.
    Healthy = customers whose scenario is not a decline, distress or recovery case."""
    out = []
    for dataset in ([datasets] if isinstance(datasets, str) else datasets):
        mo = pd.read_parquet(config.SYNTH / dataset / "public" / "monthly.parquet", columns=["customer_id", "month", measure])
        truth = pd.read_parquet(config.SYNTH / dataset / "hidden" / "truth_hidden.parquet")
        if healthy_only:
            bad = {f"S0{i}" for i in range(1, 10)} | {"S15", "S16", "S14"}
            mo = mo[mo.customer_id.isin(set(truth[~truth.scenario_id.isin(bad)].customer_id))]
        mo["month"] = pd.PeriodIndex(mo.month, freq="M")
        f = panel_features(mo, "customer_id", "month", measure, min_active=0.0)
        out.append(f.assign(entity=dataset + ":" + f.entity.astype(str)))
    return pd.concat(out, ignore_index=True)


def summarise(f: pd.DataFrame) -> dict:
    return {k: dict(median=round(float(f[k].median()), 3), p25=round(float(f[k].quantile(.25)), 3), p75=round(float(f[k].quantile(.75)), 3))
            for k in FEATURES} | {"n_series": int(len(f))}


def run_stats(synth: dict[str, str]) -> dict:
    out = {"Berka (real, Czech retail accounts)": summarise(real_berka()),
           "UCI Online Retail II (real, UK wholesale customers)": summarise(real_uci())}
    for label, ds in synth.items():
        out[label] = summarise(synthetic_features(ds))
    return out


def _match(f: pd.DataFrame) -> pd.DataFrame:
    return f[f.sd_dlog.between(*MATCH_RANGE)]


def _views(rf: pd.DataFrame, sf: pd.DataFrame, seed: int) -> dict:
    out = dict(all_features=discriminator_auc(rf, sf, FEATURES, seed), shape_features=discriminator_auc(rf, sf, SHAPE, seed))
    mr, ms = _match(rf), _match(sf)
    out["volatility_matched"] = (discriminator_auc(mr, ms, SHAPE, seed) | dict(n_real=int(len(mr)), n_synth=int(len(ms)))) if min(len(mr), len(ms)) >= 60         else dict(auc=None, n_real=int(len(mr)), n_synth=int(len(ms)), note="too few series in the matched range")
    return out


def run_discriminate(synth: dict[str, str | list[str]], seed: int = 0) -> dict:
    reals = {"Berka": real_berka(), "UCI": real_uci()}
    res = {}
    for sl, ds in synth.items():
        sf = synthetic_features(ds)
        for rl, rf in reals.items():
            res[f"{rl} vs {sl}"] = _views(rf, sf, seed)
    # reference: two real sources against each other shows how far apart real data can be
    res["Berka vs UCI (two real sources)"] = _views(reals["Berka"], reals["UCI"], seed)
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["stats", "discriminate"])
    ap.add_argument("--v1", default=",".join(f"team_bench_s{k}" for k in range(1001, 1006)))
    ap.add_argument("--v2", default="team_v2_dev")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    v1 = a.v1.split(",")
    synth = {"v1 synthetic (healthy)": v1, "v2 moderate noise (healthy)": a.v2, "v2 high noise (healthy)": a.v2 + "_high"}
    res = run_stats(synth) if a.cmd == "stats" else run_discriminate(synth)
    res["label"] = config.SYNTHETIC_LABEL + " vs real foreign data (not Saudi, not corporate banking)"
    text = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out:
        (config.RESULTS / "phase_c").mkdir(parents=True, exist_ok=True)
        (config.RESULTS / "phase_c" / a.out).write_text(text, encoding="utf-8")
    print(text)

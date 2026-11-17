"""Customer-specific expected ranges (baselines) behind one interface.

Every method models y = log(weekly value + c) for one customer x measure series, fitted only on weeks
up to the customer's fit end, and predicts the following weeks. The band width sigma is estimated
out of sample (rolling origin: refit without the last 52 training weeks, predict them) because
in-sample residuals understate forecast error.

Methods
  lag52         same week last year + recent growth (simple baseline; always reported)
  greg          per-customer OLS: trend + annual Fourier + salary week (Gregorian-only; always reported)
  lag52_hijri   lag52 + correction for how Hijri events / salary weeks moved between the two years;
                correction coefficients pooled per sector x measure
  pooled_greg   customer level, damped trend and amplitude x a sector seasonal profile learnt by
                pooling all customers of the sector (Gregorian features only: ablation)
  pooled_hijri  same, profile includes Hijri features  (WASHEEJ candidate)
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

from washeej.calendar import GREG_FEATURES, HIJRI_FEATURES, weekly_features

METHODS = ("lag52", "greg", "lag52_hijri", "pooled_greg", "pooled_hijri")
DETECT_MEASURES = ("collections_total", "pos_collections", "transfer_collections")
DIFF_FEATS = HIJRI_FEATURES + ["sal", "sal_next"]


@dataclass(frozen=True)
class FitConfig:
    fit_end: str = "2024-07-06"      # last training day; test year starts the next day
    train_weeks: int = 156           # use at most 3 years of history
    min_weeks: int = 12              # below this, no baseline (insufficient history)
    floor_frac: float = 0.25         # c = floor_frac x median positive training value
    beta_shrink: float = 0.7         # shrink customer seasonal amplitude toward the sector's (1.0)
    trend_damp: float = 0.5          # damp extrapolated trend
    sigma_floor: float = 0.05


def _ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def _robust_sd(r) -> float:
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) < 4:
        return np.nan
    return 1.4826 * np.median(np.abs(r - np.median(r)))


def prepare(panel: pd.DataFrame, customers: pd.DataFrame, cfg: FitConfig,
            measures=DETECT_MEASURES) -> pd.DataFrame:
    """Long frame with y, features, per-customer fit end and training flag."""
    p = panel[panel.measure.isin(measures)].copy()
    p = p.merge(customers[["customer_id", "sector", "onboard_date"]], on="customer_id", how="left")
    feats = weekly_features(sorted(p.week_start.unique()))
    p = p.merge(feats, left_on="week_start", right_index=True, how="left")
    fit_end = pd.Timestamp(cfg.fit_end)
    first = p.groupby(["customer_id", "measure"]).week_start.transform("min")
    # late onboarders: fit on their first `min_weeks` weeks, predict afterwards
    p["fit_end"] = np.maximum(fit_end, first + pd.Timedelta(weeks=cfg.min_weeks) - pd.Timedelta(days=1))
    p["train"] = (p.week_start <= p.fit_end) & (p.week_start > p.fit_end - pd.Timedelta(weeks=cfg.train_weeks))
    med = p[p.train & (p.value_sar > 0)].groupby(["customer_id", "measure"]).value_sar.median()
    p["c"] = p.set_index(["customer_id", "measure"]).index.map(med).to_numpy(dtype=float) * cfg.floor_frac
    p["c"] = p["c"].fillna(1.0).clip(lower=1.0)
    p["y"] = np.log(p.value_sar + p.c)
    p["t"] = (p.week_start - pd.Timestamp("2021-07-04")).dt.days / 365.25
    return p.sort_values(["customer_id", "measure", "week_start"]).reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# Sector-level pooled quantities (fitted on training weeks only)
# ---------------------------------------------------------------------------------------------
def sector_profiles(p: pd.DataFrame, feats: list[str]) -> dict:
    out = {}
    tr = p[p.train]
    for (sector, measure), g in tr.groupby(["sector", "measure"]):
        zs, Xs = [], []
        for _, s in g.groupby("customer_id"):
            if len(s) < 52:
                continue
            X0 = np.column_stack([np.ones(len(s)), s.t])
            z = s.y.to_numpy() - X0 @ _ols(X0, s.y.to_numpy())
            zs.append(z)
            Xs.append(s[feats].to_numpy())
        if not zs:
            continue
        X = np.vstack(Xs)
        X = np.column_stack([np.ones(len(X)), X])
        out[(sector, measure)] = _ols(X, np.concatenate(zs))[1:]
    return out


def diff_coefficients(p: pd.DataFrame) -> dict:
    out = {}
    tr = p[p.train].copy()
    key = tr.set_index(["customer_id", "measure", "week_start"]).y
    lagidx = pd.MultiIndex.from_arrays([tr.customer_id, tr.measure, tr.week_start - pd.Timedelta(weeks=52)])
    tr["y52"] = key.reindex(lagidx).to_numpy()
    lagf = weekly_features(tr.week_start - pd.Timedelta(weeks=52))
    for f in DIFF_FEATS:
        tr[f"d_{f}"] = tr[f].to_numpy() - lagf[f].to_numpy()
    tr = tr.dropna(subset=["y52"])
    tr["dy"] = tr.y - tr.y52
    tr["dy"] -= tr.groupby(["customer_id", "measure"]).dy.transform("mean")   # remove customer growth
    for (sector, measure), g in tr.groupby(["sector", "measure"]):
        X = g[[f"d_{f}" for f in DIFF_FEATS]].to_numpy()
        X = X - X.mean(axis=0)
        out[(sector, measure)] = _ols(X, g.dy.to_numpy())
    return out


# ---------------------------------------------------------------------------------------------
# Per-series fit/predict. `hist` = all weeks of the series with week <= the prediction weeks;
# `tr` = training rows; `te` = rows to predict. Return yhat for te (NaN = method cannot predict).
# ---------------------------------------------------------------------------------------------
def _lag52(hist, tr, te, ctx, cfg, hijri: bool):
    ylag = hist.set_index("week_start").y.reindex(te.week_start - pd.Timedelta(weeks=52)).to_numpy()
    ytr = tr.y.to_numpy()
    g = ytr[-52:].mean() - ytr[-104:-52].mean() if len(ytr) >= 104 else 0.0
    yhat = ylag + g
    if hijri:
        gam = ctx["diff"].get((te.sector.iloc[0], te.measure.iloc[0]))
        if gam is not None:
            lagf = weekly_features(te.week_start - pd.Timedelta(weeks=52))
            d = np.column_stack([te[f].to_numpy() - lagf[f].to_numpy() for f in DIFF_FEATS])
            yhat = yhat + d @ gam
    return yhat


def _greg(hist, tr, te, ctx, cfg):
    if len(tr) < 52:
        return np.full(len(te), np.nan)
    X = np.column_stack([np.ones(len(tr)), tr.t] + [tr[f] for f in GREG_FEATURES])
    b = _ols(X, tr.y.to_numpy())
    Xt = np.column_stack([np.ones(len(te)), te.t] + [te[f] for f in GREG_FEATURES])
    return Xt @ b


def _pooled(hist, tr, te, ctx, cfg, key):
    prof = ctx[key].get((te.sector.iloc[0], te.measure.iloc[0]))
    feats = ctx[key + "_feats"]
    s_tr = tr[feats].to_numpy() @ prof if prof is not None else np.zeros(len(tr))
    s_te = te[feats].to_numpy() @ prof if prof is not None else np.zeros(len(te))
    y = tr.y.to_numpy()
    t = tr.t.to_numpy()
    if len(tr) >= 52 and np.var(s_tr) > 1e-8:
        X = np.column_stack([np.ones(len(tr)), t, s_tr])
        beta_raw = _ols(X, y)[2]
        beta = float(np.clip(1 + cfg.beta_shrink * (beta_raw - 1), 0.3, 2.5))
    else:
        beta = 1.0
    d = y - beta * s_tr
    if len(tr) >= 26:
        last = slice(max(0, len(d) - 104), len(d))
        X = sm.add_constant(t[last])
        fit = sm.RLM(d[last], X, M=sm.robust.norms.HuberT()).fit()
        a, b = fit.params
    else:
        a, b = float(np.median(d)), 0.0
    t_end = t[-1]
    trend = a + b * t_end + cfg.trend_damp * b * (te.t.to_numpy() - t_end)
    return trend + beta * s_te


def _fit_predict(method, hist, tr, te, ctx, cfg):
    if method == "lag52":
        return _lag52(hist, tr, te, ctx, cfg, hijri=False)
    if method == "lag52_hijri":
        return _lag52(hist, tr, te, ctx, cfg, hijri=True)
    if method == "greg":
        return _greg(hist, tr, te, ctx, cfg)
    if method == "pooled_greg":
        return _pooled(hist, tr, te, ctx, cfg, "prof_greg")
    if method == "pooled_hijri":
        return _pooled(hist, tr, te, ctx, cfg, "prof_hijri")
    raise ValueError(method)


def build_context(p: pd.DataFrame, methods) -> dict:
    ctx = {}
    if "lag52_hijri" in methods:
        ctx["diff"] = diff_coefficients(p)
    if "pooled_greg" in methods:
        ctx["prof_greg"], ctx["prof_greg_feats"] = sector_profiles(p, GREG_FEATURES), GREG_FEATURES
    if "pooled_hijri" in methods:
        f = GREG_FEATURES + HIJRI_FEATURES
        ctx["prof_hijri"], ctx["prof_hijri_feats"] = sector_profiles(p, f), f
    return ctx


def predict(p: pd.DataFrame, method: str, cfg: FitConfig = FitConfig(), ctx: dict | None = None) -> pd.DataFrame:
    """Expected values for every week after each series' fit end. Columns:
    customer_id, measure, sector, week_start, value_sar, expected_sar, lower_sar, y, yhat, sigma, history_weeks, method"""
    ctx = ctx if ctx is not None else build_context(p, [method])
    rows = []
    for (cid, m), s in p.groupby(["customer_id", "measure"], sort=False):
        tr = s[s.train]
        te = s[s.week_start > s.fit_end]
        if len(tr) < cfg.min_weeks or te.empty:
            continue
        yhat = _fit_predict(method, s, tr, te, ctx, cfg)
        # out-of-sample sigma by rolling origin
        if len(tr) >= 104:
            tr0, te0 = tr.iloc[:-52], tr.iloc[-52:]
            r = te0.y.to_numpy() - _fit_predict(method, s[s.week_start <= tr0.week_start.max() + pd.Timedelta(weeks=52)], tr0, te0, ctx, cfg)
            sigma = _robust_sd(r)
        else:
            r = tr.y.to_numpy() - _fit_predict(method, s, tr, tr, ctx, cfg)
            sigma = _robust_sd(r) * 1.5
        sigma = max(sigma if np.isfinite(sigma) else 0.3, cfg.sigma_floor)
        c = s.c.iloc[0]
        out = te[["customer_id", "measure", "sector", "week_start", "value_sar", "y", "event"]].copy()
        out["yhat"] = yhat
        out["sigma"] = sigma
        out["expected_sar"] = np.maximum(np.exp(yhat) - c, 0)
        out["lower_sar"] = np.maximum(np.exp(yhat - 1.0 * sigma) - c, 0)
        out["history_weeks"] = len(tr)
        rows.append(out)
    res = pd.concat(rows, ignore_index=True)
    res = res[np.isfinite(res.yhat)].reset_index(drop=True)   # weeks the method cannot predict (e.g. no lag-52 value)
    res["method"] = method
    res["z"] = (res.y - res.yhat) / res.sigma
    return res

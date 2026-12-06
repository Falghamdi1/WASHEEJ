"""Program Stage 2: the two models (protocol docs/program/02_Stage2_Protocol.md sections 4.2, 4.3, 4.6). SYNTHETIC DATA ONLY.
Fitting code only: nothing here reads hidden truth. Callers pass feature rows and targets built by eval/s2_labels.py.

Coefficients and importances are ASSOCIATIONS in synthetic data, never causes. A score is not a probability until
calibrated, and no probability is shown on the RM screen (D-2, D-3). Settings not fixed in the protocol (recorded here, before
any score): LightGBM is unweighted (thresholds are matched on the false-positive budget, so only the ranking matters);
logistic regression follows eval/phase4_candidates.make('lr') (balanced classes, L2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, early_stopping
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from eval import event_features as F

SEED = 20261206
LR_C = (0.01, 0.1, 1.0)
LEAVES = (7, 15)
# risk rises as the value FALLS (-1), or as it RISES (+1); every other column is unconstrained (protocol 4.3)
MONOTONE = {"inflow_ratio": -1, "inflow_ratio_3m": -1, "payer_count_ratio": -1, "bal_mean_ratio": -1,
            "months_below_expected": 1, "own_out_ratio": 1}
RATIO_NEUTRAL = {c: 1.0 for c in F.ALL if c.endswith("_ratio") and c not in ("collections_ratio", "card_ratio", "inflow_ratio", "outflow_ratio")}
GROUPS = {**{k: v for k, v in F.CATEGORIES.items() if k != "card_sales"},
          "monthly_flow": ["inflow_ratio", "outflow_ratio", "m_balance_ratio", "headcount_ratio", "payroll_amt_ratio", "m_own_ratio", "card_ratio"],
          "trend": ["inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "months_below_expected", "inflow_vol_12m"],
          "products": ["products_held_change_12m"],
          "coverage": ["months_received_12m", "prev_month_late", "prev_month_missing"]}


def lr_matrix(f: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Neutral value for a missing indicator plus one missing flag per group (never zero activity, never dropped silently)."""
    X = f[cols].copy()
    for c in cols:
        X[c] = X[c].fillna(RATIO_NEUTRAL.get(c, 1.0 if c in ("inflow_ratio_own", "inflow_ratio_3m") else 0.0))
    for g, members in GROUPS.items():
        present = [c for c in members if c in cols]
        if present:
            X[f"miss_{g}"] = f[present].isna().any(axis=1).astype(float)
    return X


def fit_lr(f: pd.DataFrame, y, cols: list[str], C: float) -> object:
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, class_weight="balanced", max_iter=2000)).fit(lr_matrix(f, cols), y)


def lr_score(model, f: pd.DataFrame, cols: list[str]) -> np.ndarray:
    return model.predict_proba(lr_matrix(f, cols))[:, 1]


def lr_coefficients(model, f: pd.DataFrame, cols: list[str]) -> pd.Series:
    names = list(lr_matrix(f.head(5), cols).columns)
    return pd.Series(model[-1].coef_[0], index=names).sort_values(key=np.abs, ascending=False)


def time_split(month: pd.Series, dataset: pd.Series, months: int = 6) -> np.ndarray:
    """True for the LAST `months` calendar months of each dataset: the early-stopping set is later in time than the fit set."""
    last = month.groupby(dataset).transform("max")
    return (month > last - pd.DateOffset(months=months)).to_numpy()


def fit_lgbm(f: pd.DataFrame, y, cols: list[str], leaves: int, stop: np.ndarray) -> LGBMClassifier:
    """`stop` marks the time-split rows used only for early stopping (protocol 4.3). The rest fit the trees."""
    y = np.asarray(y)
    m = LGBMClassifier(objective="binary", learning_rate=0.05, num_leaves=leaves, min_child_samples=200, colsample_bytree=0.8,
                       reg_lambda=1.0, n_estimators=1000, deterministic=True, force_row_wise=True, n_jobs=1, random_state=SEED,
                       monotone_constraints=[MONOTONE.get(c, 0) for c in cols], verbose=-1)
    return m.fit(f.loc[~stop, cols], y[~stop], eval_X=f.loc[stop, cols], eval_y=y[stop], callbacks=[early_stopping(50, verbose=False)])


def lgbm_score(model, f: pd.DataFrame, cols: list[str]) -> np.ndarray:
    return model.predict_proba(f[cols])[:, 1]


def lgbm_importance(model, cols: list[str]) -> pd.Series:
    return pd.Series(model.booster_.feature_importance("gain"), index=cols).sort_values(ascending=False)


def collinearity(f: pd.DataFrame, cols: list[str]) -> dict:
    """Reported, not acted on: pairs with |r| > 0.8 and columns with VIF > 10 (neutral-filled, constants skipped)."""
    X = lr_matrix(f, cols)[cols]
    X = X.loc[:, X.std() > 0]
    r = X.corr().to_numpy()
    names = list(X.columns)
    pairs = [(names[i], names[j], round(float(r[i, j]), 3)) for i in range(len(names)) for j in range(i + 1, len(names)) if abs(r[i, j]) > 0.8]
    vif = dict(zip(names, np.diag(np.linalg.pinv(r))))
    return dict(pairs=pairs, vif_over_10={k: round(float(v), 1) for k, v in vif.items() if v > 10}, constant=[c for c in cols if c not in names])


def calibrator(kind: str, p_oof: np.ndarray, y: np.ndarray):
    """Platt (logistic regression) or isotonic, fitted on out-of-fold development scores. INTERNAL: never shown on screen."""
    if kind == "platt":
        z = np.log(np.clip(p_oof, 1e-6, 1 - 1e-6) / (1 - np.clip(p_oof, 1e-6, 1 - 1e-6)))[:, None]
        m = LogisticRegression(C=1e6, max_iter=1000).fit(z, y)
        return lambda p: m.predict_proba(np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))[:, None])[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p_oof, y)
    return lambda p: iso.predict(p)


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))

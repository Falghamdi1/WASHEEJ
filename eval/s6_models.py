"""Program Stage 6: the two candidate scorers (protocol docs/program/21_Stage6_Protocol.md section 2, Amendment B1).
SYNTHETIC DATA ONLY. Neither scorer reads a label, a role, an onset date or any hidden field: both are unsupervised.

S6-C  CUSUM on the customer's own monthly series. z = sign * (x - centre) / s, s = 1.4826 * MAD of the customer's own
      EARLIER values of that series (floor 0.05); S_t = max(0, S_{t-1} - z_t - k). A missing value leaves S unchanged
      (never read as zero). Fewer than 6 earlier values: no score for that series. Row score = max over series.
S6-I  Isolation Forest per bank, fitted without labels. Missing values are filled with the TRAINING median and flagged
      by one indicator column per feature; a column with no training value is dropped. Score = -score_samples; a row
      with every model column missing gets no score (Amendment B2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

# series -> (neutral centre, sign). sign -1: risk rises as the value falls; +1: risk rises as the value rises.
# Centres per Amendment B1: inflow_ratio is sector-adjusted (ratio minus the sector's same-month median), neutral 0.
SERIES = {"inflow_ratio": (0.0, -1), "payer_count_ratio": (1.0, -1), "bal_mean_ratio": (1.0, -1), "own_out_ratio": (1.0, +1)}
K_GRID = (0.25, 0.5, 1.0)
MAX_FEATURES_GRID = (0.5, 1.0)
MIN_EARLIER, MAD_SCALE, S_FLOOR = 6, 1.4826, 0.05
IF_PARAMS = dict(n_estimators=200, max_samples=256, contamination="auto", random_state=20261217, n_jobs=1)
FORBIDDEN = ("role", "onset", "scenario_id", "y_e2", "y30", "y60", "y90")


def cusum_series(x: np.ndarray, centre: float, sign: int, k: float) -> np.ndarray:
    """One customer's CUSUM path for one series (months in order). NaN where the series has no score yet."""
    out = np.full(len(x), np.nan)
    s_val, hist = 0.0, []
    for t, v in enumerate(x):
        if np.isnan(v):                                            # missing month: S unchanged, never zero activity
            if len(hist) >= MIN_EARLIER:
                out[t] = s_val
            continue
        if len(hist) >= MIN_EARLIER:
            h = np.asarray(hist)
            s = max(MAD_SCALE * float(np.median(np.abs(h - np.median(h)))), S_FLOOR)
            z = (-sign) * (v - centre) / s                         # negative when risk rises
            s_val = max(0.0, s_val - z - k)
            out[t] = s_val
        hist.append(v)                                             # only EARLIER values enter the scale
    return out


def cusum_table(ft: pd.DataFrame, k: float) -> pd.DataFrame:
    """customer_id, month, cusum: one row per received customer-month of a feature table (eval.s2_features.table)."""
    d = ft[ft.received].sort_values(["customer_id", "month"], kind="mergesort")
    cols = [c for c in SERIES if c in d.columns]
    score = np.full(len(d), np.nan)
    cust = d.customer_id.to_numpy()
    starts = np.flatnonzero(np.r_[True, cust[1:] != cust[:-1]])
    ends = np.r_[starts[1:], len(d)]
    vals = {c: d[c].to_numpy(float) for c in cols}
    for a, b in zip(starts, ends):
        paths = [cusum_series(vals[c][a:b], *SERIES[c], k) for c in cols]
        if paths:
            st = np.vstack(paths)
            ok = ~np.isnan(st).all(axis=0)
            score[a:b][ok] = np.nanmax(st[:, ok], axis=0)
    return pd.DataFrame(dict(customer_id=d.customer_id.to_numpy(), month=d.month.to_numpy(), cusum=score))


class IForest:
    """Fitted on training rows only; the medians used to fill gaps are frozen with the model."""

    def __init__(self, cols: list[str], max_features: float):
        self.cols, self.max_features = list(cols), max_features

    def _x(self, df: pd.DataFrame) -> np.ndarray:
        x = df[self.cols].astype(float)
        miss = x.isna().astype(float).add_suffix("__missing")
        return pd.concat([x.fillna(self.medians), miss], axis=1).to_numpy()

    def fit(self, tr: pd.DataFrame) -> "IForest":
        med = tr[self.cols].astype(float).median()
        self.cols = [c for c in self.cols if pd.notna(med[c])]        # a column with no training value cannot be filled
        self.medians = med[self.cols]
        self.model = IsolationForest(max_features=self.max_features, **IF_PARAMS).fit(self._x(tr))
        return self

    def score(self, df: pd.DataFrame) -> np.ndarray:
        """NaN (no score) where every model column is missing (Amendment B2): absence of data is not read as unusual."""
        s = -self.model.score_samples(self._x(df))
        return np.where(df[self.cols].isna().all(axis=1).to_numpy(), np.nan, s)

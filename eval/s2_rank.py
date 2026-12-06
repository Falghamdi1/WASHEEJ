"""Program Stage 2: ranking of open cases, question R (protocol 02_Stage2_Protocol.md section 1.1). SYNTHETIC DATA ONLY.

The model ONLY reorders the cases S0 has already opened; it never adds or removes one, so the false-positive count is S0's
by construction. Today's order is the product's (washeej/api/server.py: concern level, then priority_sar, then case id).
A top-k metric counts only units (RM portfolio x month) with MORE than k open cases; the number of eligible units is reported.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LEVELS = ["normal", "contextual_change", "inconclusive", "monitor", "early_warning", "high_priority"]
LEVEL_RANK = {lv: i for i, lv in enumerate(LEVELS)}          # equal to washeej.api.server.LEVEL_RANK (tests/test_s2_harness.py)
UNIT = ["dataset", "rm_id", "month"]


def today_order(df: pd.DataFrame) -> pd.DataFrame:
    """Position 1 = first in the product's list: higher concern level, then larger priority_sar, then case key."""
    d = df.assign(_r=df.concern.map(LEVEL_RANK).fillna(0), _p=df.priority.fillna(0), _k=df.dataset + ":" + df.customer_id)
    d = d.sort_values(["_r", "_p", "_k"], ascending=[False, False, True], kind="mergesort")
    return df.assign(pos_today=d.groupby(UNIT).cumcount().add(1).reindex(df.index))


def model_order(df: pd.DataFrame, score: str, within_level: bool = False) -> pd.DataFrame:
    """Position by model score (ties: today's order). within_level=True is K5: the concern level still decides first."""
    d = today_order(df)
    d = d.assign(_r=d.concern.map(LEVEL_RANK).fillna(0) if within_level else 0, _s=d[score], _t=d.pos_today)
    d = d.sort_values(["_r", "_s", "_t"], ascending=[False, False, True], kind="mergesort")
    return df.assign(pos_today=d.pos_today, pos_model=d.groupby(UNIT).cumcount().add(1).reindex(df.index))


def same_cases(before: pd.DataFrame, after: pd.DataFrame) -> bool:
    """Test 6: reordering never adds or removes an open case."""
    key = lambda x: sorted(zip(x.dataset, x.customer_id, x.month))
    return key(before) == key(after)


def precision_at_k(df: pd.DataFrame, pos_col: str, positive: str, k: int) -> pd.DataFrame:
    """One row per eligible unit (more than k open cases): hits in the top k and precision at k."""
    n = df.groupby(UNIT).size().rename("n_open")
    d = df.join(n, on=UNIT)
    d = d[d.n_open > k]
    hit = d[d[pos_col] <= k].groupby(UNIT)[positive].sum().rename("hits")
    out = d[UNIT + ["n_open"]].drop_duplicates().set_index(UNIT).join(hit).fillna({"hits": 0})
    out["precision"] = out.hits / k
    return out.reset_index()


def average_precision(df: pd.DataFrame, pos_col: str, positive: str, by=("dataset", "month")) -> pd.Series:
    """Average precision of the ranking of each bank-month's open cases (rank pooled over RM portfolios by position)."""
    res = {}
    for key, g in df.groupby(list(by)):
        g = g.sort_values(pos_col, kind="mergesort")
        y = g[positive].to_numpy(float)
        if y.sum() == 0:
            continue
        prec = np.cumsum(y) / np.arange(1, len(y) + 1)
        res[key] = float((prec * y).sum() / y.sum())
    return pd.Series(res, name="ap")


def paired_bootstrap(a: pd.DataFrame, b: pd.DataFrame, cluster: str, value: str, n: int = 2000, seed: int = 20261206) -> dict:
    """Paired difference b - a of the mean of `value` over eligible units, resampling whole clusters (an RM portfolio in a
    dataset, so every month of a customer stays together). 95% percentile interval."""
    m = a.merge(b, on=UNIT, suffixes=("_a", "_b"))
    m["d"] = m[f"{value}_b"] - m[f"{value}_a"]
    g = m.groupby(cluster if cluster in m else f"{cluster}_a").d.agg(["sum", "count"])      # a cluster column shared by both frames is suffixed
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (n, len(g)))
    s, c = g["sum"].to_numpy()[idx].sum(1), g["count"].to_numpy()[idx].sum(1)
    boot = s / c
    return dict(diff=float(m.d.mean()), ci95=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                units=int(len(m)), clusters=int(len(g)))

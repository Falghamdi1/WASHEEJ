"""High-specificity signs (X1, X2, X3), for evaluation only. SYNTHETIC DATA.

  X1  payroll headcount down 15% or more, and by at least 2 people
  X2  two or more service complaints or failures in 90 days
  X3  an exit, outside-offer or price-negotiation note in 90 days (read by WASHEEJ's Arabic rule reader)
Defined in deliverables/early_detection_impl/00_Protocol.md and measured in 01_Results.md. Walk-forward: the value for data month t
uses only data up to month t, and a month whose feed was not received is unknown, never zero.

This module is NOT part of the product. Candidate A (a REVIEW tier from these signs) failed its preregistered test and was not built;
candidate B (reassessment inside suppression) was rejected and its patch is kept in deliverables/early_detection_impl/rejected/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SIGNS = ("x1", "x2", "x3")
VARIANTS = {"X4": ("x1", "x2", "x3"), "X5": ("x1", "x2"), "X1": ("x1",), "X2": ("x2",), "X3": ("x3",)}
RISK_OR_PRICE = ("exit_signal", "external_offer", "price_negotiation")
COMPLAINTS = ("service_failure", "complaint")
MIN_BASE_EMPLOYEES, MIN_PEOPLE_DROP, HEADCOUNT_RATIO = 3, 2, 0.85
NOTE_WINDOW_DAYS = 90


def _note_counts(panel: pd.DataFrame, events: pd.DataFrame, intents) -> np.ndarray:
    """Number of notes with one of `intents` in the 90 days up to each customer-month's end."""
    out = np.zeros(len(panel), dtype=int)
    if events is None or events.empty:
        return out
    e = events[events.intent.isin(intents)].copy()
    e["event_date"] = pd.to_datetime(e.event_date)
    by = e.groupby("customer_id").event_date.apply(lambda s: np.sort(s.to_numpy())).to_dict()
    ends = (panel.month + pd.offsets.MonthEnd(0)).to_numpy()
    cids = panel.customer_id.to_numpy()
    for i in range(len(panel)):
        d = by.get(cids[i])
        if d is not None:
            out[i] = np.searchsorted(d, ends[i], side="right") - np.searchsorted(d, ends[i] - np.timedelta64(NOTE_WINDOW_DAYS, "D"), side="right")
    return out


def sign_panel(monthly: pd.DataFrame, events: pd.DataFrame, coverage: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per customer and data month with the three signs and the numbers behind them."""
    mo = monthly[["customer_id", "month", "payroll_employees"]].sort_values(["customer_id", "month"]).reset_index(drop=True)
    if coverage is not None:
        bad = coverage[coverage.status != "received"][["customer_id", "month"]].assign(_bad=True)
        mo = mo.merge(bad, on=["customer_id", "month"], how="left")
        mo.loc[mo._bad.fillna(False).astype(bool), "payroll_employees"] = np.nan
        mo = mo.drop(columns="_bad")
    g = mo.groupby("customer_id", sort=False).payroll_employees
    mo["base"] = g.transform(lambda s: s.shift(4).rolling(6, min_periods=4).median())     # months t-9..t-4
    mo["now"] = g.transform(lambda s: s.rolling(3, min_periods=3).mean())                 # months t-2..t
    drop = mo.base - mo.now
    mo["x1"] = ((mo.base >= MIN_BASE_EMPLOYEES) & (mo.now <= HEADCOUNT_RATIO * mo.base) & (drop >= MIN_PEOPLE_DROP)).fillna(False)
    mo["n_complaints"] = _note_counts(mo, events, COMPLAINTS)
    mo["n_risk_price"] = _note_counts(mo, events, RISK_OR_PRICE)
    mo["x2"] = mo.n_complaints >= 2
    mo["x3"] = mo.n_risk_price >= 1
    return mo


def variant_flags(panel: pd.DataFrame, variant: str = "X4") -> pd.Series:
    cols = VARIANTS[variant]
    return panel[list(cols)].any(axis=1)

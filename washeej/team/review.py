"""High-specificity signs and the REVIEW tier. SYNTHETIC DATA.

Three signs are rare in customers that are not declining and common before a customer moves business:
  X1  payroll headcount down 15% or more, and by at least 2 people     (payroll leaving the bank)
  X2  two or more service complaints or failures in 90 days
  X3  an exit, outside-offer or price-negotiation note in 90 days        (read by WASHEEJ's Arabic rule reader)
They are defined in deliverables/early_detection_impl/00_Protocol.md and measured in 01_Results.md. Walk-forward: the value for
data month t uses only data up to month t, and a month whose feed was not received is unknown, never zero.

Two uses, both OFF unless asked for:
  * B  `specific_sign_months` lets the detector reassess a customer inside its suppression window when a sign appears that was
       not present at the last alert (`TeamContext.reassess_on_specific`, env WASHEEJ_REASSESS=1).
  * A  `review_flags` is the REVIEW tier: a separate list for an RM to look at, never a warning, never a case.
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
SIGN_TEXT = {"x1": "Payroll headcount through the bank fell {change}% ({base} to {now} employees).",
             "x2": "{n} service complaints or failures in the last 90 days.",
             "x3": "{n} exit, outside-offer or price-negotiation note(s) in the last 90 days."}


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


def specific_sign_months(panel: pd.DataFrame, signs=SIGNS) -> dict[str, set]:
    """customer -> set of data months in which at least one of the signs is true (used by candidate B)."""
    f = panel[panel[list(signs)].any(axis=1)]
    return {cid: set(g.month) for cid, g in f.groupby("customer_id")}


def review_flags(panel: pd.DataFrame, variant: str = "X4") -> pd.DataFrame:
    """The REVIEW tier: the first data month in which each customer shows the variant's sign, with the evidence behind it.
    A REVIEW is a prompt for an RM to look; it is not a warning and not a case, and it says nothing about why."""
    flags = panel[variant_flags(panel, variant)]
    rows = []
    for cid, g in flags.groupby("customer_id"):
        r = g.sort_values("month").iloc[0]
        signs = [s for s in VARIANTS[variant] if bool(r[s])]
        lines = []
        if r.x1 and "x1" in signs:
            lines.append(SIGN_TEXT["x1"].format(change=round((r.now / r.base - 1) * 100, 1), base=int(round(r.base)), now=int(round(r.now))))
        if r.x2 and "x2" in signs:
            lines.append(SIGN_TEXT["x2"].format(n=int(r.n_complaints)))
        if r.x3 and "x3" in signs:
            lines.append(SIGN_TEXT["x3"].format(n=int(r.n_risk_price)))
        rows.append(dict(customer_id=cid, month=r.month, signs=signs, evidence=lines))
    return pd.DataFrame(rows, columns=["customer_id", "month", "signs", "evidence"])

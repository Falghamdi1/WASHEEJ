"""High-specificity signs used to evaluate candidates A and B (evaluation code only). SYNTHETIC DATA."""
import numpy as np
import pandas as pd
import pytest

from eval import early_signs as RV

MONTHS = pd.date_range("2024-11-01", periods=16, freq="MS")


def panel_for(headcount, notes=(), coverage=None):
    mo = pd.DataFrame({"customer_id": "C1", "month": MONTHS, "payroll_employees": np.asarray(headcount, dtype=float)})
    ev = pd.DataFrame(notes, columns=["customer_id", "event_date", "intent"]) if notes else pd.DataFrame(columns=["customer_id", "event_date", "intent"])
    return RV.sign_panel(mo, ev, coverage)


def x1(headcount):
    return panel_for(headcount).x1.to_numpy()


def test_a_headcount_drop_needs_fifteen_percent_and_two_people():
    assert x1([10] * 12 + [8, 8, 8, 8])[-1]                    # 10 to 8: -20%, 2 people
    assert not x1([10] * 12 + [9, 9, 9, 9])[-1]                # -10%
    assert not x1([4] * 12 + [3, 3, 3, 3])[-1]                 # one person leaving is turnover, not migration
    assert not x1([2] * 12 + [1, 1, 1, 1])[-1]                 # base below 3
    assert x1([88] * 12 + [60, 60, 60, 60])[-1]


def test_the_sign_waits_for_a_full_baseline_and_uses_only_the_past():
    p = x1([10] * 3 + [5] * 13)
    assert not p[:7].any()                                      # before month 7 there are fewer than 4 baseline months
    full = panel_for([10] * 12 + [8] * 4)
    cut = panel_for([10] * 12 + [8] * 4).iloc[:14]
    later_changed = panel_for([10] * 12 + [8, 8, 2, 2]).iloc[:14]
    assert full.x1.iloc[:14].equals(cut.x1) and full.x1.iloc[:14].equals(later_changed.x1)    # month t never sees months after t


def test_a_month_that_was_not_received_is_unknown_not_zero():
    cov = pd.DataFrame({"customer_id": "C1", "month": MONTHS, "status": ["received"] * 16})
    cov.loc[13:15, "status"] = "missing"
    p = panel_for([10] * 12 + [0, 0, 0, 0], coverage=cov)       # zeros in the missing months must not look like a drop
    assert not p.x1.iloc[13:].any()


def test_notes_count_in_the_trailing_ninety_days_by_the_reader_intent():
    notes = [("C1", "2025-12-03", "service_failure"), ("C1", "2025-12-20", "complaint"), ("C1", "2025-03-01", "complaint"),
             ("C1", "2025-12-28", "price_negotiation"), ("C1", "2025-12-29", "inquiry")]
    p = panel_for([10] * 16, notes).set_index("month")
    dec = p.loc["2025-12-01"]
    assert dec.n_complaints == 2 and bool(dec.x2)               # two in the 90 days; the March one is outside
    assert dec.n_risk_price == 1 and bool(dec.x3)
    assert p.loc["2025-04-01"].n_complaints == 1 and not p.loc["2025-04-01"].x2


def test_variants_are_fixed():
    assert RV.VARIANTS["X4"] == ("x1", "x2", "x3") and RV.VARIANTS["X5"] == ("x1", "x2") and RV.VARIANTS["X1"] == ("x1",)
    p = panel_for([10] * 12 + [8, 8, 8, 8], [("C1", "2026-01-03", "price_negotiation")])
    assert RV.variant_flags(p, "X4").iloc[-1] and not RV.variant_flags(panel_for([10] * 16), "X4").any()

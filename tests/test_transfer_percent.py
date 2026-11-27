"""Regression guard: the no-rise transfer item must NOT give its ratio as a percentage. SYNTHETIC DATA ONLY.

A `pct_of_baseline` value was tried (commit a876e5f) so that "74% of the baseline" would pass the evidence gate. The gate
reads a positive percentage as a rise, so FALSE claims such as "transfers rose 74%" passed too. It was reverted.
"""
from datetime import date

import pandas as pd
import pytest

from washeej.gate import _check_text
from washeej.team import tools as T


class Ctx:
    """Just enough of TeamContext for this one tool: monthly own-bank transfers and money in."""

    def __init__(self, usual: float, now: float):
        months = pd.date_range("2023-01-01", periods=24, freq="MS")
        self.rows = pd.DataFrame({"month": months, "own_transfer_out_other_banks": [usual] * 21 + [now] * 3,
                                  "inflow_amount": 100_000.0})

    def upto(self, cid, end):
        return self.rows


@pytest.fixture
def no_rise(monkeypatch):
    """Transfers to other banks fell from SAR 3,043 to SAR 2,248 a month (ratio 0.74)."""
    months = list(pd.date_range("2024-10-01", periods=3, freq="MS"))
    monkeypatch.setattr(T, "_months", lambda alert: (pd.Timestamp("2024-12-01"), months, None, None))
    monkeypatch.setattr(T, "_avg", lambda m, col, ms: float(m[col].iloc[-3:].mean()) if len(ms) == 3 else float(m[col].iloc[:21].mean()))
    monkeypatch.setattr(T, "_relationship_wide_trigger", lambda alert: True)

    class Alert:
        customer_id, as_of = "C-0001", date(2024, 12, 31)

    return T.transfer_destination_check(Ctx(3043, 2248), Alert())[0]


def failures(e, text: str) -> list[str]:
    out: list[str] = []
    _check_text(text, [e], "statement", out)
    return out


def test_no_rise_item_carries_the_ratio_but_no_percentage(no_rise):
    assert no_rise.direction == "against" and no_rise.values["ratio_to_baseline"] == 0.74
    assert "pct_of_baseline" not in no_rise.values


@pytest.mark.parametrize("claim", ["Transfers to other banks rose 74% against the baseline.",
                                   "ارتفعت التحويلات إلى البنوك الأخرى بنسبة 74%.",
                                   "زادت التحويلات إلى البنوك الأخرى %74.",
                                   "Transfers to other banks are 74% of the baseline."])   # true, but not a figure in the evidence
def test_the_ratio_written_as_a_percentage_is_blocked(no_rise, claim):
    assert failures(no_rise, claim)


def test_the_two_amounts_pass(no_rise):
    assert failures(no_rise, "Transfers to other banks average SAR 2,248 a month against a usual SAR 3,043.") == []

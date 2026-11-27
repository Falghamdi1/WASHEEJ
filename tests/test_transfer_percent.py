"""Where transfers to other banks have NOT risen, the tool also gives the ratio as a percentage, so a draft that writes it
passes the UNCHANGED gate. SYNTHETIC DATA ONLY.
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


def item(monkeypatch, usual: float, now: float):
    months = list(pd.date_range("2024-10-01", periods=3, freq="MS"))
    monkeypatch.setattr(T, "_months", lambda alert: (pd.Timestamp("2024-12-01"), months, None, None))
    monkeypatch.setattr(T, "_avg", lambda m, col, ms: float(m[col].iloc[-3:].mean()) if len(ms) == 3 else float(m[col].iloc[:21].mean()))
    monkeypatch.setattr(T, "_relationship_wide_trigger", lambda alert: True)

    class Alert:
        customer_id, as_of = "C-0001", date(2024, 12, 31)

    return T.transfer_destination_check(Ctx(usual, now), Alert())


def failures(e, text: str) -> list[str]:
    out: list[str] = []
    _check_text(text, [e], "statement", out)
    return out


SAID = "Transfers to other banks average SAR 2,248 a month, which is 74% of the baseline SAR 3,043."


def test_no_rise_item_gives_the_ratio_as_a_percentage(monkeypatch):
    e = item(monkeypatch, 3043, 2248)[0]
    assert e.direction == "against" and e.values["ratio_to_baseline"] == 0.74
    assert e.values["pct_of_baseline"] == 74                        # from the ROUNDED ratio, the number a draft computes
    assert "%" not in e.text.split("SAR")[0]                        # the template wording is not changed


def test_the_unchanged_gate_accepts_the_percentage_only_because_the_tool_supplied_it(monkeypatch):
    e = item(monkeypatch, 3043, 2248)[0]
    assert failures(e, SAID) == []
    old = e.model_copy(update={"values": {k: v for k, v in e.values.items() if k != "pct_of_baseline"}})
    assert failures(old, SAID) == ["statement: number 74 not found in cited evidence"]
    assert failures(e, SAID.replace("74%", "47%"))                  # any other percentage is still blocked
    assert failures(e, "Transfers fell 74% against the baseline.")  # and so is reading the level as a fall


def test_a_rise_gets_no_percentage(monkeypatch):
    """"2.5 times" must not become a citable "250", which a draft could state as "rose 250%"."""
    e = item(monkeypatch, 4000, 10_000)[0]
    assert e.direction == "for" and "pct_of_baseline" not in e.values


def test_no_baseline_amount_gets_no_percentage(monkeypatch):
    items = item(monkeypatch, 0, 0)
    assert items and "pct_of_baseline" not in items[0].values


@pytest.mark.parametrize("false_claim", ["Transfers to other banks rose 74% against the baseline.",
                                         "ارتفعت التحويلات إلى البنوك الأخرى بنسبة 74%.",
                                         "زادت التحويلات إلى البنوك الأخرى %74."])
def test_known_hole_a_false_rise_passes_because_of_the_percentage(monkeypatch, false_claim):
    """KNOWN HOLE, recorded and NOT wanted: the gate reads the positive level as a rise, so these FALSE claims pass.
    Without the key they are blocked. Open decision for the user; if it is closed, turn the first assert around."""
    e = item(monkeypatch, 3043, 2248)[0]
    assert failures(e, false_claim) == []
    old = e.model_copy(update={"values": {k: v for k, v in e.values.items() if k != "pct_of_baseline"}})
    assert failures(old, false_claim)

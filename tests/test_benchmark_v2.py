"""Phase C: v2 benchmark summaries (eval/benchmark_v2.py) on toy outcome tables. SYNTHETIC toy data only."""
import pandas as pd
import pytest

from eval import benchmark_v2 as B2


def _o(rows):
    return pd.DataFrame(rows, columns=["customer_id", "scenario", "any_fire", "hit_by_onset", "hit_by_onset_3m"])


def test_groups_cover_the_v2_scenarios():
    assert set(B2.DECLINE) == {"S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"}
    assert {"S10", "S11", "S12", "S13", "L01", "L11"} <= set(B2.NON_DECLINE) and "S09" not in B2.NON_DECLINE


def test_recall_by_strength_uses_the_hidden_extra_table():
    o = _o([("a", "S01", True, True, True), ("b", "S01", False, False, True), ("c", "S02", False, False, False), ("d", "S02", True, True, True)])
    extra = pd.DataFrame({"customer_id": list("abcd"), "strength": ["subtle", "subtle", "strong", "strong"]})
    r = B2.recall_by_strength(o, extra)
    assert r["subtle"]["by_onset"]["k"] == 1 and r["subtle"]["by_onset"]["n"] == 2
    assert r["strong"]["by_onset_3m"]["k"] == 1 and r["strong"]["by_onset_3m"]["n"] == 2


def test_false_alarms_by_lookalike_counts_each_mechanism():
    o = _o([("a", "L01", True, False, False), ("b", "L01", False, False, False), ("c", "L02", False, False, False), ("d", "S11", True, False, False)])
    r = B2.false_alarms_by_scenario(o)
    assert r["L01"]["k"] == 1 and r["L01"]["n"] == 2 and r["S11"]["k"] == 1 and r["L02"]["k"] == 0


def test_measured_precision_at_the_datasets_own_prevalence():
    o = _o([("a", "S01", True, True, True), ("b", "S09", True, False, False), ("c", "L01", True, False, False), ("d", "S11", False, False, False),
            ("e", "S11", False, False, False), ("f", "S02", False, False, False)])
    p = B2.measured_precision(o)
    assert p["flagged"] == 3 and p["precision_strict"]["k"] == 1                # only the declining customer counts
    assert p["precision_with_distress"]["k"] == 2 and p["prevalence"] == pytest.approx(2 / 6, abs=1e-3)

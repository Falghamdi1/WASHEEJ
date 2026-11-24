"""Experiment helpers of early detection v3 (eval/early_model.py). SYNTHETIC DATA ONLY."""
import pandas as pd
import pytest

from eval import early_eval as E
from eval import early_model as M

T = pd.Timestamp


def test_mcnemar_exact_known_values():
    assert M.mcnemar_exact(0, 0) == 1.0
    assert M.mcnemar_exact(5, 5) == 1.0
    assert M.mcnemar_exact(20, 0) == pytest.approx(2 / 2 ** 20)
    assert M.mcnemar_exact(3, 1) == pytest.approx(0.625)


def test_fires_from_threshold_and_three_month_suppression():
    s = pd.DataFrame(dict(dataset="d", customer_id="c", month=[T("2025-08-01"), T("2025-09-01"), T("2025-12-01")],
                          p=[0.9, 0.95, 0.99], y=0, role="healthy"))
    f = M.fires_from(s, 0.9)
    assert list(f.customer_id.unique()) == ["d:c"] and list(f.month) == [T("2025-08-01"), T("2025-12-01")]
    assert M.fires_from(s, 0.999).empty


def test_label_window_is_60_to_150_calendar_days_after_availability():
    onset = T("2026-06-01")
    lead = lambda m: E.lead_days(T(m), onset)
    assert lead("2026-03-01") == 61 and lead("2026-01-01") == 120 and lead("2025-12-01") == 151
    inside = [m for m in ("2025-12-01", "2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01") if 60 <= lead(m) <= 150]
    assert inside == ["2026-01-01", "2026-02-01", "2026-03-01"]

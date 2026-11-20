"""Phase C: realism statistics (eval/realism.py) on hand-computable toy series. SYNTHETIC toy data only."""
import numpy as np
import pandas as pd
import pytest

from eval import realism as R


def test_series_features_known_values():
    x = np.array([100.0, 200.0] * 6)                                          # 12 months
    f = R.series_features(x)
    d = np.log(2.0)
    assert f["sd_dlog"] == pytest.approx(np.std([d, -d] * 5 + [d], ddof=1))
    assert f["ac1_dlog"] == pytest.approx(-1.0, abs=0.35)                    # strongly mean-reverting
    assert f["tail30"] == 1.0 and f["tail70"] == 0.0 and f["zero_share"] == 0.0
    assert f["max_drop"] == pytest.approx(-d) and f["ratio_min_mean"] == pytest.approx(100 / 150)


def test_zero_months_are_counted_and_dropped_from_changes():
    f = R.series_features(np.array([100.0, 0.0, 110.0, 105.0, 0.0, 100.0, 95.0, 100.0, 98.0, 101.0, 100.0, 99.0]))
    assert f["zero_share"] == pytest.approx(2 / 12)
    assert np.isfinite(f["sd_dlog"])                                          # only consecutive positive months give a change


def test_series_too_short_or_dead_are_skipped():
    assert R.series_features(np.array([1.0, 2.0, 3.0])) is None
    assert R.series_features(np.zeros(12)) is None


def test_panel_features_selects_active_long_series():
    rows = []
    rng = np.random.default_rng(1)
    for e in range(5):
        for m in range(20):
            rows.append(dict(entity=e, month=pd.Period("2020-01") + m, value=100 * np.exp(rng.normal(0, 0.1))))
    rows += [dict(entity=99, month=pd.Period("2020-01") + m, value=50.0) for m in range(4)]     # too short
    f = R.panel_features(pd.DataFrame(rows), "entity", "month", "value")
    assert len(f) == 5 and set(R.FEATURES) <= set(f.columns)


def test_discriminator_auc_is_high_for_different_and_near_half_for_identical():
    rng = np.random.default_rng(0)
    a = pd.DataFrame({k: rng.normal(0, 1, 400) for k in R.FEATURES})
    b = pd.DataFrame({k: rng.normal(0, 1, 400) for k in R.FEATURES})
    c = pd.DataFrame({k: rng.normal(3, 1, 400) for k in R.FEATURES})
    same = R.discriminator_auc(a, b, seed=1)
    diff = R.discriminator_auc(a, c, seed=1)
    assert 0.4 < same["auc"] < 0.62 and diff["auc"] > 0.95

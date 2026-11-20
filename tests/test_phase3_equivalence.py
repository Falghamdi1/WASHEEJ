"""Phase 3 refactors must not change results: the vectorised monthly baselines and interaction trigger give
the same output as the Stage 2 reference code. SYNTHETIC DATA."""
import numpy as np
import pandas as pd
import pytest

from washeej import config

TEAM_V1 = config.SYNTH / "team_v1" / "public" / "monthly.parquet"


@pytest.fixture(scope="module")
def team_inputs():
    if not TEAM_V1.exists():
        pytest.skip("team_v1 not loaded (python -m washeej.team.load)")
    from washeej.team.context import TeamContext
    ctx = TeamContext.load("team_v1", run_detection=False)
    from washeej.team.monthly import long_panel
    return ctx, long_panel(ctx.monthly, ctx.products, ctx.coverage)


def test_vectorised_baselines_match_reference(team_inputs):
    from tests.reference.monthly_reference import predict_monthly as ref
    from washeej.team.monthly import MonthlyConfig, predict_monthly
    ctx, panel = team_inputs
    cfg = MonthlyConfig(offset_from="full")             # the Stage 2 behaviour
    new, old = predict_monthly(panel, ctx.customers, cfg), ref(panel, ctx.customers, cfg)
    key = ["customer_id", "measure", "week_start"]
    for m in old:
        a = old[m].sort_values(key).reset_index(drop=True)
        b = new[m].sort_values(key).reset_index(drop=True)
        assert len(a) == len(b)
        for col in ("y", "c", "yhat", "sigma", "expected_sar", "lower_sar", "z", "history_weeks"):
            np.testing.assert_allclose(b[col].to_numpy(float), a[col].to_numpy(float), rtol=1e-9, atol=1e-9, equal_nan=True,
                                       err_msg=f"{m}.{col}")


def test_vectorised_interaction_trigger_matches_reference(team_inputs):
    from tests.reference.monthly_reference import interaction_events as ref
    from washeej.team.monthly import interaction_events
    ctx, _ = team_inputs
    months = pd.DatetimeIndex(sorted(ctx.monthly.month.unique()))
    key = ["customer_id", "product_code"]
    a = ref(ctx.events, months).sort_values(key).reset_index(drop=True)
    b = interaction_events(ctx.events, months).sort_values(key).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_offset_uses_no_future_months(team_inputs):
    """With the default offset, predictions for month t are identical whether or not later months exist."""
    from washeej.team.monthly import predict_monthly
    ctx, panel = team_inputs
    cut = pd.Timestamp("2025-12-01")
    full = predict_monthly(panel, ctx.customers)
    part = predict_monthly(panel[panel.week_start <= cut], ctx.customers)
    for m in full:
        a = full[m][full[m].week_start <= cut].sort_values(["customer_id", "measure", "week_start"]).reset_index(drop=True)
        b = part[m].sort_values(["customer_id", "measure", "week_start"]).reset_index(drop=True)
        for col in ("yhat", "sigma", "z"):
            np.testing.assert_allclose(b[col].to_numpy(float), a[col].to_numpy(float), rtol=1e-9, atol=1e-9, equal_nan=True,
                                       err_msg=f"{m}.{col}")

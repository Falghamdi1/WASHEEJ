"""Program Phase 7 harness: acceptance tests written before any v4 score (protocol 20 section 9). SYNTHETIC DATA ONLY."""
import json

import numpy as np
import pandas as pd
import pytest

from eval import early_eval as E
from eval import p7_harness as H
from simgen.generator_v4 import V4Config, generate_v4
from washeej import config


# ---------------------------------------------------------------- 1. the engine path reproduces the saved Phase 4.1 results
V41 = [f"team_v41_central_dev{i}" for i in (1, 2, 3)]


@pytest.mark.skipif(not all(E.cache_ready(n) for n in V41), reason="v3.1 development scores not cached here")
def test_engine_path_reproduces_saved_phase4_baseline():
    saved = json.loads((config.RESULTS / "data_intelligence" / "phase4_baseline_dev.json").read_text(encoding="utf-8"))["central"]["primary"]
    got = json.loads(json.dumps(__import__("eval.benchmark", fromlist=["_jsonable"])._jsonable(H.engine_results(V41)), default=str))
    for system in ("WASHEEJ warning", "Detector only: lag12", "RM rule: money in -20%"):
        assert got["systems"][system] == saved["systems"][system], system


# ---------------------------------------------------------------- 2. first-release data
@pytest.fixture(scope="module")
def released(tmp_path_factory):
    root = tmp_path_factory.mktemp("p7")
    out = {}
    for bank in ("c", "b"):
        src = root / f"src_{bank}"
        generate_v4(f"t_{bank}", 81001, V4Config(n_customers=60, months=30, bank=bank, decline_share=0.2), out_dir=src)
        out[bank] = (src, H.first_release(src, root / f"fr_{bank}"))
    return out


def test_first_release_uses_no_row_available_after_assessment(released):
    src, dst = released["c"]
    tx = pd.read_parquet(src / "events" / "transactions.parquet")
    tx["month"] = tx.date.dt.to_period("M").dt.to_timestamp()
    ok = tx[tx.available_at < H.assessment_date(tx.month, "c")]
    exp = ok[ok.flow.isin(H.BUSINESS_IN)].groupby(["customer_id", "month"]).amount.sum()
    fr = pd.read_parquet(dst / "public" / "monthly.parquet").merge(pd.read_parquet(dst / "public" / "data_coverage.parquet"), on=["customer_id", "month"])
    fr = fr[fr.status == "received"].set_index(["customer_id", "month"]).inflow_amount
    np.testing.assert_allclose(fr.to_numpy(), exp.reindex(fr.index).fillna(0).round().to_numpy(), atol=1.0)
    final = pd.read_parquet(src / "public" / "monthly.parquet").set_index(["customer_id", "month"]).inflow_amount
    assert (fr < final.reindex(fr.index) - 1).any()                   # late and revised rows were not yet known


def test_a_month_with_nothing_available_is_missing_never_zero_activity(released):
    for bank in ("c", "b"):
        _, dst = released[bank]
        mo = pd.read_parquet(dst / "public" / "monthly.parquet").merge(pd.read_parquet(dst / "public" / "data_coverage.parquet"), on=["customer_id", "month"])
        assert not ((mo.status == "received") & (mo.inflow_amount == 0) & (mo.outflow_amount == 0)).any()


def test_bank_b_is_assessed_on_day_6():
    m = pd.Series(pd.to_datetime(["2025-03-01"]))
    assert H.assessment_date(m, "b").iloc[0] == pd.Timestamp("2025-04-06")
    assert H.assessment_date(m, "a").iloc[0] == pd.Timestamp("2025-04-01")


# ---------------------------------------------------------------- 3. labels
def test_e1_rows_stop_at_onset_and_targets_use_onset_only():
    truth = pd.DataFrame({"customer_id": ["D", "H"], "role": ["decline", "healthy"],
                          "onset_at": pd.to_datetime(["2025-06-15", None])})
    rows = pd.DataFrame({"customer_id": ["D"] * 4 + ["H"], "t": pd.to_datetime(["2025-03-01", "2025-05-01", "2025-06-01", "2025-07-01", "2025-05-01"])})
    f = H.e1_frame(rows, truth)
    assert list(f[f.customer_id == "D"].t.dt.month) == [3, 5, 6]           # nothing at or after onset
    d = f[f.customer_id == "D"].set_index(f[f.customer_id == "D"].t.dt.month)
    # onset 15 Jun: from 1 Jun 14 days, from 1 May 45 days, from 1 Mar 106 days
    assert (d.loc[6, "y30"], d.loc[5, "y30"], d.loc[5, "y60"], d.loc[5, "y90"], d.loc[3, "y90"]) == (1, 0, 1, 1, 0)
    assert f[f.customer_id == "H"][["y30", "y60", "y90"]].sum().sum() == 0
    assert not (set(f.columns) - {"customer_id", "t", "y30", "y60", "y90", "role"})


def test_no_hidden_field_can_be_a_feature():
    from eval import p6_signals as P
    for cols in P.COLS.values():
        assert not set(cols) & H.HIDDEN_FIELDS


# ---------------------------------------------------------------- 4. hazard conversion, 5. thresholds
def test_hazard_to_horizon_known_values():
    np.testing.assert_allclose(H.hazard_to_horizon([0.1, 0.0, 1.0], 30), [0.1, 0.0, 1.0])
    np.testing.assert_allclose(H.hazard_to_horizon(0.1, 60), 1 - 0.9 ** 2)
    np.testing.assert_allclose(H.hazard_to_horizon(0.1, 90), 1 - 0.9 ** 3)


def test_matched_threshold_keeps_the_false_positive_budget():
    rng = np.random.default_rng(0)
    idx = [f"c{i}" for i in range(1000)]
    score = pd.Series(rng.random(1000), index=idx)
    s0 = pd.Series(rng.random(1000) < 0.10, index=idx)
    thr = H.matched_threshold(score, s0)
    rate = (s0 | (score >= thr)).mean()
    assert rate <= s0.mean() + H.FP_BUDGET + 1e-12
    lower = score[score < thr].max()
    assert (s0 | (score >= lower)).mean() > s0.mean() + H.FP_BUDGET       # the lowest such threshold

"""Program Stage 6 harness acceptance tests (protocol docs/program/21_Stage6_Protocol.md section 6). SYNTHETIC DATA ONLY.
Written before any Stage 6 score. Test 1 (S0 reproduction) is a run, `python -m eval.s6_s0 compare`; the development run
refuses to start unless its result says the warnings are reproduced (tested here)."""
from __future__ import annotations

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from eval import s2_rank as R
from eval import s6_models as M
from eval import s6_seeds as S
from washeej import config


# ------------------------------------------------------------------------------------------------ helpers
def _ft(n_cust=4, n_months=20, seed=0, gaps=()):
    rng = np.random.default_rng(seed)
    rows = []
    for c in range(n_cust):
        for m in range(n_months):
            rows.append(dict(customer_id=f"C{c}", month=pd.Timestamp("2024-01-01") + pd.DateOffset(months=m), received=True,
                             inflow_ratio=rng.normal(0, 0.2), payer_count_ratio=1 + rng.normal(0, 0.03),
                             bal_mean_ratio=1 + rng.normal(0, 0.1), own_out_ratio=1 + rng.normal(0, 0.3)))
    ft = pd.DataFrame(rows)
    for c, m in gaps:
        ft.loc[(ft.customer_id == f"C{c}") & (ft.month == pd.Timestamp("2024-01-01") + pd.DateOffset(months=m)),
               list(M.SERIES)] = np.nan
    return ft


# ------------------------------------------------------------------------------------------------ test 2: no leakage
def test_cusum_at_t_uses_no_later_row():
    ft = _ft()
    base = M.cusum_table(ft, 0.5)
    later = ft.copy()
    cut = pd.Timestamp("2024-01-01") + pd.DateOffset(months=12)
    later.loc[later.month > cut, list(M.SERIES)] = -5.0                   # rewrite the future
    after = M.cusum_table(later, 0.5)
    keep = base.month <= cut
    pd.testing.assert_frame_equal(base[keep].reset_index(drop=True), after[keep].reset_index(drop=True))
    assert not after[~keep].cusum.equals(base[~keep].cusum)


def test_cusum_rises_on_a_drop_and_respects_direction():
    x = np.r_[np.full(8, 1.0) + np.r_[0.01, -0.01] .repeat(4), np.full(4, 0.5)]
    up = M.cusum_series(x, 1.0, -1, 0.5)
    assert np.isnan(up[:6]).all() and up[-1] > up[8] > 0                  # a fall in a "risk rises as it falls" series
    assert M.cusum_series(x, 1.0, +1, 0.5)[-1] == 0                       # the same fall is not risk for own_out_ratio


def test_scorers_read_no_label_or_hidden_field():
    ft = _ft().assign(role="healthy", onset=pd.NaT, y_e2=0)
    other = ft.assign(role="decline", onset=pd.Timestamp("2024-03-01"), y_e2=1)
    pd.testing.assert_frame_equal(M.cusum_table(ft, 0.5), M.cusum_table(other, 0.5))
    cols = list(M.SERIES)
    a = M.IForest(cols, 1.0).fit(ft).score(ft)
    b = M.IForest(cols, 1.0).fit(other).score(other)
    assert np.array_equal(a, b)


def test_iforest_fill_values_come_from_training_rows_only():
    tr, te = _ft(seed=1), _ft(seed=2)
    m = M.IForest(list(M.SERIES), 1.0).fit(tr)
    pd.testing.assert_series_equal(m.medians, tr[list(M.SERIES)].median(), check_names=False)
    te2 = te.copy()
    te2.loc[te2.index[0], "bal_mean_ratio"] = 99.0                        # a test value cannot move the frozen medians
    m.score(te2)
    pd.testing.assert_series_equal(m.medians, tr[list(M.SERIES)].median(), check_names=False)


# ------------------------------------------------------------------------------------------------ test 3: missing is never zero
def test_cusum_gap_leaves_the_statistic_unchanged():
    x = np.r_[np.full(6, 1.0), 0.6, np.nan, np.nan, 0.6]
    p = M.cusum_series(x, 1.0, -1, 0.25)
    assert p[7] == p[6] == p[8] and p[9] > p[8]
    z = np.r_[np.full(6, 1.0), 0.6, 0.0, 0.0, 0.6]                       # reading the gap as zero would differ
    assert M.cusum_series(z, 1.0, -1, 0.25)[8] != p[8]


def test_cusum_table_with_a_gap_and_too_little_history():
    ft = _ft(gaps=[(0, 10), (0, 11)])
    t = M.cusum_table(ft, 0.5).set_index(["customer_id", "month"]).cusum
    m = lambda i: pd.Timestamp("2024-01-01") + pd.DateOffset(months=i)
    assert t[("C0", m(9))] == t[("C0", m(10))] == t[("C0", m(11))]
    assert t.xs("C1")[: M.MIN_EARLIER].isna().all()                       # fewer than 6 earlier values: no score


def test_iforest_missing_is_flagged_and_filled_with_the_median_not_zero():
    tr = _ft(seed=3)
    m = M.IForest(list(M.SERIES), 1.0).fit(tr)
    one = tr.iloc[[0]].copy()
    one["payer_count_ratio"] = np.nan
    x = m._x(one)
    j = m.cols.index("payer_count_ratio")
    assert x[0, j] == pytest.approx(m.medians["payer_count_ratio"]) and x[0, j] != 0
    assert x[0, len(m.cols) + j] == 1.0


def test_a_row_with_no_data_gets_no_score_from_either_model():
    tr = _ft(seed=6)
    m = M.IForest(list(M.SERIES), 1.0).fit(tr)
    blank = tr.iloc[[0, 1]].copy()
    blank.loc[blank.index[0], list(M.SERIES)] = np.nan
    s = m.score(blank)
    assert np.isnan(s[0]) and np.isfinite(s[1])
    ft = _ft(n_cust=1, gaps=[(0, m_) for m_ in range(20)])
    assert M.cusum_table(ft, 0.5).cusum.isna().all()


def test_unscored_open_cases_go_after_scored_ones_in_their_level_in_todays_order():
    from eval import s6_dev as D
    oc = pd.DataFrame(dict(dataset="d1", rm_id="R1", month=pd.Timestamp("2024-06-01"), customer_id=[f"C{i}" for i in range(6)],
                           concern="early_warning", priority=[6, 5, 4, 3, 2, 1.0]))
    s = np.array([np.nan, 0.1, np.nan, 0.9, 0.5, np.nan])
    o = D.order_by(oc, s).sort_values("pos_model")
    assert list(o.customer_id) == ["C3", "C4", "C1", "C0", "C2", "C5"]


# ------------------------------------------------------------------------------------------------ test 4: determinism
def test_refits_give_identical_scores():
    ft = _ft(seed=4)
    pd.testing.assert_frame_equal(M.cusum_table(ft, 0.25), M.cusum_table(ft, 0.25))
    a = M.IForest(list(M.SERIES), 0.5).fit(ft).score(ft)
    b = M.IForest(list(M.SERIES), 0.5).fit(ft).score(ft)
    assert np.array_equal(a, b)


# ------------------------------------------------------------------------------------------------ test 5: R only reorders
def test_reordering_by_a_stage6_score_keeps_the_same_open_cases():
    rng = np.random.default_rng(5)
    oc = pd.DataFrame(dict(dataset="d1", rm_id=rng.choice(["R1", "R2"], 40), month=pd.Timestamp("2024-06-01"),
                           customer_id=[f"C{i}" for i in range(40)], concern=rng.choice(R.LEVELS, 40),
                           priority=rng.random(40), s6=rng.random(40)))
    o = R.model_order(oc, "s6", within_level=True)
    assert R.same_cases(oc, o)
    top = o.sort_values(["rm_id", "pos_model"]).groupby("rm_id").head(1)
    best = oc.assign(_r=oc.concern.map(R.LEVEL_RANK)).groupby("rm_id")._r.max()
    assert (top.concern.map(R.LEVEL_RANK).to_numpy() == best.loc[top.rm_id].to_numpy()).all()     # K5: level still first


# ------------------------------------------------------------------------------------------------ test 6: seed guard
def test_seed_guard_refuses_every_used_or_foreign_seed():
    for s in sorted(S.USED):
        with pytest.raises(ValueError):
            S.guard(s)
    for s in (81004, 82013, 83013, 72027):
        with pytest.raises(ValueError):
            S.guard(s)
    assert S.FRESH == {"val": (82010, 82011, 82012), "test": (83009, 83010, 83011, 83012)}
    assert not (set(S.FRESH["val"]) | set(S.FRESH["test"])) & S.USED


def test_fresh_seeds_are_in_no_dataset_manifest():
    import glob
    import re
    seen = set()
    for wt in ("WASHEEJ_PROGRAM", "WASHEEJ_PLATFORM", "WASHEEJ_HANDOVER"):
        for p in glob.glob(str(config.ROOT.parent / wt / "data" / "**" / "meta" / "*.json"), recursive=True):
            seen |= {int(x) for x in re.findall(r'"seed"\s*:\s*(\d+)', open(p, encoding="utf-8").read())}
    assert {71001, 81001, 82009, 83008} <= seen, "the sweep found too few manifests"
    from eval import msv2_seeds as MV2      # missing source v2 seeds 72027-72036 (protocol 27 section 6, approved 21 Dec 2026);
    allowed = S.USED | set(MV2.ALL)         # s6_seeds.py stays unchanged; allowed here instead (guard-test change approved 22 Dec 2026)
    assert seen <= allowed, f"seeds in use but not guarded: {sorted(seen - allowed)}"
    assert not seen & (set(S.FRESH["val"]) | set(S.FRESH["test"]))


def test_jobs_map_to_their_split_and_new_names():
    from simgen.generator_v4 import SPLIT_OF_SEEDS
    for split in ("val", "test"):
        js = S.jobs(split)
        assert len(js) == {"val": 36, "test": 60}[split]
        assert all(SPLIT_OF_SEEDS.get(j[1] // 1000) == split for j in js)
        assert not any((config.SYNTH / j[0]).exists() for j in js)


def test_generation_is_refused_without_the_frozen_file_and_markers():
    if S.FROZEN.exists() or S.VAL_APPROVAL.exists() or S.TEST_APPROVAL.exists():
        pytest.skip("markers exist: the refusal is checked before they are written")
    for split in ("val", "test"):
        ok, why = S.allowed(split)
        assert not ok
        with pytest.raises(SystemExit):
            S.generate(split)


def test_no_stage6_validation_or_sealed_data_exist_yet():
    if S.VAL_APPROVAL.exists():
        pytest.skip("validation approved")
    assert not any((config.SYNTH / j[0]).exists() for j in S.jobs("val") + S.jobs("test"))


# ------------------------------------------------------------------------------------------------ test 7: product unchanged
ENGINE_HASH_AT_START = "52f6f885b5a603bb"
START_COMMIT = "a1d1f77"                                   # protocol approved; no washeej/ file may change in Stage 6
END_COMMIT = "b41b4e1"                                     # Stage 6 closed by the user (18 Dec 2026)
# Re-scoped in Stage 7 (docs/program/23_Stage7_Plan.md section 1, fact 6, approved 18 Dec 2026): Stage 7 Part A changes
# washeej/, so the pins now cover Stage 6's own span, a1d1f77..b41b4e1, and the hash its results were computed at.


def test_engine_code_hash_is_unchanged():
    for f in ("s0_reproduction.json", "dev/e2_results.json"):
        assert json.loads((config.RESULTS / "stage6" / f).read_text(encoding="utf-8"))["code_hash"] == ENGINE_HASH_AT_START, f


def test_no_product_file_changed_since_the_stage6_start():
    r = subprocess.run(["git", "diff", "--name-only", START_COMMIT, END_COMMIT, "--", "washeej"], capture_output=True, text=True, cwd=config.ROOT)
    assert r.returncode == 0 and r.stdout.strip() == ""


# ------------------------------------------------------------------------------------------------ test 1 gate
def test_development_refuses_without_a_reproduced_s0(tmp_path, monkeypatch):
    from eval import s6_dev as D
    monkeypatch.setattr(D, "S0_FILE", tmp_path / "missing.json")
    with pytest.raises(SystemExit):
        D.require_s0()
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(dict(warning_flag_set_identical_everywhere=False, code_hash=ENGINE_HASH_AT_START)), encoding="utf-8")
    monkeypatch.setattr(D, "S0_FILE", bad)
    with pytest.raises(SystemExit):
        D.require_s0()

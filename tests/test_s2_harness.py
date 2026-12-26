"""Program Stage 2 harness acceptance tests (protocol docs/program/02_Stage2_Protocol.md section 9). Written before any score."""
import json
import re
from pathlib import Path

import pytest

from eval import s2_seeds as S
from eval import s2_freeze as FZ
from washeej import config


def sealed_test_allowed() -> bool:
    """The sealed test may exist only after a recorded validation pass (and the user's approval, recorded in the roadmap)."""
    r = config.RESULTS / "stage2" / "validation" / "validation_v1.json"
    if r.exists() and bool(json.loads(r.read_text(encoding="utf-8")).get("decision", {}).get("passes")):
        return True
    from eval import s2_v2_sealed as SL     # Amendment A4: V2 recorded pass AND the separate sealed-test approval marker
    v2 = SL.PASS_RECORD
    return v2.exists() and bool(json.loads(v2.read_text(encoding="utf-8")).get("decision", {}).get("passes")) and SL.MARKER.exists()


def test_used_seeds_are_refused_and_fresh_seeds_are_not_used():
    for seed in (81001, 82003, 83004, 72014, 91002):
        with pytest.raises(ValueError):
            S.guard(seed)
    assert all(S.guard(s) == s for split in S.FRESH.values() for s in split)
    assert not (set(sum(map(list, S.FRESH.values()), [])) & S.USED)


def test_every_seed_in_a_local_manifest_is_in_the_used_list():
    seen = set()
    for f in config.SYNTH.glob("*/meta/*.json"):
        seen |= {int(m) for m in re.findall(r'"seed"\s*:\s*(\d+)', f.read_text(encoding="utf-8"))}
    seen = {s for s in seen if s >= 60000}
    allowed = S.USED | (set(S.FRESH["val"]) if FZ.SPEC.exists() else set()) | (set(S.FRESH["test"]) if sealed_test_allowed() else set())
    from eval import s2_v2_seeds as SD2     # V2 validation seeds exist only with the V2 frozen file AND the recorded user approval (Amendment A3)
    allowed |= set(SD2.FRESH_V2) if (SD2.FROZEN_V2.exists() and SD2.APPROVAL.exists()) else set()
    from eval import s4_agent as S4         # Stage 4 held-out seeds 72020-72026 (step 6 amendment, 15 Dec 2026, docs/program/17_Stage4_Protocol.md);
    allowed |= set(S4.HELD_OUT_SEEDS)       # kept out of the frozen USED list on purpose (s2_seeds.py is hash-frozen; S4 asserts they are not in it)
    from eval import eng_seeds as EN        # digital engagement experiment validation 82013-82015 (docs/platform/07, EN-D5,
    allowed |= set(EN.VALIDATION_SEEDS)     # approved 26 Dec 2026); generated only after the freeze and a separate approval
    from eval import msv2_seeds as MV2      # missing source v2 validation 72027-72029 and held-out 72030-72036 (protocol 27
    allowed |= set(MV2.ALL)                 # section 6, approved 21 Dec 2026); generated only after the freeze / a validation go
    assert seen <= allowed, sorted(seen - allowed)


def test_fresh_seeds_fall_in_the_right_frozen_generator_split():
    assert {S.split_of(s) for s in S.FRESH["val"]} == {"val"}
    assert {S.split_of(s) for s in S.FRESH["test"]} == {"test"}


def test_job_names_continue_the_phase7_numbering_and_are_new():
    names = [j[0] for split in S.FRESH for j in S.jobs(split)]
    assert len(names) == len(set(names)) == 36 + 60          # validation 4 banks x 3 regimes x 3 seeds; test 5 x 3 x 4
    assert all(re.fullmatch(r"p6v4_[a-e]_(pessimistic|central|favourable)_(val[456]|test[5678])", n) for n in names)
    val = [n for n in names if re.search(r"_val[456]$", n)]
    test = [n for n in names if re.search(r"_test[5678]$", n)]
    assert FZ.SPEC.exists() or not any((config.SYNTH / n).exists() for n in val), "validation data exist but the candidate is not frozen"
    assert sealed_test_allowed() or not any((config.SYNTH / n).exists() for n in test), "sealed-test data exist without a recorded validation pass"


def test_sealed_test_is_refused_until_candidates_are_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "FROZEN", tmp_path / "frozen_candidates.json")
    with pytest.raises(SystemExit):
        S.generate("test")


# ------------------------------------------------------------------------------------------------ labels, features, rank
import numpy as np
import pandas as pd

from eval import p7_harness as H
from eval import s2_labels as L
from eval import s2_rank as R

DEV = "p7fr_p6v4_a_central_dev1"
needs_dev = pytest.mark.skipif(not (config.SYNTH / DEV / "public").exists() or not (config.SYNTH / "p6v4_a_central_dev1" / "events").exists(),
                               reason="v4 development data not here")


def _toy_truth():
    return pd.DataFrame(dict(customer_id=["H", "D", "R", "X"], role=["healthy", "decline", "recovery", "distress"],
                             onset_at=pd.to_datetime([None, "2025-06-10", None, "2025-05-01"])))


def _toy_rows():
    months = pd.date_range("2025-01-01", "2025-12-01", freq="MS")
    f = pd.DataFrame([(c, m) for c in "HDRX" for m in months], columns=["customer_id", "month"])
    f["A"] = H.assessment_date(f.month, "a")
    f["received"] = True
    return f


def test_labels_censor_e1_at_onset_and_use_onset_only():
    t, f = _toy_truth(), _toy_rows()
    x = L.label_table(f, t)
    d = x[x.customer_id == "D"].set_index("month")
    onset = pd.Timestamp("2025-06-10")
    A = H.assessment_date(d.index.to_series(), "a")
    assert not d.e1_row[A >= onset].any(), "an E1 row at or after onset"
    assert d.e1_row[A < onset].all()
    assert d.y30[(A < onset) & (A + pd.Timedelta(days=30) >= onset)].eq(1).all()
    assert d.y_e2[(A >= onset) & (A <= onset + pd.Timedelta(days=60))].eq(1).all()
    assert d.y_e2[A > onset + pd.Timedelta(days=60)].isna().all() and d.y_e2[A < onset].isna().all()
    assert x[x.customer_id.isin(["H", "R"])].y_e2.eq(0).all() and x[x.customer_id.isin(["H", "R"])].y90.eq(0).all()
    assert x[x.customer_id == "X"].y_e2.isna().all() and not x[x.customer_id == "X"].e1_row.any(), "distress is not a training row"
    assert set(x.columns).isdisjoint(H.HIDDEN_FIELDS - {"role"})


def test_label_manifest_names_its_cutoff_and_forbidden_fields():
    m = L.manifest([DEV], "abc1234")
    assert m["source_columns"] == ["role", "onset_at"] and "scenario_id" in m["never_features"] and "assessment date" in m["as_of"]


def _forbidden():
    return H.HIDDEN_FIELDS | {"scenario_id", "variant", "role"}


@needs_dev
def test_feature_table_has_no_hidden_field_and_a_missing_month_is_never_a_number():
    from eval import s2_features as S
    f = S.table("p6v4_a_central_dev1", DEV, "a")
    assert set(f.columns).isdisjoint(_forbidden())
    assert set(S.NEW) <= set(f.columns)
    gone = f[~f.received]
    assert len(gone), "dataset has no missing month to test"
    for c in ("inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "inflow_vol_12m", "months_below_expected",
              "products_held_change_12m", "months_received_12m"):
        assert gone[c].isna().all(), c


@needs_dev
def test_new_columns_use_nothing_after_the_month():
    """Cut the public tables after month m: every new column at months up to m must be identical."""
    from eval import s2_features as S
    d = config.SYNTH / DEV / "public"
    mo, cov = pd.read_parquet(d / "monthly.parquet"), pd.read_parquet(d / "data_coverage.parquet")
    prod, cust = pd.read_parquet(d / "products.parquet"), pd.read_parquet(d / "customers.parquet")
    m = pd.Timestamp("2025-06-01")
    full = S.extras_from(mo, cov, prod, cust)
    cut = S.extras_from(mo[mo.month <= m], cov[cov.month <= m], prod, cust)
    a = full[full.month <= m].set_index(["customer_id", "month"]).sort_index()
    b = cut[cut.month <= m].set_index(["customer_id", "month"]).sort_index()
    cols = [c for c in S.NEW if c != "ramadan_share_next"]
    pd.testing.assert_frame_equal(a[cols], b[cols], check_exact=False, rtol=1e-9, atol=1e-12)


def test_ramadan_share_is_calendar_only():
    from eval import s2_features as S
    assert 0.9 < S.month_ramadan_share(pd.Timestamp("2025-03-01")) <= 1.0          # Ramadan 1446 began on 1 March 2025
    assert S.month_ramadan_share(pd.Timestamp("2025-08-01")) == 0.0


def test_todays_order_matches_the_product_sort_key():
    from washeej.api import server
    assert R.LEVEL_RANK == server.LEVEL_RANK
    df = pd.DataFrame(dict(dataset="d", rm_id="r", month=pd.Timestamp("2025-01-01"),
                           customer_id=["C3", "C1", "C2", "C4"], concern=["monitor", "high_priority", "high_priority", "monitor"],
                           priority=[5.0, 1.0, 9.0, 5.0]))
    pos = R.today_order(df).set_index("customer_id").pos_today.to_dict()
    key = lambda r: (-server.LEVEL_RANK.get(r["concern"], 0), -(r["priority"] or 0), "d:" + r["customer_id"])
    prod = [r["customer_id"] for r in sorted(df.to_dict("records"), key=key)]
    assert sorted(pos, key=pos.get) == prod == ["C2", "C1", "C3", "C4"]


def test_reordering_never_adds_or_removes_a_case_and_k5_keeps_levels():
    rng = np.random.default_rng(1)
    n = 40
    df = pd.DataFrame(dict(dataset="d", rm_id=rng.choice(["r1", "r2"], n), month=pd.Timestamp("2025-01-01"),
                           customer_id=[f"C{i}" for i in range(n)], concern=rng.choice(R.LEVELS[3:], n),
                           priority=rng.random(n) * 100, score=rng.random(n)))
    for within in (False, True):
        out = R.model_order(df, "score", within_level=within)
        assert R.same_cases(df, out) and len(out) == len(df)
        assert out.groupby(R.UNIT).pos_model.apply(lambda s: sorted(s) == list(range(1, len(s) + 1))).all()
    k5 = R.model_order(df, "score", within_level=True)
    for _, g in k5.groupby(R.UNIT):
        g = g.sort_values("pos_model")
        assert g.concern.map(R.LEVEL_RANK).is_monotonic_decreasing


def test_top_k_counts_only_units_with_more_than_k_cases():
    df = pd.DataFrame(dict(dataset="d", rm_id=["r1"] * 7 + ["r2"] * 3, month=pd.Timestamp("2025-01-01"),
                           customer_id=[f"C{i}" for i in range(10)], pos=list(range(1, 8)) + [1, 2, 3],
                           hit=[1, 0, 1, 0, 0, 0, 0, 1, 1, 0]))
    p = R.precision_at_k(df, "pos", "hit", 5)
    assert len(p) == 1 and p.rm_id.iloc[0] == "r1" and p.precision.iloc[0] == 2 / 5


def test_paired_bootstrap_is_deterministic():
    a = pd.DataFrame(dict(dataset=["d"] * 6, rm_id=list("aabbcc"), month=pd.date_range("2025-01-01", periods=2).tolist() * 3, precision=[.2] * 6))
    b = a.assign(precision=[.4, .2, .6, .2, .2, .2])
    r1, r2 = (R.paired_bootstrap(a, b, "rm_id", "precision") for _ in range(2))
    assert r1 == r2 and abs(r1["diff"] - 0.1) < 1e-12 and r1["clusters"] == 3


# ------------------------------------------------------------------------------------------------ models
from eval import s2_models as M


def _toy_xy(n=3000, seed=0):
    r = np.random.default_rng(seed)
    f = pd.DataFrame(dict(inflow_ratio=r.normal(0, 1, n), months_below_expected=r.integers(0, 6, n).astype(float),
                          own_out_ratio=r.gamma(2, 0.5, n), payer_count_ratio=r.normal(1, .3, n)))
    f.loc[r.random(n) < .1, "payer_count_ratio"] = np.nan
    y = (r.random(n) < 1 / (1 + np.exp(-(-3 - 1.2 * f.inflow_ratio + 0.4 * f.months_below_expected)))).astype(int)
    return f, y


def test_both_models_are_deterministic():
    f, y = _toy_xy()
    cols = list(f.columns)
    a, b = (M.lr_score(M.fit_lr(f, y, cols, 0.1), f, cols) for _ in range(2))
    assert np.array_equal(a, b)
    stop = np.arange(len(f)) >= len(f) - 600
    g, h = (M.lgbm_score(M.fit_lgbm(f, y, cols, 7, stop), f, cols) for _ in range(2))
    assert np.array_equal(g, h)


def test_lightgbm_obeys_the_declared_monotone_constraints_and_logistic_flags_missing_groups():
    f, y = _toy_xy()
    cols = list(f.columns)
    m = M.fit_lgbm(f, y, cols, 7, np.arange(len(f)) >= len(f) - 600)
    grid = pd.DataFrame(dict(inflow_ratio=np.linspace(-3, 3, 50), months_below_expected=2.0, own_out_ratio=1.0, payer_count_ratio=1.0))
    p = M.lgbm_score(m, grid, cols)
    assert (np.diff(p) <= 1e-12).all(), "risk must not rise as inflow_ratio rises"
    X = M.lr_matrix(f, cols)
    assert "miss_engagement" not in X and X["payer_count_ratio"].notna().all() and (X["payer_count_ratio"] != 0).all()


def test_time_split_stops_on_the_last_months_of_each_dataset_only():
    m = pd.Series(pd.date_range("2024-01-01", periods=24, freq="MS").tolist() * 2)
    d = pd.Series(["a"] * 24 + ["b"] * 24)
    s = M.time_split(m, d)
    assert s.sum() == 12 and not s[:18].any() and s[18:24].all() and not s[24:42].any() and s[42:].all()


def test_calibrators_stay_in_unit_interval_and_brier_is_exact():
    r = np.random.default_rng(3)
    p = r.random(500)
    y = (r.random(500) < p).astype(int)
    for kind in ("platt", "isotonic"):
        q = M.calibrator(kind, p, y)(p)
        assert q.min() >= 0 and q.max() <= 1
    assert M.brier(np.array([0.0, 1.0]), np.array([0, 0])) == 0.5


@needs_dev
def test_shuffled_labels_give_chance_level_on_real_features():
    """Leak test (protocol 9.2): labels shuffled across customers, fitted on one seed and scored on another, must score at
    the base rate. Any feature carrying the answer by another route would lift it."""
    from sklearn.metrics import average_precision_score
    from eval import s2_features as S
    cols = [c for c in S.columns("a") if c in S.table("p6v4_a_central_dev1", DEV, "a").columns]
    dev2 = "p7fr_p6v4_a_central_dev2"
    if not (config.SYNTH / dev2 / "public").exists():
        pytest.skip("dev2 not here")
    fs, ys = [], []
    for fr, src in ((DEV, "p6v4_a_central_dev1"), (dev2, "p6v4_a_central_dev2")):
        f = S.table(src, fr, "a")
        lab = L.label_table(f, L.truth(fr))
        x = f.merge(lab[lab.e1_row][["customer_id", "month", "y60"]], on=["customer_id", "month"])
        fs.append(x)
    tr, te = fs
    rng = np.random.default_rng(11)
    ids = tr.customer_id.unique()
    swap = dict(zip(ids, rng.permutation(ids)))
    first = tr.groupby("customer_id").y60.max()                      # customer-level shuffle: months of one customer keep one label
    y_shuf = tr.customer_id.map(lambda c: first[swap[c]]).to_numpy()
    p = M.lr_score(M.fit_lr(tr, y_shuf, cols, 0.1), te, cols)
    base = te.y60.mean()
    assert average_precision_score(te.y60, p) < base * 2.0, "a shuffled-label model must not beat chance by a wide margin"


# ------------------------------------------------------------------------------------------------ the freeze
frozen = pytest.mark.skipif(not FZ.SPEC.exists(), reason="E2 candidate not frozen yet")


@frozen
def test_frozen_file_names_everything_the_user_required():
    s = json.loads(FZ.SPEC.read_text(encoding="utf-8"))
    for k in ("candidate_id", "model", "features", "warning_rules", "baselines", "engine_code_hash", "protocol", "generator", "data", "seeds",
              "pass_fail", "banks", "development_results", "code_sha256", "parent_commit"):
        assert k in s, k
    assert s["candidate_id"] == "E2:K1_G" and set(s["banks"]) == {"a", "b", "c", "d"}
    for b, vs in s["banks"].items():
        assert set(vs) == {"full", "noWR"}
        for v in vs.values():
            assert v["threshold"] > 0 and v["columns"] and v["development_expectation"]["note"].startswith("out-of-fold")
    assert "NOT early prediction" in s["pass_fail"]["question"] and "3 points" in s["pass_fail"]["rule_1"]
    assert "EACH of banks A, B, C and D" in s["pass_fail"]["rule_2"] and "0.5 points" in s["pass_fail"]["rule_2"]
    assert set(s["seeds"]["validation"]) == set(S.FRESH["val"]) and not set(s["seeds"]["validation"]) & S.USED
    assert set(s["features"]["never_features"]) >= H.HIDDEN_FIELDS


@frozen
def test_frozen_models_code_and_engine_are_unchanged():
    # since 13 Dec 2026 (Stage 3): checked at the tagged final Stage 2 commit, see tests/stage2_freeze_at_tag.py
    from tests.stage2_freeze_at_tag import check_frozen_at_tag
    s = json.loads(FZ.SPEC.read_text(encoding="utf-8"))
    check_frozen_at_tag(s)


@frozen
def test_frozen_model_scores_equal_a_refit_free_reload():
    import lightgbm as lgb
    s = json.loads(FZ.SPEC.read_text(encoding="utf-8"))["banks"]["a"]["full"]
    f = pd.read_parquet(config.RESULTS / "stage2" / "features" / "p7fr_p6v4_a_central_dev1.parquet") if (
        config.RESULTS / "stage2" / "features" / "p7fr_p6v4_a_central_dev1.parquet").exists() else None
    if f is None:
        pytest.skip("development feature table not cached here")
    f = f.head(2000)
    a = lgb.Booster(model_file=str(config.ROOT / s["model_file"])).predict(f[s["columns"]])
    b = lgb.Booster(model_file=str(config.ROOT / s["model_file"])).predict(f[s["columns"]])
    assert np.array_equal(a, b) and a.min() >= 0 and a.max() <= 1

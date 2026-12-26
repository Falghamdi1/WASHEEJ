"""Digital engagement experiment: checks written BEFORE the code (docs/platform/07_Engagement_Experiment_Protocol.md section 8).
SYNTHETIC DATA ONLY. Each test names the check it covers. The tests that need the development datasets skip when they are absent.
"""
import hashlib
import inspect
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from washeej import config

DS = "p6v4_a_central_dev1"
needs_data = pytest.mark.skipif(not (config.SYNTH / DS / "hidden" / "v3_truth_hidden.parquet").exists(), reason="development datasets not on this machine")


def _toy(n=600, days_start="2023-02-01", months=48):
    """A small population with every role, without touching a dataset."""
    roles = np.array(["healthy"] * int(n * .6) + ["decline"] * int(n * .3) + ["distress"] * int(n * .04) + ["recovery"] * int(n * .03))
    roles = np.r_[roles, ["apart"] * (n - len(roles))]
    cust = pd.DataFrame(dict(customer_id=[f"T-{i:05d}" for i in range(n)], size_band=np.resize(["micro", "small", "medium", "large"], n),
                             sector_ar=np.resize(["تجزئة", "مقاولات", "تقنية"], n)))
    onset = pd.Series(pd.NaT, index=range(n), dtype="datetime64[ns]")
    onset[roles == "decline"] = pd.Timestamp("2025-03-15")
    truth = pd.DataFrame(dict(customer_id=cust.customer_id, role=roles, onset_at=onset))
    mo = pd.MultiIndex.from_product([cust.customer_id, pd.date_range(days_start, periods=months, freq="MS")], names=["customer_id", "month"]).to_frame(index=False)
    return cust, truth, mo.assign(txn_count=100.0)


@pytest.fixture(scope="module")
def toy():
    return _toy()


def _gen(toy, world, seed=81001, bank="a"):
    from simgen import engagement as G
    cust, truth, mo = toy
    return G.simulate(cust, truth, mo, start="2023-02-01", months=48, seed=seed, bank=bank, world=world)


# ------------------------------------------------------------------------------------------------ check 1
def test_same_seed_same_records_and_banks_do_not_share_draws(toy):
    a, b, c = _gen(toy, "central"), _gen(toy, "central"), _gen(toy, "central", bank="c")
    assert np.array_equal(a.counts, b.counts) and np.array_equal(a.lag, b.lag) and np.array_equal(a.minutes, b.minutes)
    assert not np.array_equal(a.counts, c.counts)


@needs_data
def test_building_sessions_changes_no_existing_file():
    from simgen import engagement as G
    d = config.SYNTH / DS
    h = lambda: {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for s in ("public", "hidden", "meta") for p in sorted((d / s).glob("*")) if p.is_file()}
    before, tx = h(), (d / "events" / "transactions.parquet").stat().st_mtime_ns
    G.from_dataset(DS, "central")
    assert h() == before and (d / "events" / "transactions.parquet").stat().st_mtime_ns == tx


def test_worlds_differ_only_by_their_assumptions(toy):
    """Customers with no real disengagement and no change in harmless events have identical records in weak, central and strong."""
    w, c, s = (_gen(toy, x) for x in ("weak", "central", "strong"))
    same = ~(w.events.disengages | c.events.disengages | s.events.disengages).to_numpy()
    u = same[c.user_customer]
    assert np.array_equal(w.counts[u], c.counts[u]) and np.array_equal(s.counts[u], c.counts[u])
    assert set(np.flatnonzero(w.events.disengages)) <= set(np.flatnonzero(c.events.disengages)) <= set(np.flatnonzero(s.events.disengages))


# ------------------------------------------------------------------------------------------------ check 2
def test_every_pattern_appears_in_every_role_at_its_stated_rate():
    from simgen import engagement as G
    toy = _toy(1800)
    r = _gen(toy, "central")
    e, role = r.events, toy[1].role.to_numpy()
    years = r.lag.shape[1] / 365.25
    for name, rate in (("n_setup", .08), ("n_feed", .03), ("n_rise", .03)):
        k, exp = e[name].sum(), rate * years * len(e)
        assert abs(k - exp) < 4 * np.sqrt(exp), (name, k, exp)
    for ro in np.unique(role):
        m = role == ro
        n = m.sum()
        for name, rate in (("n_setup", .08), ("n_feed", .03), ("n_rise", .03)):
            exp = rate * years * n
            assert e[name][m].sum() > 0 and abs(e[name][m].sum() - exp) < 4 * np.sqrt(exp) + 1, (ro, name)
        assert abs(e.low_use[m].mean() - .15) < 4 * np.sqrt(.15 * .85 / n), ro
        lag = r.lag[m]
        assert abs((lag < 0).mean() - .03) < .02 and abs((lag > 0).mean() - .05) < .01, ro
    assert abs(e.disengages[role == "decline"].mean() - .21) < .04 and not e.disengages[role != "decline"].any()
    assert set(G.WORLDS) == {"null", "weak", "central", "strong", "more_harmless", "poor_feed", "few_central", "few_strong"}


def test_null_world_has_no_disengagement_and_ignores_banking_activity(toy):
    cust, truth, mo = toy
    a = _gen(toy, "null")
    b = _gen((cust, truth, mo.assign(txn_count=np.where(mo.month > "2025-01-01", 10.0, 100.0))), "null")
    assert not a.events.disengages.any() and np.array_equal(a.counts, b.counts)
    c = _gen((cust, truth, mo.assign(txn_count=np.where(mo.month > "2025-01-01", 10.0, 100.0))), "central")
    assert c.counts.sum() < _gen(toy, "central").counts.sum()


def test_normal_use_and_weekday_share(toy):
    r = _gen(toy, "null")
    keep = ~(r.events.low_use | (r.events[["n_setup", "n_feed", "n_rise"]].sum(axis=1) > 0)).to_numpy()
    c = r.counts[keep[r.user_customer]]
    assert 14 < c.mean() * 365.25 / 12 < 16.5
    dow = r.days.day_of_week.to_numpy()
    assert abs(c[:, np.isin(dow, [6, 0, 1, 2, 3])].sum() / c.sum() - .9) < .01           # Sunday to Thursday


def test_real_and_harmless_falls_have_the_same_shape_draws():
    from simgen import engagement as G
    src = inspect.getsource(G)
    assert src.count("def _fall_factor") == 1 and src.count("def _shape_draws") == 1


# ------------------------------------------------------------------------------------------------ check 3
def test_column_code_never_opens_the_hidden_truth():
    from eval import eng_features as F
    src = inspect.getsource(F)
    for word in ("hidden", "truth", "onset", "scenario", "disengages", "events"):
        assert word not in src.split('"""', 2)[2], word


def test_no_column_uses_a_record_that_arrived_after_the_assessment_date(toy):
    from dataclasses import replace
    from eval import eng_features as F
    r = _gen(toy, "central")
    A = pd.Timestamp("2025-07-01")
    base = F.columns(r, [A])
    t = np.arange(r.lag.shape[1])[None, :] + np.maximum(r.lag, 0)                          # arrival day of each customer-day
    late = t >= (A - r.days[0]).days
    c2 = np.where(late[r.user_customer], 77, r.counts)
    x2 = replace(r, counts=c2, minutes=np.where(late[r.user_customer], 9e3, r.minutes), feed=np.where(late, 5, r.feed))
    pd.testing.assert_frame_equal(base, F.columns(x2, [A]))


# ------------------------------------------------------------------------------------------------ check 4
def test_a_missing_day_is_missing_never_zero():
    from eval import eng_features as F
    toy = _toy(200)
    r = _gen(toy, "null")
    lag = r.lag.copy()
    A = pd.Timestamp("2025-07-01")
    a = (A - r.days[0]).days
    lag[:] = 0
    r.lag = lag
    full = F.columns(r, [A]).set_index("customer_id")
    r.lag = lag.copy()
    r.lag[0, a - 28:a - 13] = -1                                                             # 15 of 28 days missing: 13 received
    r.lag[1, a - 28:a - 15] = -1                                                             # 13 missing: 15 received
    x = F.columns(r, [A]).set_index("customer_id")
    vals = [c for c in F.SESSION if c != "ses_weeks_received_12"]
    assert x.iloc[0][vals].isna().all() and x.iloc[0].ses_weeks_received_12 < 12
    assert x.iloc[1].ses_logins_ratio > 0.5 * full.iloc[1].ses_logins_ratio                  # scaled by received days, not read as zero
    assert x.iloc[2:].equals(full.iloc[2:])


def test_a_gap_before_the_assessment_date_is_not_read_as_inactivity(toy):
    from dataclasses import replace
    from eval import eng_features as F
    r = _gen(toy, "null")
    A = pd.Timestamp("2025-07-01")
    a = (A - r.days[0]).days
    lag = np.zeros_like(r.lag)
    daily = replace(r, counts=np.ones_like(r.counts), lag=lag)
    gap = lag.copy()
    gap[:, a - 10:a] = -1
    for x in (F.columns(daily, [A]), F.columns(replace(daily, lag=gap), [A])):
        assert (x.ses_days_since_last == 1).all() and (x.ses_weeks_below == 0).all() and np.allclose(x.ses_logins_ratio, 1)


def test_session_rows_match_the_records_and_never_arrive_before_they_start(toy):
    from simgen import engagement as G
    cust, truth, mo = toy
    k = cust.customer_id[:40]
    r = _gen((cust[:40], truth[:40], mo[mo.customer_id.isin(k)]), "central")
    r.feed[3, 700:] = 1                                                                      # 40 customers may hold no visible feed by chance
    x, c = G.session_rows(r), G.coverage_rows(r)
    assert (x.channel == "feed").sum() == ((r.feed > 0) & (r.lag >= 0)).sum() > 0
    assert (x.available_at >= x.started_at).all() and set(x.channel) == {"portal", "app", "feed"} and (x.data_origin == "SYNTHETIC").all()
    got = r.lag[r.user_customer] >= 0
    s = x[x.channel != "feed"]
    assert len(s) == r.counts[got].sum() and abs(s.minutes.sum() - r.minutes[got].sum()) < 0.05 * len(s)
    assert abs((s.channel == "portal").mean() - .6) < .02 and 5.5 < s.minutes.median() < 6.5
    assert len(c) == r.lag.size and (c.status == "missing").sum() == (r.lag < 0).sum() and c.available_at[c.status == "missing"].isna().all()


def test_session_columns_are_exactly_the_registered_ones():
    from eval import eng_features as F
    doc = (config.ROOT / "docs" / "platform" / "07_Engagement_Experiment_Protocol.md").read_text(encoding="utf-8")
    import re
    assert list(F.SESSION) == re.findall(r"^\| `(ses_\w+)` \|", doc, flags=re.M)


# ------------------------------------------------------------------------------------------------ check 5
def test_runs_a_and_b_differ_only_in_the_session_columns():
    from eval import eng_features as F
    from eval import eng_run as X
    from eval import s2_features as S2
    for b in X.BANKS:
        a, bb = X.arm_columns(b, "A"), X.arm_columns(b, "B")
        assert bb == a + list(F.SESSION)
        assert "logins_ratio" not in a and "users_ratio" not in a and "failed_ratio" in a
        assert set(S2.columns(b)) - set(a) == {"logins_ratio", "users_ratio"}
    assert X.BANKS == ("a", "c", "d")


# ------------------------------------------------------------------------------------------------ check 6
@needs_data
@pytest.mark.skipif(not (config.RESULTS / "stage2" / "v2" / "oof_a.parquet").exists(), reason="stored Stage 2 scores not on this machine")
def test_the_harness_reproduces_the_stored_stage2_scores():
    from eval import eng_run as X
    assert X.reproduce_v2g("a", seeds=(1,)) == 0.0


# ------------------------------------------------------------------------------------------------ check 7
def test_seed_guard():
    from eval import eng_seeds as S
    from eval import msv2_seeds, s6_seeds
    from simgen.generator_v4 import SPLIT_OF_SEEDS
    for s in (81001, 82001, 82007, 82010, 82012, 83009, 72027, 72036, 95001, 82016, 12345):
        with pytest.raises(ValueError):
            S.guard(s)
    assert S.VALIDATION_SEEDS == (82013, 82014, 82015) and all(S.guard(s) == s and SPLIT_OF_SEEDS[s // 1000] == "val" for s in S.VALIDATION_SEEDS)
    assert not set(S.VALIDATION_SEEDS) & (s6_seeds.USED | set(sum(s6_seeds.FRESH.values(), ())) | msv2_seeds.USED_ELSEWHERE | set(msv2_seeds.ALL))
    assert {s % 3 for s in S.VALIDATION_SEEDS} == {0, 1, 2}


def test_validation_generation_is_refused_without_the_frozen_file_and_approval(tmp_path, monkeypatch):
    from eval import eng_seeds as S
    monkeypatch.setattr(S, "FROZEN", tmp_path / "f.json")
    monkeypatch.setattr(S, "APPROVAL", tmp_path / "a.txt")
    with pytest.raises(SystemExit):
        S.generate()


def test_nothing_under_washeej_imports_the_experiment():
    for p in Path(config.ROOT / "washeej").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="ignore")
        assert "eng_run" not in t and "eng_features" not in t and "simgen.engagement" not in t, p


# ------------------------------------------------------------------------------------------------ section 7: the rules themselves
def _gain(g, lo):
    return dict(gain_pts=g, ci95_pts=[lo, g + 1])


def _cells(worst=0.4, **bank):
    return dict(by_bank=dict(a=0.1, c=0.2, d=0.3) | bank, worst=worst)


def test_pass_rules_at_their_edges():
    from eval import eng_run as X
    ok = dict(a=0.9, c=1.0, d=0.2)
    assert X.verdict(_gain(3.0, 0.1), _cells(d=0.5), 1.5, ok)["passes"]
    assert not X.verdict(_gain(2.99, 0.1), _cells(), 2.0, ok)["rule1"]
    assert not X.verdict(_gain(4.0, 0.0), _cells(), 2.0, ok)["rule1"]
    assert not X.verdict(_gain(4.0, 1.0), _cells(c=0.51), 2.0, ok)["rule2"]
    assert not X.verdict(_gain(4.0, 1.0), _cells(), 1.9, ok)["rule3"]
    assert not X.verdict(_gain(4.0, 1.0), _cells(), 2.0, ok | dict(a=1.01))["rule3"]
    assert not X.verdict(_gain(4.0, 1.0), _cells(worst=0.51), 2.0, ok)["passes"]


def test_common_allowance_and_controls():
    from eval import eng_run as X
    yes = {b: b <= 0.2 for b in X.BETAS}
    assert X.common_allowance(yes, {b: b <= 0.1 for b in X.BETAS}) == 0.1
    assert X.common_allowance(yes, {b: False for b in X.BETAS}) is None
    assert X.control_ok([0.9] * 20, 0.9, [0.0] * 20)["ok"]
    assert not X.control_ok([1.0] * 20, 0.0, [0.0] * 20)["ok"]
    assert X.control_ok([0.0] * 20, 1.4, [0.0] * 19 + [1.5])["ok"]
    assert not X.control_ok([0.0] * 20, 1.6, [0.0] * 19 + [1.5])["ok"]


def test_the_frozen_leaf_count_is_used():
    from eval import eng_run as X
    assert all(X.leaves(b) == X.LEAVES for b in X.BANKS)

"""Generator v3, before the freeze: split calendars, test-only variants, the onset invariant and unchanged development
output. SYNTHETIC DATA ONLY."""
import hashlib

import pandas as pd
import pytest

from washeej.sim import team_generator_v3 as V3

# development output recorded BEFORE splits and variants were added: (monthly, transactions, truth, customers)
DEV_BEFORE = {
    ("pessimistic", 515): ("ea4ad51bcbf8fa5b", "b3f763feb5fc2603", "c5b43319ac45752c", "4a3fc14a30a69fa1"),
    ("pessimistic", 516): ("dd4102f6dc6aa354", "b774dd090ec14b76", "96e66ffc1f0892e0", "ebcf7e2762e6bf3e"),
    ("central", 515): ("1ea12489250dbc82", "f59bd60a40ebca12", "e11537a1d9574a42", "4a3fc14a30a69fa1"),
    ("central", 516): ("4e4b55334e9306fa", "621b272dbb939937", "6971e51ce3b4a2a3", "ebcf7e2762e6bf3e"),
    ("optimistic", 515): ("2c48cc452171abd8", "dabd61678b9b7d48", "2b634b82c5e1a80f", "4a3fc14a30a69fa1"),
    ("optimistic", 516): ("8a2504b51bb28342", "8f7ee9b3ef033958", "28f5ac2e65d6aaaf", "ebcf7e2762e6bf3e"),
    ("favourable", 515): ("e365fa5e125b91ce", "119fdbd75df23239", "bf38838000bc4bb2", "4a3fc14a30a69fa1"),
    ("favourable", 516): ("18e81f8d2b407958", "095795d6d2bbd41a", "33a91f9c4fa5055b", "ebcf7e2762e6bf3e"),
}


def _fp(df: pd.DataFrame) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(df, index=False).values.tobytes()).hexdigest()[:16]


@pytest.mark.parametrize("regime,seed", sorted(DEV_BEFORE))
def test_development_output_is_unchanged(regime, seed):
    s = V3.simulate(seed, V3.V3Config(n_customers=60, months=42, decline_share=0.3, regime=regime, cash_model="v30"))
    assert (s["truth"].variant == "").all()
    got = (_fp(s["monthly"]), _fp(s["transactions"]), _fp(s["truth"].drop(columns="variant")), _fp(s["customers"]))
    assert got == DEV_BEFORE[(regime, seed)]


def test_v31_changes_only_the_cash_movements():
    a, b = (V3.simulate(515, V3.V3Config(n_customers=80, months=42, decline_share=0.3, cash_model=c)) for c in ("v30", "v31"))
    pd.testing.assert_frame_equal(a["truth"], b["truth"])
    pd.testing.assert_frame_equal(a["customers"], b["customers"])
    pd.testing.assert_frame_equal(a["interactions"], b["interactions"])
    pd.testing.assert_frame_equal(a["payroll_files"], b["payroll_files"])
    same = ["inflow_amount", "inflow_count", "payroll_amount", "payroll_employees", "pos_volume", "ecom_volume", "loan_outstanding",
            "digital_logins", "failed_txn_count"]
    pd.testing.assert_frame_equal(a["monthly"][same], b["monthly"][same])


def test_v31_never_sends_ordinary_surplus_to_the_own_account():
    s = V3.simulate(515, V3.V3Config(n_customers=150, months=42, decline_share=0.3))
    t = s["truth"]
    healthy = set(t[t.role == "healthy"].customer_id)
    own = s["transactions"][(s["transactions"].flow == "own_out") & s["transactions"].customer_id.isin(healthy)]
    per_month = own.groupby([own.customer_id, own.date.dt.to_period("M")]).size()
    assert per_month.max() <= 2                                      # the two usual transfers, no month-end sweep on top
    assert (s["transactions"].flow == "other_payment").any()


def _onset_window(split: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Possible planned onsets of a split (48 months): from month 18 of its earliest start to month 40 of its latest."""
    starts = [pd.Timestamp(x) for x in V3.SPLIT_STARTS[split]]
    return min(starts) + pd.DateOffset(months=18), max(starts) + pd.DateOffset(months=40)


def test_onset_periods_of_the_three_splits_do_not_overlap():
    dev, val, test = (_onset_window(s) for s in ("dev", "val", "test"))
    assert dev[1] <= val[0] and val[1] <= test[0]
    for split, seed in (("dev", 71001), ("val", 72002), ("test", 73004)):
        t = V3.simulate(seed, V3.V3Config(n_customers=200, months=48, decline_share=0.3, split=split), truth_only=True)["truth"]
        d = t[t.role == "decline"]
        lo, hi = _onset_window(split)
        assert (d.onset_at >= lo).all() and (d.onset_at < hi).all(), split


def test_later_calendars_do_not_make_customers_older():
    tenure = {}
    for split, seed in (("dev", 71001), ("val", 72001), ("test", 73001)):
        s = V3.simulate(seed, V3.V3Config(n_customers=200, months=36, split=split))
        tenure[split] = float(((s["start"] - s["customers"].onboarding_date).dt.days / 365).median())
    assert abs(tenure["val"] - tenure["dev"]) < 0.9 and abs(tenure["test"] - tenure["dev"]) < 0.9


def test_variants_only_in_the_test_split():
    for split, seed in (("dev", 71001), ("val", 72001)):
        t = V3.simulate(seed, V3.V3Config(n_customers=300, months=48, decline_share=0.5, split=split), truth_only=True)["truth"]
        assert (t.variant == "").all()
    t = V3.simulate(73001, V3.V3Config(n_customers=900, months=48, decline_share=0.5, split="test"), truth_only=True)["truth"]
    d = t[t.role == "decline"]
    for name in ("two_phase", "logistic_late", "P01+P07"):
        assert d.variant.str.contains(name, regex=False).any(), name
    assert d[d.variant.str.contains("P01+P07", regex=False)].scenario_id.eq("P01").all()
    assert (t[t.role != "decline"].variant == "").all()
    assert 0.15 < (d.variant != "").mean() < 0.6


@pytest.mark.parametrize("split,seed", [("dev", 71001), ("val", 72001), ("test", 73001), ("test", 73002)])
@pytest.mark.parametrize("regime", list(V3.REGIMES))
def test_share_loss_stays_below_15_percent_until_the_onset_day(split, seed, regime):
    s = V3.simulate(seed, V3.V3Config(n_customers=250, months=48, decline_share=0.6, regime=regime, split=split), truth_only=True)
    t = s["truth"]
    for r in t[t.role == "decline"].itertuples():
        loss = s["loss"][r.customer_id]
        day = (r.onset_at - s["start"]).days
        assert loss[:day].max() < 0.15, (r.customer_id, r.scenario_id, r.variant)
        assert loss[day] >= 0.15, (r.customer_id, r.scenario_id, r.variant)


@pytest.mark.parametrize("split,seed", [("val", 72001), ("test", 73001)])
def test_regimes_share_the_population_in_every_split(split, seed):
    sims = {r: V3.simulate(seed, V3.V3Config(n_customers=60, months=42, decline_share=0.3, regime=r, split=split)) for r in V3.REGIMES}
    base = sims["central"]
    healthy = set(base["truth"][base["truth"].role == "healthy"].customer_id)
    for s in sims.values():
        pd.testing.assert_frame_equal(s["customers"], base["customers"])
        pd.testing.assert_series_equal(s["truth"].variant, base["truth"].variant)
        a = s["monthly"][s["monthly"].customer_id.isin(healthy)].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, base["monthly"][base["monthly"].customer_id.isin(healthy)].reset_index(drop=True))


def test_a_seed_cannot_produce_another_split(tmp_path):
    with pytest.raises(ValueError):
        V3.generate_v3("x", 73001, V3.V3Config(n_customers=10), out_dir=tmp_path / "x")

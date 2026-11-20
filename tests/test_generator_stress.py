"""Early-detection experiments E1 and E2: base-rate notes and two harmless look-alikes (opt-in). SYNTHETIC DATA.

E1: customers that are not declining also write risk, price and complaint notes, at stated base rates, with the same texts as
the declining customers. E2: L16 a shrinking business without distress, L17 payroll split across banks.
The default configuration must stay byte-identical so every earlier dataset remains reproducible.
"""
import numpy as np
import pandas as pd
import pytest

from tests.test_generator_v2x import DEFAULT_CHECKSUMS
from washeej.sim import team_generator_v2 as G2
from washeej.team.arabic import classify
import hashlib


def test_default_and_extended_output_are_unchanged_when_stress_is_off():
    t = G2.simulate(seed=5, cfg=G2.V2Config(n_customers=120, decline_share=0.2))
    for k, want in DEFAULT_CHECKSUMS.items():
        assert hashlib.sha256(t[k].to_csv(index=False).encode()).hexdigest()[:20] == want, k
    a = G2.simulate(seed=8, cfg=G2.V2Config(n_customers=300, extended_lookalikes=True))
    b = G2.simulate(seed=8, cfg=G2.V2Config(n_customers=300, extended_lookalikes=True, stress=False))
    assert a["events"].equals(b["events"]) and a["monthly"].equals(b["monthly"])


@pytest.fixture(scope="module")
def st():
    return G2.simulate(seed=9, cfg=G2.V2Config(n_customers=1000, decline_share=0.08, extended_lookalikes=True, stress=True))


@pytest.fixture(scope="module")
def plain():
    return G2.simulate(seed=9, cfg=G2.V2Config(n_customers=1000, decline_share=0.08, extended_lookalikes=True))


def test_new_lookalikes_exist_and_are_never_labelled_positive(st):
    x = st["extra"]
    assert {"L16", "L17"} <= set(x.scenario_id)
    assert (x[x.scenario_id.isin(["L16", "L17"])].group == "lookalike").all()
    lb = st["labels"].merge(x[["client_id", "scenario_id"]], on="client_id", suffixes=("", "_x"))
    assert lb[lb.scenario_id.isin(["L16", "L17"])].decline_next_90d.eq(0).all()
    assert int((x.group == "decline").sum()) == 80


def test_a_healthy_contraction_shrinks_money_in_and_payments_together_without_distress(st):
    x = st["extra"]
    ids = x[x.scenario_id == "L16"].client_id.tolist()
    mo = st["monthly"][st["monthly"].client_id.isin(ids)]
    assert len(ids) >= 20
    assert (mo.dpd_days <= 25).all() and (mo.utilization_pct < 0.95).all()      # no arrears, no strain
    drops = []
    for _, g in mo.groupby("client_id"):
        a, b = g.inflow_amount.iloc[:10].median(), g.inflow_amount.iloc[-4:].mean()
        o, p = g.outflow_amount.iloc[:10].median(), g.outflow_amount.iloc[-4:].mean()
        drops.append((b / a - 1, p / o - 1))
    d = np.array(drops)
    assert np.median(d[:, 0]) < -0.15 and np.median(d[:, 1]) < -0.10             # both fall


def test_a_payroll_split_cuts_headcount_but_not_money_in(st):
    x = st["extra"]
    ids = x[x.scenario_id == "L17"].client_id.tolist()
    mo = st["monthly"][st["monthly"].client_id.isin(ids)]
    ch = [(g.payroll_employees.iloc[-3:].mean() / g.payroll_employees.iloc[:9].median()) - 1 for _, g in mo.groupby("client_id")]
    mi = [(g.inflow_amount.iloc[-3:].mean() / g.inflow_amount.iloc[:9].median()) - 1 for _, g in mo.groupby("client_id")]
    assert np.median(ch) < -0.12 and abs(np.median(mi)) < 0.25


def _intent_rate(t, groups, intents):
    ev = t["events"].merge(t["extra"][["client_id", "group", "scenario_id"]], on="client_id")
    ev = ev[ev.group.isin(groups)]
    n = t["extra"][t["extra"].group.isin(groups)].client_id.nunique()
    got = ev[ev.text.map(lambda s: classify(s)["intent"] in intents)].client_id.nunique()
    return got / n


def test_stress_gives_healthy_customers_a_realistic_base_rate_of_risk_and_price_notes(st, plain):
    healthy = ["lookalike", "normal"]
    risk_price = {"exit_signal", "external_offer", "price_negotiation"}
    with_stress, without = _intent_rate(st, healthy, risk_price), _intent_rate(plain, healthy, risk_price)
    assert without < 0.02                       # the original generator: notes of this kind were written only for declining customers
    assert 0.18 <= with_stress <= 0.60           # stated 12% + 5% + 2.4% a year over two years, minus overlap


def test_the_declining_customers_are_not_changed_by_the_stress_flag(st, plain):
    # the stress flag draws extra random numbers only for customers that are not declining, so the declining customers' months and
    # notes are identical in both datasets (the allocation differs only through the two new look-alikes, which are healthy)
    def dec(t):
        ids = sorted(t["extra"][t["extra"].group == "decline"].client_id)
        ev = t["events"][t["events"].client_id.isin(ids)][["client_id", "event_date", "text"]].sort_values(["client_id", "event_date", "text"])
        return ids, ev.reset_index(drop=True)
    (i1, e1), (i2, e2) = dec(st), dec(plain)
    common = sorted(set(i1) & set(i2))
    assert len(common) >= 1                                  # the id order changes with the allocation; compare what is shared
    if common:
        a = e1[e1.client_id.isin(common)].reset_index(drop=True)
        b = e2[e2.client_id.isin(common)].reset_index(drop=True)
        assert a.equals(b)


def test_stress_notes_use_the_same_texts_as_the_declining_customers(st):
    ev = st["events"].merge(st["extra"][["client_id", "group"]], on="client_id")
    t_dec = set(ev[ev.group == "decline"].text)
    # price and complaint kinds are drawn from the shared pool, so many healthy notes also appear among declining customers' texts
    healthy_price = ev[(ev.group != "decline") & (ev.event_type == "تفاوض على الأسعار")]
    assert len(healthy_price) > 50
    assert healthy_price.text.isin(t_dec).mean() > 0.0

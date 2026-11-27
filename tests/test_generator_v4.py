"""Generator v4 (Program Phase 6; design 15_Generator_v4_Design.md, approved 27 Nov 2026). SYNTHETIC DATA ONLY.
Acceptance tests written before the generator."""
import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from canon import coverage as CV
from eval import p6_artifact_scan as S
from simgen import generator_v4 as G

CFG = dict(n_customers=160, months=42, decline_share=0.25)


@pytest.fixture(scope="module")
def sim():
    return G.simulate(515, G.V4Config(**CFG, bank="a", regime="central"))


def test_reproducible_from_seed(sim):
    again = G.simulate(515, G.V4Config(**CFG, bank="a", regime="central"))
    pd.testing.assert_frame_equal(sim["monthly"], again["monthly"])
    pd.testing.assert_frame_equal(sim["transactions"], again["transactions"])


def test_banks_are_different_populations():
    a = G.simulate(515, G.V4Config(**CFG, bank="a"), truth_only=True)["truth"]
    c = G.simulate(515, G.V4Config(**CFG, bank="c"), truth_only=True)["truth"]
    assert not set(a.customer_id) & set(c.customer_id)
    assert G.BANKS["a"]["decline_share"] != G.BANKS["d"]["decline_share"]


def test_chronology_and_availability(sim):
    tx, it, truth = sim["transactions"], sim["interactions"], sim["truth"]
    for name in ("transactions", "balances", "payroll_files", "interactions", "facility_events"):
        df = sim[name]
        assert "available_at" in df.columns, name
    assert (tx.available_at >= tx.date).all() and (it.available_at >= it.occurred_at).all()
    d = truth[truth.role == "decline"]
    assert (d.driver_at <= d.onset_at).all() and (d.onset_at <= d.outcome_at).all()


def test_daily_balance_identity_with_revisions(sim):
    tx, bal = sim["transactions"], sim["balances"]
    assert (tx.revision == 1).any()                                   # corrections exist ...
    signed = tx.assign(v=np.where(tx.direction == "in", tx.amount, -tx.amount)).groupby(["customer_id", "date"]).v.sum()
    for cid, g in list(bal.groupby("customer_id"))[:15]:              # ... and the final figures still balance
        g = g.sort_values("date")
        flows = signed.loc[cid].reindex(g.date, fill_value=0.0).to_numpy()
        np.testing.assert_allclose(g.eod_balance.to_numpy(), g.opening_balance.iloc[0] + np.cumsum(flows), atol=1.0)


def test_payroll_files_reconcile_with_transactions(sim):
    a = sim["payroll_files"].groupby("customer_id").amount.sum()
    b = sim["transactions"].query("flow == 'payroll'").groupby("customer_id").amount.sum()
    pd.testing.assert_series_equal(a.sort_index(), b.sort_index(), check_names=False, rtol=1e-6)


def test_late_and_revised_rows_change_what_was_known_at_the_time(sim):
    tx = sim["transactions"]
    assert (tx.available_at > tx.date + pd.Timedelta(days=1)).any()
    T = sim["start"] + pd.DateOffset(months=20)
    cut = G.asof_view(tx, T)
    assert G.asof_view(cut, T).equals(cut)                            # replay: deleting rows known after T changes nothing at T
    j = G.monthly_inflow(tx).merge(G.monthly_inflow(cut), on=["customer_id", "month"], how="left", suffixes=("", "_asof")).fillna(0)
    j = j[j.month < T]
    assert (j.inflow_amount.round() != j.inflow_amount_asof.round()).any()   # what was known then differs from the final figure


def test_regimes_share_the_population_and_differ_only_for_decliners():
    sims = {r: G.simulate(515, G.V4Config(**CFG, bank="a", regime=r)) for r in G.REGIMES_V4}
    base = sims["central"]
    healthy = set(base["truth"][base["truth"].role == "healthy"].customer_id)
    for r, s in sims.items():
        a = s["monthly"][s["monthly"].customer_id.isin(healthy)].reset_index(drop=True)
        b = base["monthly"][base["monthly"].customer_id.isin(healthy)].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)


def test_lead_time_regimes_are_carried_over_unchanged():
    from washeej.sim import team_generator_v3 as V3
    for r in G.REGIMES_V4:
        assert G.REGIMES[r] == V3.REGIMES[r]
    t = pd.concat([G.simulate(s, G.V4Config(n_customers=300, months=42, decline_share=0.5, regime="central"), truth_only=True)["truth"]
                   for s in (1, 2)])
    d = t[(t.role == "decline") & ~t.scenario_id.isin(["P02", "P11"])]
    assert 1 - d.has_footprint.mean() == pytest.approx(0.30, abs=0.07)


def test_accounts_key_every_transaction(sim):
    acc = sim["accounts"].set_index("account_id").customer_id
    tx = sim["transactions"]
    assert tx.account_id.isin(acc.index).all()
    assert (tx.account_id.map(acc) == tx.customer_id).all()


def test_counterparty_ids_are_opaque(sim):
    cp = sim["transactions"].counterparty_id.astype(str)
    ext = cp[sim["transactions"].flow == "collection"]
    assert ext.str.fullmatch(r"CP[0-9a-f]{10}").all()                  # no customer ID, no replacement suffix


def test_first_observable_is_never_before_the_footprint(sim):
    ob, t = sim["observable"], sim["truth"].set_index("customer_id")
    d = t[(t.role == "decline")]
    assert set(ob.customer_id) <= set(d.index)
    start = ob.customer_id.map(d.footprint_start_at.fillna(d.onset_at))
    assert (ob.first_observable_at >= start).all()


def test_every_coverage_state_occurs():
    s = G.simulate(77, G.V4Config(n_customers=160, months=42, decline_share=0.1, bank="d"))
    fb = s["feed_batches"].assign(source=lambda x: x.customer_id + "|" + x.source_name)
    avail = set(fb[fb.source_name.isin(G.BANKS["d"]["sources"])].source)
    states = set()
    for as_of in pd.date_range(s["start"] + pd.DateOffset(months=6), s["end"], freq="3MS"):
        got = fb[fb.received_at <= as_of][["source", "period", "rows"]]
        states |= set(CV.states(fb[["source", "period", "due_at"]], got, available=avail, as_of=as_of).state)
    assert {"received", "genuine_zero", "late", "missing", "unavailable", "not_due"} <= states


def test_bank_sources_follow_the_profile():
    b = G.simulate(9, G.V4Config(n_customers=60, months=30, bank="b"))
    d = G.simulate(9, G.V4Config(n_customers=60, months=30, bank="d"))
    assert set(G.delivered(b)) >= {"monthly_flows"} and "transactions" not in G.delivered(b)
    assert "payroll_files" not in G.delivered(d) and "interactions" not in G.delivered(d)


def test_healthy_liquidity_pressure_recovers():
    s = G.simulate(21, G.V4Config(n_customers=400, months=42, decline_share=0.1))
    t = s["truth"]
    assert (t.scenario_id == "T_liquidity").sum() >= 5
    assert (t[t.scenario_id == "T_liquidity"].role == "healthy").all()


# ---------------------------------------------------------------- the artifacts of v3.1 must be gone (scan, data on disk)
V4DEV = [f"p6v4_a_central_dev{i}" for i in (1, 2, 3)]


@pytest.mark.skipif(not all((G.config.SYNTH / n / "meta" / "v3_config.json").exists() for n in V4DEV),
                    reason="v4 development data not (fully) generated here")
def test_artifact_scan_finds_no_one_role_step_or_whole_flag_on_v4():
    f = S.scan(V4DEV)
    bad = f[f.flag.isin(["one_role", "step", "whole"])]
    assert bad.empty, bad[["check", "table", "value", "healthy_share", "decline_share", "flag"]].to_string()


# ---------------------------------------------------------------- separation
def test_simgen_imports_no_detection_or_product_mapping_code():
    bad = ("washeej.detect", "washeej.baselines", "washeej.team.monthly", "washeej.team.tools", "washeej.team.concern",
           "washeej.diagnose", "washeej.agent", "washeej.live", "canon", "eval")
    for p in Path(G.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else ([node.module] if isinstance(node, ast.ImportFrom) else [])
            assert not any(str(n).startswith(b) for n in names for b in bad), (p, names)


def test_product_and_canon_never_import_simgen():
    root = Path(G.__file__).resolve().parents[1]
    for p in list((root / "washeej").rglob("*.py")) + list((root / "canon").rglob("*.py")):
        assert "simgen" not in p.read_text(encoding="utf-8"), p

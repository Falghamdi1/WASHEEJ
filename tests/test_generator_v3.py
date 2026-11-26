"""Generator v3 (event level, SYNTHETIC DATA): the Phase 3 acceptance tests, written before the generator.
Design: deliverables/data_intelligence/02_Improved_Data_Architecture.md."""
import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from washeej.sim import team_generator_v3 as V3

CFG = dict(n_customers=80, months=42, decline_share=0.15)


@pytest.fixture(scope="module")
def sim():
    return V3.simulate(515, V3.V3Config(**CFG, regime="central"))


def test_reproducible_from_seed(sim):
    again = V3.simulate(515, V3.V3Config(**CFG, regime="central"))
    pd.testing.assert_frame_equal(sim["monthly"], again["monthly"])
    pd.testing.assert_frame_equal(sim["transactions"], again["transactions"])


def test_chronology(sim):
    tx, it, truth, cu = sim["transactions"], sim["interactions"], sim["truth"], sim["customers"]
    assert (tx.available_at >= tx.date).all()
    assert (it.available_at >= it.occurred_at).all()
    d = truth[truth.role == "decline"]
    assert len(d) >= 8
    assert (d.driver_at <= d.onset_at).all()
    assert (d.onset_at <= d.outcome_at).all()
    assert (d.outcome_at <= d.outcome_confirmed_at).all()
    fp = d[d.has_footprint]
    assert (fp.footprint_start_at < fp.onset_at).all()
    assert d[~d.has_footprint].footprint_start_at.isna().all()
    assert (d.legacy_onset_month >= d.onset_at.dt.to_period("M").dt.to_timestamp()).all()
    assert (tx.date >= sim["start"]).all() and (tx.date <= sim["end"]).all()


def test_daily_balance_identity(sim):
    tx, bal = sim["transactions"], sim["balances"]
    signed = tx.assign(v=np.where(tx.direction == "in", tx.amount, -tx.amount)).groupby(["customer_id", "date"]).v.sum()
    for cid, g in list(bal.groupby("customer_id"))[:15]:
        g = g.sort_values("date")
        flows = signed.loc[cid].reindex(g.date, fill_value=0.0).to_numpy()
        opening = g.opening_balance.iloc[0]
        np.testing.assert_allclose(g.eod_balance.to_numpy(), opening + np.cumsum(flows), atol=1.0)


def test_payroll_files_reconcile_with_transactions(sim):
    f, tx = sim["payroll_files"], sim["transactions"]
    a = f.groupby("customer_id").amount.sum()
    b = tx[tx.flow == "payroll"].groupby("customer_id").amount.sum()
    pd.testing.assert_series_equal(a.sort_index(), b.sort_index(), check_names=False, rtol=1e-6)


def test_monthly_schema_is_derived_from_events(sim):
    m, tx = sim["monthly"], sim["transactions"]
    cid = sim["customers"].customer_id.iloc[0]
    got = m[m.customer_id == cid].set_index("month")
    t = tx[(tx.customer_id == cid) & tx.flow.isin(V3.BUSINESS_IN)]
    exp = t.groupby(t.date.dt.to_period("M").dt.to_timestamp()).amount.sum().reindex(got.index, fill_value=0.0)
    cov = sim["coverage"]
    ok = cov[(cov.customer_id == cid) & (cov.status == "received")].month
    np.testing.assert_allclose(got.loc[ok].inflow_amount.to_numpy(), exp.loc[ok].round().to_numpy(), atol=1.0)


def test_as_of_replay_does_not_change_the_past(sim):
    """Features derived for months before T are unchanged when every row available after T is deleted."""
    T = sim["start"] + pd.DateOffset(months=24)
    full = V3.monthly_inflow(sim["transactions"])
    cut = V3.monthly_inflow(V3.asof_view(sim["transactions"], T - pd.Timedelta(days=1)))
    j = full[full.month < T].merge(cut, on=["customer_id", "month"], how="left", suffixes=("", "_cut"))
    np.testing.assert_allclose(j.inflow_amount, j.inflow_amount_cut)


def test_static_headcount_uses_no_future(sim):
    m, cu = sim["monthly"], sim["customers"]
    first = m.sort_values("month").groupby("customer_id").payroll_employees.first()
    j = cu.set_index("customer_id").employees_count
    has = first[first > 0].index
    assert (j.loc[has] == first.loc[has]).all()


def test_regimes_share_the_population_and_differ_only_for_decliners():
    sims = {r: V3.simulate(515, V3.V3Config(**CFG, regime=r)) for r in V3.REGIMES}
    base = sims["central"]
    healthy = set(base["truth"][base["truth"].role == "healthy"].customer_id)
    for r, s in sims.items():
        pd.testing.assert_frame_equal(s["customers"], base["customers"])
        pd.testing.assert_series_equal(s["truth"].set_index("customer_id").role, base["truth"].set_index("customer_id").role)
        a = s["monthly"][s["monthly"].customer_id.isin(healthy)].reset_index(drop=True)
        b = base["monthly"][base["monthly"].customer_id.isin(healthy)].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)


def test_regime_controls_the_share_with_no_precursor():
    share = {}
    for r in V3.REGIMES:
        t = pd.concat([V3.simulate(s, V3.V3Config(n_customers=300, months=42, decline_share=0.5, regime=r), truth_only=True)["truth"]
                       for s in (1, 2)])
        d = t[(t.role == "decline") & ~t.scenario_id.isin(["P02", "P11"])]      # the always-abrupt pathways
        share[r] = 1 - d.has_footprint.mean()
    assert share["pessimistic"] == pytest.approx(0.45, abs=0.07)
    assert share["central"] == pytest.approx(0.30, abs=0.07)
    assert share["optimistic"] == pytest.approx(0.15, abs=0.06)
    assert share["favourable"] == pytest.approx(0.10, abs=0.05)


def test_favourable_regime_leaves_room_for_75_percent_early_recall():
    t = V3.simulate(3, V3.V3Config(n_customers=600, months=42, decline_share=0.5, regime="favourable"), truth_only=True)["truth"]
    d = t[t.role == "decline"]
    assert (d[d.has_footprint].lead_days_planned >= 60).all()
    assert (d.lead_days_planned >= 60).mean() > 0.75                 # abrupt pathways included


def test_abrupt_exit_never_has_a_precursor():
    t = V3.simulate(9, V3.V3Config(n_customers=300, months=42, decline_share=0.5, regime="optimistic"), truth_only=True)["truth"]
    assert len(t[t.scenario_id == "P11"]) > 3 and not t[t.scenario_id == "P11"].has_footprint.any()


def test_every_note_kind_occurs_in_decliners_and_in_healthy_customers():
    """No kind of interaction may belong to one role only, or the text gives the answer away (and a rule that reads that
    kind would look perfectly specific)."""
    s = V3.simulate(31, V3.V3Config(n_customers=500, months=42, decline_share=0.5))
    it, role = s["interactions"], s["truth"].set_index("customer_id").role
    emitted = set(it.kind)
    assert emitted <= set(V3.BASE_NOTES), emitted - set(V3.BASE_NOTES)
    assert {k for v in V3.FOOTPRINT_NOTES.values() for k in v} <= set(V3.BASE_NOTES)
    for kind in V3.BASE_NOTES:
        roles = set(role.reindex(it[it.kind == kind].customer_id))
        assert {"decline", "healthy"} <= roles, (kind, roles)


def test_new_modules_do_not_import_detection_code():
    bad = ("washeej.detect", "washeej.baselines", "washeej.team.monthly", "washeej.team.tools", "washeej.team.concern",
           "washeej.diagnose", "washeej.agent", "washeej.live")
    src = Path(V3.__file__).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(src)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else ([node.module] if isinstance(node, ast.ImportFrom) else [])
        for n in names:
            assert not any(str(n).startswith(b) for b in bad), n


def test_detection_code_never_imports_the_generator():
    root = Path(V3.__file__).resolve().parents[1]
    for p in list((root / "team").rglob("*.py")) + [root / "detect.py", root / "diagnose.py", root / "agent.py"]:
        assert "team_generator_v3" not in p.read_text(encoding="utf-8"), p


def test_adapter_builds_a_dataset_the_original_engine_runs_on(tmp_path):
    from washeej.team.context import TeamContext
    man = V3.generate_v3("team_v4_smoke", 77, V3.V3Config(n_customers=40, months=36, decline_share=0.15), out_dir=tmp_path / "ds")
    assert man["status"] in ("pass", "warn")
    for f in ("public/monthly.parquet", "hidden/truth_hidden.parquet", "hidden/v3_truth_hidden.parquet", "events/transactions.parquet"):
        assert (tmp_path / "ds" / f).exists(), f
    ctx = TeamContext.load("team_v4_smoke", ds_dir=tmp_path / "ds")
    assert len(ctx.alerts) > 0                      # it runs; no performance is looked at before the generator is frozen
    pub = pd.read_parquet(tmp_path / "ds" / "public" / "monthly.parquet")
    assert not {"role", "onset_at", "scenario_id"} & set(pub.columns)

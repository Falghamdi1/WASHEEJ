"""Phase C acceptance tests: synthetic generator v2 (washeej/sim/team_generator_v2.py). SYNTHETIC DATA.

v1 stays byte-for-byte unchanged (hash guard). v2 adds strength levels, realistic noise, harmless look-alikes,
a realistic share of declining customers, more Saudi calendar effects, benign product closures and varied Arabic text,
and writes hidden truth to a separate hidden file that detection code never opens.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from washeej import config
from washeej.sim import team_generator_v2 as G2

V1_SHA256 = "0c71897f74f44b791c6cfad129a5eb91dd043538b6135d67d5e9ed64ccb8efbd"   # washeej/sim/team_generator.py, LF-normalised
DECLINE = {"S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"}


@pytest.fixture(scope="module")
def sim():
    return G2.simulate(seed=5, cfg=G2.V2Config(n_customers=600, decline_share=0.20))


def test_v1_generator_is_unchanged():
    b = (config.ROOT / "washeej" / "sim" / "team_generator.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(b).hexdigest() == V1_SHA256


def test_default_decline_share_is_a_realistic_base_rate():
    assert G2.V2Config().decline_share == pytest.approx(0.08)
    assert G2.V2Config().n_customers >= 1000


def test_same_seed_same_data_and_different_seed_different_data():
    cfg = G2.V2Config(n_customers=60, decline_share=0.2)
    a, b, c = G2.simulate(3, cfg), G2.simulate(3, cfg), G2.simulate(4, cfg)
    pd.testing.assert_frame_equal(a["monthly"], b["monthly"])
    assert not a["monthly"].inflow_amount.equals(c["monthly"].inflow_amount)


def test_every_customer_has_24_months_and_shares_are_exact(sim):
    n = sim["customers"].client_id.nunique()
    assert n == 600 and (sim["monthly"].groupby("client_id").size() == 24).all()
    x = sim["extra"]
    assert abs(int(x.scenario_id.isin(DECLINE).sum()) - 120) <= 1
    assert set(x.group) == {"decline", "distress", "recovery", "lookalike", "normal"}


def test_hidden_truth_records_strength_ramp_and_mechanism(sim):
    x = sim["extra"]
    d = x[x.group == "decline"]
    assert set(d.strength) == {"subtle", "medium", "strong"}
    assert d.ramp_months.between(2, 6).all() and d.strength_value.between(0.3, 1.0).all()
    assert d.onset.notna().all() and x[x.group == "normal"].strength.eq("").all()


def test_labels_follow_the_team_rule(sim):
    lb = sim["labels"].merge(sim["extra"][["client_id", "scenario_id", "group", "onset"]], on="client_id", suffixes=("", "_x"))
    assert lb[lb.group != "decline"].decline_next_90d.eq(0).all()            # look-alikes and normals are never positive
    d = lb[lb.group == "decline"]
    assert d.as_of_month.lt(d.onset).all()                                    # no label row on or after onset
    pos = d[d.decline_next_90d == 1]
    assert len(pos) and ((pos.onset.dt.to_period("M") - pos.as_of_month.dt.to_period("M")).map(lambda x: x.n).between(1, 3)).all()


def test_strength_changes_the_size_of_the_move(sim):
    x = sim["extra"].set_index("client_id")
    mo = sim["monthly"].set_index("client_id")
    falls = {"subtle": [], "strong": []}
    for cid, r in x[(x.scenario_id == "S01")].iterrows():
        if r.strength not in falls:
            continue
        pe = mo.loc[cid].payroll_employees.to_numpy(dtype=float)
        o = (r.onset.year - 2024) * 12 + r.onset.month - 11
        base = np.median(pe[: max(o - 5, 3)])
        falls[r.strength].append(1 - pe[o] / base)
    assert len(falls["subtle"]) >= 2 and len(falls["strong"]) >= 2
    assert np.mean(falls["strong"]) > np.mean(falls["subtle"]) + 0.2


def test_healthy_customers_are_noisy_and_heterogeneous(sim):
    mo = sim["monthly"].merge(sim["extra"][["client_id", "group", "sector"]], on="client_id")
    h = mo[mo.group == "normal"].sort_values(["client_id", "snapshot_month"])
    d = h.groupby("client_id").inflow_amount.apply(lambda s: np.log(s.clip(lower=1)).diff().dropna().std())
    assert d.median() > 0.15                                                   # v1 sits near 0.10; v2 moderate is about 0.27 (real panels 0.56-0.78)
    assert d.quantile(0.9) / d.quantile(0.1) > 2.5                             # customers differ in volatility
    contractors = h[h.sector == "مقاولات"].groupby("client_id").inflow_amount.apply(lambda s: np.log(s.clip(lower=1)).diff().dropna().std())
    others = h[h.sector != "مقاولات"].groupby("client_id").inflow_amount.apply(lambda s: np.log(s.clip(lower=1)).diff().dropna().std())
    assert contractors.median() > others.median() * 1.3


def test_ordinary_customers_close_products_for_ordinary_reasons(sim):
    pr = sim["products"].merge(sim["extra"][["client_id", "group"]], on="client_id")
    healthy = pr[pr.group.isin(["normal", "lookalike"])]
    closed = healthy[healthy.status == "مغلق"].client_id.nunique()
    assert closed / healthy.client_id.nunique() >= 0.02


def test_lookalikes_exist_and_are_never_declines(sim):
    x = sim["extra"]
    l = x[x.group == "lookalike"]
    assert l.scenario_id.nunique() >= 9 and l.mechanism.notna().all()
    assert not l.scenario_id.isin(DECLINE).any()


def test_arabic_texts_are_varied(sim):
    assert sim["events"].text.nunique() >= 250


def test_generator_does_not_import_detection_or_diagnosis_code():
    src = (config.ROOT / "washeej" / "sim" / "team_generator_v2.py").read_text(encoding="utf-8")
    for bad in ("washeej.team.monthly", "washeej.team.concern", "washeej.diagnose", "washeej.detect", "washeej.agent", "washeej.team.tools"):
        assert bad not in src


def test_workbook_builds_and_validates(tmp_path):
    cfg = G2.V2Config(n_customers=150, decline_share=0.2)
    r = G2.generate_v2("team_v2_test", seed=9, cfg=cfg, out_dir=tmp_path / "wb")
    m = G2.build_dataset("team_v2_test", r, out_dir=tmp_path / "ds")      # standard loader, then the v2 hidden extras
    assert m["status"] in ("pass", "warn")
    assert (tmp_path / "ds" / "hidden" / "v2_extra_hidden.parquet").exists()
    assert not (tmp_path / "ds" / "public" / "v2_extra_hidden.parquet").exists()
    assert "v2_extra_hidden.parquet" in config.HIDDEN_FILES

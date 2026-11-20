"""Detection loop: extended healthy look-alikes for generator v2 (opt-in). SYNTHETIC DATA.

Added because the benchmark lacked healthy customers who (a) swap one facility for another, (b) change main payer,
(c) change payroll frequency, (d) change supplier. The default configuration must stay byte-identical so every earlier
dataset (v2 dev, holdout3, fresh4) remains reproducible.
"""
import hashlib

import numpy as np
import pandas as pd
import pytest

from washeej.sim import team_generator_v2 as G2

DEFAULT_CHECKSUMS = {"monthly": "75005d3b64317721bdca", "events": "f8d1c2300c74f1f93b6e",
                     "products": "2577930b2d4dfe653839", "labels": "8b93f20df5529e6a34b8"}
NEW = ("L12", "L13", "L14", "L15")


def test_default_output_is_unchanged():
    t = G2.simulate(seed=5, cfg=G2.V2Config(n_customers=120, decline_share=0.2))
    for k, want in DEFAULT_CHECKSUMS.items():
        assert hashlib.sha256(t[k].to_csv(index=False).encode()).hexdigest()[:20] == want, k


@pytest.fixture(scope="module")
def ext():
    return G2.simulate(seed=8, cfg=G2.V2Config(n_customers=800, decline_share=0.08, extended_lookalikes=True))


def test_extended_adds_four_lookalikes_and_never_labels_them_positive(ext):
    x = ext["extra"]
    assert set(NEW) <= set(x.scenario_id)
    assert (x[x.scenario_id.isin(NEW)].group == "lookalike").all()
    lb = ext["labels"].merge(x[["client_id", "scenario_id"]], on="client_id", suffixes=("", "_x"))
    assert lb[lb.scenario_id.isin(NEW)].decline_next_90d.eq(0).all()
    assert abs(int((x.group == "decline").sum()) - 64) <= 1                   # the declining share is unchanged


def _row(ext, sc):
    x = ext["extra"]
    return x[x.scenario_id == sc].client_id.tolist()


def test_payroll_frequency_change_keeps_headcount_but_swings_the_amount(ext):
    mo = ext["monthly"].set_index("client_id")
    swings, heads = [], []
    for cid in _row(ext, "L14"):
        m = mo.loc[cid]
        on = ext["extra"].set_index("client_id").onset[cid]
        i = int((on.year - 2024) * 12 + on.month - 11)
        pa, pe = m.payroll_amount.to_numpy(float), m.payroll_employees.to_numpy(float)
        if pe.min() == 0:
            continue
        swings.append(pa[i:i + 4].max() / max(pa[i:i + 4].min(), 1))
        heads.append(abs(pe[i + 3] - pe[i - 1]) / pe[i - 1])
    assert len(swings) >= 5 and np.median(swings) > 2.0 and np.median(heads) < 0.10


def test_facility_renewal_closes_and_reopens_the_facility(ext):
    pr = ext["products"]
    ok = 0
    for cid in _row(ext, "L12"):
        w = pr[(pr.client_id == cid) & (pr.product_type == "تمويل رأس مال عامل")]
        ok += int(len(w) >= 2 and (w.status == "مغلق").any() and (w.status == "نشط").any())
    assert ok >= len(_row(ext, "L12")) * 0.8


def test_supplier_change_dips_payments_not_money_in(ext):
    mo = ext["monthly"].set_index("client_id")
    xo = ext["extra"].set_index("client_id").onset
    dips, ins = [], []
    for cid in _row(ext, "L15"):
        m, i = mo.loc[cid], int((xo[cid].year - 2024) * 12 + xo[cid].month - 11)
        out, inn = m.outflow_amount.to_numpy(float), m.inflow_amount.to_numpy(float)
        dips.append(out[i:i + 2].mean() / out[max(i - 4, 0):i].mean())
        ins.append(inn[i:i + 2].mean() / inn[max(i - 4, 0):i].mean())
    assert np.median(dips) < 0.85 and np.median(ins) > 0.85


def test_payer_change_dips_money_in_then_recovers(ext):
    mo = ext["monthly"].set_index("client_id")
    xo = ext["extra"].set_index("client_id").onset
    dip, back = [], []
    for cid in _row(ext, "L13"):
        m, i = mo.loc[cid], int((xo[cid].year - 2024) * 12 + xo[cid].month - 11)
        inn = m.inflow_amount.to_numpy(float)
        base = inn[max(i - 5, 0):i].mean()
        dip.append(inn[i:i + 2].mean() / base)
        back.append(inn[i + 4:i + 6].mean() / base if i + 6 <= len(inn) else np.nan)
    assert np.median(dip) < 0.85 and np.nanmedian(back) > 0.85


def test_extended_workbook_builds_and_validates(tmp_path):
    cfg = G2.V2Config(n_customers=150, decline_share=0.2, extended_lookalikes=True)
    r = G2.generate_v2("team_v2x_test", seed=9, cfg=cfg, out_dir=tmp_path / "wb")
    m = G2.build_dataset("team_v2x_test", r, out_dir=tmp_path / "ds")
    assert m["status"] in ("pass", "warn")

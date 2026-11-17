"""Phase 2 acceptance tests on toy series: calendar features, baselines, persistent breach, dormancy."""
from datetime import date

import numpy as np
import pandas as pd

from washeej.baselines import FitConfig, build_context, predict, prepare
from washeej.calendar import events_in_window, weekly_features
from washeej.detect import DetectConfig, breach_table, detect, dormancy_events

WEEKS = pd.date_range("2021-07-04", "2025-06-22", freq="7D")   # Sundays
CFG = FitConfig(fit_end="2024-07-06")


def test_calendar_features():
    f = weekly_features(pd.DatetimeIndex(["2025-03-09", "2025-06-01", "2024-07-21", "2025-03-30"]))
    assert f.loc["2025-03-09", "ram"] == 1.0                     # mid-Ramadan 1446
    assert f.loc["2025-06-01", ["ram", "fitr"]].sum() == 0
    assert f.loc["2024-07-21", "sal"] == 1                       # contains 27 Jul
    assert weekly_features(pd.DatetimeIndex(["2024-07-28"])).loc["2024-07-28", "sal_next"] == 1
    assert f.loc["2025-03-30", "fitr"] > 0                       # Eid al-Fitr 1446 starts 30 Mar 2025
    assert "ramadan" in events_in_window(date(2025, 3, 5), date(2025, 3, 10))
    assert events_in_window(date(2024, 9, 1), date(2024, 9, 30)) == []


def _panel(n_cust=6, ram_effect=-0.4, drop_customer=None, drop_from="2024-11-03", drop=0.5, seed=0):
    """Toy sector: weekly collections with a Ramadan effect; optionally one customer declines."""
    rng = np.random.default_rng(seed)
    f = weekly_features(WEEKS)
    rows, custs = [], []
    for i in range(n_cust):
        cid = f"C{i}"
        lvl = rng.uniform(1e5, 5e5)
        y = np.log(lvl) + ram_effect * f.ram.to_numpy() + rng.normal(0, 0.05, len(WEEKS))
        v = np.exp(y)
        if cid == drop_customer:
            v = np.where(WEEKS >= pd.Timestamp(drop_from), v * (1 - drop), v)
        rows += [dict(customer_id=cid, measure="collections_total", week_start=w, value_sar=x, n_txn=1, n_items=1,
                      n_counterparties=1) for w, x in zip(WEEKS, v)]
        custs.append(dict(customer_id=cid, sector="restaurants_cafes", onboard_date=date(2021, 7, 4)))
    return pd.DataFrame(rows), pd.DataFrame(custs)


def test_pooled_hijri_learns_ramadan_and_beats_gregorian_in_ramadan():
    panel, cust = _panel()
    p = prepare(panel, cust, CFG)
    ctx = build_context(p, ["pooled_hijri", "greg"])
    ph, pg = predict(p, "pooled_hijri", CFG, ctx), predict(p, "greg", CFG, ctx)
    ram = ph.event == 1
    err_h = np.abs(ph.y - ph.yhat)[ram].mean()
    err_g = np.abs(pg.y - pg.yhat)[pg.event == 1].mean()
    assert err_h < 0.1 < err_g


def test_lag52_constant_series():
    panel, cust = _panel(ram_effect=0.0)
    p = prepare(panel, cust, CFG)
    pr = predict(p, "lag52", CFG)
    assert (np.abs(pr.y - pr.yhat) < 0.3).all()
    assert pr.week_start.min() > pd.Timestamp(CFG.fit_end)


def test_detector_fires_on_persistent_drop_not_on_ramadan():
    panel, cust = _panel(drop_customer="C2")
    p = prepare(panel, cust, CFG)
    pred = predict(p, "pooled_hijri", CFG)
    alerts = detect(pred, DetectConfig())
    assert {a.customer_id for a in alerts} == {"C2"}             # Ramadan 2025 dip is expected, not alerted
    a = alerts[0]
    gaps = np.diff([pd.Timestamp(x.as_of) for x in alerts]) / pd.Timedelta(weeks=1)
    assert (gaps >= DetectConfig().suppress_weeks).all()           # ongoing decline re-alerts only after suppression
    assert pd.Timestamp(a.as_of) >= pd.Timestamp("2024-11-03")
    m = {x.measure: x for x in a.measures}["collections_total"]
    assert m.change_pct < -30 and m.weeks_below_band >= 4
    assert a.revenue_at_risk_sar > 0


def _pred_frame(values, expected=100.0, sigma=0.1):
    w = pd.date_range("2024-07-07", periods=len(values), freq="7D")
    y, yhat = np.log(np.asarray(values, float)), np.log(expected)
    return pd.DataFrame(dict(customer_id="C1", measure="collections_total", sector="x", week_start=w, value_sar=values,
                             y=y, yhat=yhat, sigma=sigma, expected_sar=expected, lower_sar=expected * np.exp(-sigma),
                             history_weeks=150, method="toy", event=0, z=(y - yhat) / sigma))


def test_one_week_blip_does_not_fire():
    assert detect(_pred_frame([100] * 5 + [40] + [100] * 10)) == []


def test_small_persistent_shortfall_below_materiality_does_not_fire():
    # 10% below expected for 10 weeks: statistically clear (sigma 0.05) but under the 15% materiality
    assert detect(_pred_frame([90] * 10, sigma=0.05)) == []


def test_rolling_window_matches_pandas():
    vals = list(np.linspace(100, 50, 12))
    bt = breach_table(_pred_frame(vals), DetectConfig(window=6))
    ref = pd.Series(vals).rolling(6).sum().to_numpy()
    assert np.allclose(bt.act_w.to_numpy()[5:], ref[5:])
    assert np.isnan(bt.act_w.to_numpy()[:5]).all()


def test_dormancy_only_for_regular_adopted_products():
    days = pd.date_range("2023-07-27", "2024-12-27", freq="MS") + pd.Timedelta(days=26)
    stop = pd.Timestamp("2024-09-01")
    tx = pd.DataFrame([dict(customer_id=c, product_code="PAYROLL", value_date=d.date(), flow_type="payroll_run")
                       for c in ("C1", "C2") for d in days if c == "C2" or d < stop])
    hold = pd.DataFrame([dict(customer_id="C1", product_code="PAYROLL", adopted_date=date(2023, 1, 1)),
                         dict(customer_id="C2", product_code="PAYROLL", adopted_date=date(2023, 1, 1)),
                         dict(customer_id="C3", product_code="POS", adopted_date=None)])
    weeks = pd.date_range("2024-07-07", "2025-01-26", freq="7D")
    ev = dormancy_events(tx, hold, weeks, pd.Timestamp("2024-07-06"), DetectConfig())
    assert list(ev.customer_id) == ["C1"]
    assert ev.days_since.iloc[0] > 70


def test_tiered_detection_alert_needs_both_baselines():
    from washeej.detect import detect_tiered
    drop = _pred_frame([100] * 4 + [50] * 10)                  # both baselines see a persistent drop
    flat = _pred_frame([100] * 14)
    secondary_only = drop.copy()
    a = detect_tiered(drop.assign(method="p"), drop.assign(method="s"))
    assert [x.tier for x in a] == ["alert"] and len(a[0].corroborated_by) == 2
    w = detect_tiered(flat.assign(method="p"), secondary_only.assign(method="s"))
    assert [x.tier for x in w] == ["watch"]
    assert detect_tiered(flat.assign(method="p"), flat.assign(method="s")) == []

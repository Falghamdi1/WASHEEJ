"""Change detection.

1. Persistent breach (per customer x collections measure, weekly):
   a week is a *breach* when z = (y - yhat) / sigma < -z_breach;
   an alert fires at week t when, over the last `window` weeks,
     - at least `min_breaches` weeks breach, AND
     - total actual is at least `material` below total expected, AND
     - mean z <= -z_window.
   One-week blips cannot fire it; a sustained shortfall must be both statistically unusual for this
   customer and material in SAR.
2. Product dormancy (per adopted product with regular past usage): an alert fires when a product the
   customer used regularly has had no usage for longer than its dormancy window (taxonomy).

Anomaly score = -mean z over the window (a magnitude, not a probability).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from washeej.calendar import events_in_window
from washeej.schemas import Alert, MeasureChange, Window
from washeej.taxonomy import PRODUCTS, flows_for_product

DORMANCY_PRODUCTS = ("PAYROLL", "POS", "ECOM")


@dataclass(frozen=True)
class DetectConfig:
    # Frozen 17 Nov 2026 after a grid search on the SYNTHETIC dev set only (window 6/8, breaches 4-6,
    # z_window 1.2-1.8, material 15-25%); same rule for every baseline method. Holdout not used.
    window: int = 8
    min_breaches: int = 6
    z_breach: float = 1.0
    z_window: float = 1.5
    material: float = 0.15
    suppress_weeks: int = 13           # after an alert, do not re-alert the same customer for this long
    dormancy_regular_share: float = 0.8


def breach_table(pred: pd.DataFrame, cfg: DetectConfig) -> pd.DataFrame:
    """Rolling window statistics per series and week."""
    p = pred.sort_values(["customer_id", "measure", "week_start"]).reset_index(drop=True)
    p["breach"] = (p.z < -cfg.z_breach).astype(int)
    w = cfg.window
    pos = p.groupby(["customer_id", "measure"], sort=False).cumcount().to_numpy()
    valid = pos >= w - 1

    def roll_sum(col):   # vectorised rolling sum within each series (rows are contiguous per series)
        x = p[col].to_numpy(dtype=float)
        nan = np.isnan(x)   # a missing value (no expectation yet, or a month not received) voids only the windows containing it
        cs = np.concatenate([[0.0], np.cumsum(np.where(nan, 0.0, x))])
        cn = np.concatenate([[0], np.cumsum(nan)])
        idx = np.arange(len(p))
        lo = np.maximum(idx + 1 - w, 0)
        out = cs[idx + 1] - cs[lo]
        return np.where(valid & (cn[idx + 1] - cn[lo] == 0), out, np.nan)

    p["n_breach"] = roll_sum("breach")
    p["z_mean"] = roll_sum("z") / w
    p["act_w"] = roll_sum("value_sar")
    p["exp_w"] = roll_sum("expected_sar")
    p["low_w"] = roll_sum("lower_sar")
    p["change_w"] = p.act_w / p.exp_w.where(p.exp_w > 0) - 1
    p["fire"] = ((p.n_breach >= cfg.min_breaches) & (p.change_w <= -cfg.material) & (p.z_mean <= -cfg.z_window)).astype(bool)
    return p


def dormancy_events(txns: pd.DataFrame, holdings: pd.DataFrame, weeks: pd.DatetimeIndex,
                    lookback_end: pd.Timestamp, cfg: DetectConfig) -> pd.DataFrame:
    """For each (customer, product) used regularly in the 12 months before `lookback_end`,
    the first week in `weeks` at which days since last use exceed the product's dormancy window."""
    adopted = holdings[holdings.adopted_date.notna() & holdings.product_code.isin(DORMANCY_PRODUCTS)]
    t = txns[txns.product_code.isin(DORMANCY_PRODUCTS)][["customer_id", "product_code", "value_date", "flow_type"]].copy()
    t["value_date"] = pd.to_datetime(t.value_date)
    out = []
    lb0 = lookback_end - pd.Timedelta(days=365)
    for (cid, prod), g in t.groupby(["customer_id", "product_code"]):
        if not ((adopted.customer_id == cid) & (adopted.product_code == prod)).any():
            continue
        usage = g[g.flow_type.isin([f for f in flows_for_product(prod) if not f.endswith("refund")])].value_date
        past = usage[(usage > lb0) & (usage <= lookback_end)]
        months = past.dt.to_period("M").nunique()
        if months < 12 * cfg.dormancy_regular_share:
            continue
        dates = np.sort(usage.to_numpy())
        limit = PRODUCTS[prod].dormancy_days
        for w in weeks:
            asof = w + pd.Timedelta(days=6)
            prior = dates[dates <= np.datetime64(asof)]
            if len(prior) == 0:
                continue
            gap = (asof - pd.Timestamp(prior[-1])).days
            if gap > limit:
                out.append(dict(customer_id=cid, product_code=prod, week_start=w, last_use=pd.Timestamp(prior[-1]),
                                days_since=gap, dormancy_days=limit))
                break
    return pd.DataFrame(out, columns=["customer_id", "product_code", "week_start", "last_use", "days_since", "dormancy_days"])


def detect(pred: pd.DataFrame, cfg: DetectConfig = DetectConfig(), dormancy: pd.DataFrame | None = None,
           detector_name: str | None = None) -> list[Alert]:
    """Walk forward through the prediction weeks and emit alerts (first trigger per customer, then
    suppressed for `suppress_weeks`)."""
    bt = breach_table(pred, cfg)
    method = pred.method.iloc[0] if len(pred) else "none"
    name = detector_name or f"persistent_breach_v1[{method}]"
    fires = bt[bt.fire][["customer_id", "week_start"]].assign(kind="breach")
    if dormancy is not None and len(dormancy):
        fires = pd.concat([fires, dormancy[["customer_id", "week_start"]].assign(kind="dormancy")])
    alerts, last = [], {}
    order = fires.sort_values(["week_start", "customer_id"]).drop_duplicates(["customer_id", "week_start"])
    for _, row in order.iterrows():
        cid, wk = row.customer_id, row.week_start
        if cid in last and wk < last[cid] + pd.Timedelta(weeks=cfg.suppress_weeks):
            continue
        last[cid] = wk
        alerts.append(_make_alert(len(alerts) + 1, cid, wk, bt, dormancy, cfg, name))
    return alerts


def detect_tiered(primary: pd.DataFrame, secondary: pd.DataFrame, cfg: DetectConfig = DetectConfig(),
                  dormancy: pd.DataFrame | None = None) -> list[Alert]:
    """Two-tier detection. `primary` (calendar-aware) supplies the numbers shown to the RM;
    `secondary` (same-week-last-year) is an independent check.
      tier "alert": both baselines fire in the same week, or a regularly used product went dormant
      tier "watch": only one baseline fires
    Each tier is suppressed separately for `suppress_weeks` per customer; a watch can be followed by
    an alert when the second baseline confirms."""
    bp, bs = breach_table(primary, cfg), breach_table(secondary, cfg)
    names = (f"persistent_breach_v1[{primary.method.iloc[0]}]", f"persistent_breach_v1[{secondary.method.iloc[0]}]")
    fp = bp[bp.fire].groupby(["customer_id", "week_start"]).size().rename("p")
    fs = bs[bs.fire].groupby(["customer_id", "week_start"]).size().rename("s")
    ev = pd.concat([fp, fs], axis=1).fillna(0).reset_index()
    if dormancy is not None and len(dormancy):
        d = dormancy.groupby(["customer_id", "week_start"]).size().rename("d").reset_index()
        ev = ev.merge(d, on=["customer_id", "week_start"], how="outer").fillna(0)
    else:
        ev["d"] = 0
    ev = ev.sort_values(["week_start", "customer_id"])
    alerts, last = [], {}
    for _, r in ev.iterrows():
        cid, wk = r.customer_id, r.week_start
        both = r.p > 0 and r.s > 0
        tier = "alert" if (both or r.d > 0) else "watch"
        key = (cid, tier)
        if key in last and wk < last[key] + pd.Timedelta(weeks=cfg.suppress_weeks):
            continue
        last[key] = wk
        if r.p > 0 or (r.d > 0 and r.s == 0):
            bt, name = bp, names[0]
        else:
            bt, name = bs, names[1]
        a = _make_alert(len(alerts) + 1, cid, wk, bt, dormancy, cfg, name)
        a.tier = tier
        a.corroborated_by = [n for n, f in zip(names + ("product_dormancy_v1",), (r.p, r.s, r.d)) if f > 0]
        alerts.append(a)
    return alerts


def _make_alert(n, cid, wk, bt, dormancy, cfg, name) -> Alert:
    cur = bt[(bt.customer_id == cid) & (bt.week_start == wk)]
    start = wk - pd.Timedelta(weeks=cfg.window - 1)
    end = wk + pd.Timedelta(days=6)
    measures = []
    for _, r in cur.iterrows():
        if not np.isfinite(r.act_w) or not np.isfinite(r.exp_w):
            continue
        measures.append(MeasureChange(measure=r.measure, actual_sar=round(float(r.act_w), 2),
                                      expected_sar=round(float(r.exp_w), 2), lower_band_sar=round(float(r.low_w), 2),
                                      change_pct=round(float(r.change_w) * 100, 1) if np.isfinite(r.change_w) else 0.0,
                                      weeks_below_band=int(r.n_breach), weeks_in_window=cfg.window))
    firing = cur[cur.fire]
    dorm = dormancy[(dormancy.customer_id == cid) & (dormancy.week_start == wk)] if dormancy is not None and len(dormancy) else pd.DataFrame()
    if len(firing):
        pref = firing.set_index("measure")
        trig = "collections_total" if "collections_total" in pref.index else pref.z_mean.idxmin()
        score = float(-pref.loc[trig, "z_mean"])
        det = name
    else:
        trig = f"product_dormancy:{dorm.product_code.iloc[0]}"
        score = float(dorm.days_since.iloc[0] / dorm.dormancy_days.iloc[0])
        det = "product_dormancy_v1"
    coll = cur[cur.measure == "collections_total"]
    rar = float(max(coll.exp_w.iloc[0] - coll.act_w.iloc[0], 0)) if len(coll) and np.isfinite(coll.exp_w.iloc[0]) else None
    hist = int(cur.history_weeks.max()) if len(cur) else 0
    return Alert(alert_id=f"AL-{n:05d}", customer_id=cid, as_of=end.date(), window=Window(start=start.date(), end=end.date()),
                 detector=det, measures=measures, trigger_measure=trig, anomaly_score=round(score, 3),
                 history_weeks=hist, calendar_overlap=events_in_window(start, end),
                 revenue_at_risk_sar=round(rar, 2) if rar is not None else None)

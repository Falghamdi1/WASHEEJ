"""Program Stage 2: the one feature table (protocol docs/program/02_Stage2_Protocol.md section 4.1). SYNTHETIC DATA ONLY.
One row per customer and assessment month, built from a FIRST-RELEASE copy (eval/p7_harness.first_release) and the
public event tables only. It never reads the hidden truth. Code under eval/; nothing here is imported by washeej/.

Columns are the Phase 7 indicators the bank delivers (eval/event_features, per bank as in p6_signals.COLS) plus the NEW
ones below. A month the bank did not receive is missing, never zero.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from eval import event_features as F
from eval import p6_signals as P6
from eval import p7_harness as H
from washeej import config
from washeej.calendar import _hijri
from washeej.team.monthly import long_panel, predict_monthly

OUT = config.RESULTS / "stage2" / "features"
NEW = ["inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "months_below_expected", "inflow_vol_12m",
       "products_held_change_12m", "ramadan_share_m", "ramadan_share_next", "months_received_12m",
       "prev_month_late", "prev_month_missing"]
KEYS = ["customer_id", "month", "received", "mi"]


def columns(bank: str) -> list[str]:
    """Model columns a bank delivers: the Phase 7 set (p6_signals.COLS) plus the new ones (all derive from the monthly
    table, coverage and products, which every bank delivers)."""
    return list(P6.COLS[bank]) + NEW


def month_ramadan_share(month: pd.Timestamp) -> float:
    """Share of the month's days in Hijri month 9 (Umm al-Qura, as washeej/calendar.py). Known in advance: not leakage."""
    days = pd.date_range(month, month + pd.offsets.MonthEnd(0))
    return float(np.mean([_hijri(d.year, d.month, d.day)[0] == 9 for d in days]))


def _base(src: str, fr: str, bank: str) -> pd.DataFrame:
    """The Phase 7 indicators for one dataset (events from the source folder, public tables from the first-release copy)."""
    s, d = config.SYNTH / src, config.SYNTH / fr
    pub = lambda t: pd.read_parquet(d / "public" / f"{t}.parquet")
    ev = lambda t: pd.read_parquet(s / "events" / f"{t}.parquet") if (s / "events" / f"{t}.parquet").exists() else None
    cov, cust = pub("data_coverage"), pub("customers")[["customer_id", "sector"]]
    if bank == "b":
        return F.monthly_only(pub("monthly"), cov, cust)
    dt, o = "datetime64[ns]", "object"
    bal = ev("balances")
    bal = bal[bal.available_at <= bal.date.dt.to_period("M").dt.to_timestamp() + pd.offsets.MonthEnd(0)]
    pf = ev("payroll_files") if ev("payroll_files") is not None else P6._empty(
        dict(customer_id=o, cycle=dt, submitted_at=dt, due_date=dt, available_at=dt, beneficiaries=float))
    it = ev("interactions") if ev("interactions") is not None else P6._empty(dict(customer_id=o, available_at=dt, text=o, event_type=o))
    return F.build(dict(transactions=ev("transactions"), balances=bal, coverage=cov, monthly=pub("monthly"), customers=cust,
                        payroll_files=pf, facility_events=ev("facility_events"), interactions=it))


def _wide(df: pd.DataFrame, col: str, customers, months, received: pd.DataFrame) -> pd.DataFrame:
    w = F._Wide(customers, months).pivot(df.set_index(["customer_id", "month"])[col], fill=np.nan)
    return w.where(received)


def _slope(x: np.ndarray) -> float:
    ok = np.isfinite(x)
    if ok.sum() < 4:
        return np.nan
    t = np.arange(len(x))[ok]
    return float(np.polyfit(t, x[ok], 1)[0])


def _extras(fr: str) -> pd.DataFrame:
    d = config.SYNTH / fr / "public"
    return extras_from(pd.read_parquet(d / "monthly.parquet"), pd.read_parquet(d / "data_coverage.parquet"),
                       pd.read_parquet(d / "products.parquet"), pd.read_parquet(d / "customers.parquet"))


def extras_from(mo: pd.DataFrame, cov: pd.DataFrame, prod: pd.DataFrame, cust: pd.DataFrame) -> pd.DataFrame:
    """The NEW columns from in-memory tables (so a test can cut the tables at a month and compare)."""
    customers = np.sort(cust.customer_id.unique())
    months = pd.DatetimeIndex(np.sort(cov.month.unique()), name="month")
    W = F._Wide(customers, months)
    rec = W.pivot(cov.assign(v=(cov.status == "received").astype(float)).set_index(["customer_id", "month"]).v).astype(bool)
    y = _wide(mo, "inflow_amount", customers, months, rec)
    ly = np.log1p(y)
    out: dict[str, pd.DataFrame] = {}
    out["inflow_ratio_own"] = F._ratio(y, 3)                                                  # Phase 7 ratio WITHOUT the sector adjustment
    usual12 = y.T.shift(3).rolling(12, min_periods=8).median().T
    out["inflow_ratio_3m"] = (F._recent(y, 3) / usual12.where(usual12 > 1e-9)).clip(0, 20)
    out["inflow_slope_6m"] = ly.T.rolling(6, min_periods=4).apply(_slope, raw=True).T
    out["inflow_vol_12m"] = ly.T.diff().rolling(12, min_periods=8).std().T
    for k in ("inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "inflow_vol_12m"):
        out[k] = out[k].where(rec)                                          # a month not received is missing, never a number
    # persistence: consecutive months with money in below the engine's own expectation (level6_sector, z < -1)
    pan = long_panel(mo, prod, cov)
    pr = predict_monthly(pan[pan.measure == "inflow_amount"], cust)["level6_sector"][["customer_id", "week_start", "z"]]
    pr = pr.rename(columns={"week_start": "month"})
    below = pr.assign(b=(pr.z < -1.0)).sort_values(["customer_id", "month"])
    grp = (~below.b).groupby(below.customer_id).cumsum()
    below["run"] = below.b.groupby([below.customer_id, grp]).cumsum()
    out["months_below_expected"] = W.pivot(below.set_index(["customer_id", "month"]).run, fill=np.nan).where(rec)
    # product use: products held at the end of the month against 12 months earlier (a close date after the month is not used)
    held = pd.DataFrame({m: _held(prod, m + pd.offsets.MonthEnd(0)).reindex(customers).fillna(0).to_numpy() for m in months}, index=customers)
    out["products_held_change_12m"] = (held - held.T.shift(12).T).where(rec)
    # coverage
    out["months_received_12m"] = rec.astype(float).T.rolling(12, min_periods=1).sum().T.where(rec)
    st = W.pivot(cov.assign(v=cov.status.eq("late").astype(float)).set_index(["customer_id", "month"]).v)
    ms = W.pivot(cov.assign(v=cov.status.isin(["missing", "unavailable"]).astype(float)).set_index(["customer_id", "month"]).v)
    out["prev_month_late"] = st.T.shift(1).T.where(rec)
    out["prev_month_missing"] = ms.T.shift(1).T.where(rec)
    idx = pd.MultiIndex.from_product([customers, months], names=["customer_id", "month"])
    f = pd.DataFrame({k: v.reindex(index=customers, columns=months).to_numpy().ravel() for k, v in out.items()}, index=idx).reset_index()
    sh = {m: month_ramadan_share(m) for m in months}
    f["ramadan_share_m"] = f.month.map(sh)
    f["ramadan_share_next"] = (f.month + pd.offsets.MonthBegin(1)).map(lambda m: sh[m] if m in sh else month_ramadan_share(m))
    return f


def _held(prod: pd.DataFrame, at: pd.Timestamp) -> pd.Series:
    ok = (prod.open_date <= at) & (prod.close_date.isna() | (prod.close_date > at))
    return prod[ok].groupby("customer_id").size().astype(float)


def table(src: str, fr: str, bank: str) -> pd.DataFrame:
    """customer x month, all received months, bank-specific columns. Cached under stage2/features."""
    path = OUT / f"{fr}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    base = _base(src, fr, bank)
    f = base.merge(_extras(fr), on=["customer_id", "month"], how="left")
    keep = KEYS + [c for c in columns(bank) if c in f.columns]
    f = f[keep]
    f["A"] = H.assessment_date(f.month, bank)               # assessment date: the first moment the month's data may be used
    OUT.mkdir(parents=True, exist_ok=True)
    f.to_parquet(path, index=False)
    return f

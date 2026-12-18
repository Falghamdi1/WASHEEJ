"""V2-G features, ported verbatim from eval/event_features.py, eval/p6_signals.py and eval/s2_features.py (Program Stage 7
Part A, docs/program/23_Stage7_Plan.md, approved 18 Dec 2026). SYNTHETIC DATA ONLY.

Same definitions, same order of operations: test A3 (tests/test_s7_v2g.py) checks this table against the cached Stage 2
tables value for value, missing for missing. Do not edit a definition here without editing the frozen spec's protocol: the
frozen models were trained on exactly these columns.

One row per customer and data month, built from a FIRST-RELEASE copy (public tables) and the source dataset's event tables
(available_at on or before the end of the month). The answer key is never opened. A month the bank did not receive is
missing, never zero. Nothing is written to disk.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from washeej.calendar import _hijri
from washeej.team import arabic as A
from washeej.team.monthly import long_panel, predict_monthly

CATEGORIES = {
    "payers": ["payer_lost_n", "payer_lost_share", "payer_count_ratio", "collections_ratio"],
    "balances": ["bal_mean_ratio", "bal_min_ratio", "buffer_ratio"],
    "payroll": ["pay_benef_ratio", "pay_files_ratio", "pay_late_excess"],
    "own_account": ["own_out_ratio", "own_out_excess_share"],
    "card_sales": ["card_ratio"],
    "facility": ["fac_early_repay", "fac_renewal"],
    "engagement": ["logins_ratio", "users_ratio", "failed_ratio"],
    "notes": ["note_exit_signal", "note_external_offer", "note_price_negotiation", "note_service_failure", "note_complaint",
              "note_distress", "note_management_change", "note_statement_request", "note_seasonal_explanation", "note_other_bank",
              "note_type_lender", "note_type_user_removed", "note_type_clearance"],
}
MONTHLY_ONLY = ["inflow_ratio", "outflow_ratio", "m_balance_ratio", "headcount_ratio", "payroll_amt_ratio", "m_own_ratio",
                "logins_ratio", "users_ratio", "failed_ratio", "card_ratio"]
EVENT_TYPES = {"استعلام ائتماني من بنك آخر": "note_type_lender", "إلغاء مستخدم": "note_type_user_removed", "طلب خطاب مخالصة": "note_type_clearance"}
ALL = [c for v in CATEGORIES.values() for c in v] + [c for c in MONTHLY_ONLY if c not in ("logins_ratio", "users_ratio", "failed_ratio", "card_ratio")]
NO_PAYROLL_NOTES = [c for c in ALL if c not in CATEGORIES["payroll"] + CATEGORIES["notes"]]
COLS = {"a": ALL, "c": ALL, "d": NO_PAYROLL_NOTES, "b": MONTHLY_ONLY}             # eval/p6_signals.COLS


def _m(s: pd.Series) -> pd.Series:
    return s.dt.to_period("M").dt.to_timestamp()


def _late_for_month(df: pd.DataFrame, month: pd.Series) -> pd.DataFrame:
    """Rows that were not available by the end of their own data month are dropped (they could not be used for it)."""
    return df[df.available_at <= month + pd.offsets.MonthEnd(0)]


class _Wide:
    """customer x month matrices."""

    def __init__(self, customers, months):
        self.c, self.t = pd.Index(customers, name="customer_id"), pd.DatetimeIndex(months, name="month")

    def pivot(self, s: pd.Series, fill=0.0) -> pd.DataFrame:
        w = s.unstack("month") if len(s) else pd.DataFrame()
        return w.reindex(index=self.c, columns=self.t, fill_value=fill).astype(float).fillna(fill)


def _usual(w: pd.DataFrame) -> pd.DataFrame:
    return w.T.shift(3).rolling(6, min_periods=4).median().T


def _recent(w: pd.DataFrame, k: int) -> pd.DataFrame:
    return w.T.rolling(k, min_periods=1).mean().T


def _ratio(w: pd.DataFrame, k: int = 2, floor: float = 1e-9) -> pd.DataFrame:
    u = _usual(w)
    return (_recent(w, k) / u.where(u > floor)).clip(0, 20)


def build(data: dict) -> pd.DataFrame:
    cov = data["coverage"]
    customers = np.sort(data["customers"].customer_id.unique())
    months = np.sort(cov.month.unique())
    W = _Wide(customers, months)
    ok = cov.assign(v=(cov.status == "received").astype(float)).set_index(["customer_id", "month"]).v
    received = W.pivot(ok, fill=0.0).astype(bool)

    def mask(w):                                    # a month the bank did not receive is missing, never zero
        return w.where(received)

    out: dict[str, pd.DataFrame] = {}

    # ------------------------------------------------------------------ transactions
    tx = data["transactions"]
    tx = tx.assign(month=_m(tx.date))
    tx = _late_for_month(tx, tx.month)

    def msum(flows):
        s = tx[tx.flow.isin(flows)].groupby(["customer_id", "month"]).amount.sum()
        return mask(W.pivot(s))

    coll = tx[tx.flow == "collection"]
    pm = coll.groupby(["customer_id", "counterparty_id", "month"], sort=False).amount.sum()
    amt = pm.unstack("month").reindex(columns=W.t).fillna(0.0)          # (customer, payer) x month
    paid = amt > 0
    cid = amt.index.get_level_values("customer_id")
    # regular payer at m: paid in >= 4 of months m-8..m-3; lost: nothing in m-1..m
    p = paid.to_numpy()
    a = amt.to_numpy()
    lost_n, lost_v, reg_v = (np.zeros(p.shape) for _ in range(3))
    for j in range(8, len(W.t)):
        regular = p[:, j - 8:j - 2].sum(axis=1) >= 4
        value = a[:, j - 8:j - 2].mean(axis=1)
        gone = regular & ~p[:, j - 1:j + 1].any(axis=1)
        lost_n[:, j] = gone
        lost_v[:, j] = np.where(gone, value, 0)
        reg_v[:, j] = value                                             # all payers' usual value, the denominator
    by = lambda x: pd.DataFrame(x, index=cid, columns=W.t).groupby(level=0).sum().reindex(W.c).fillna(0.0)
    usable = pd.Series(np.arange(len(W.t)) >= 8, index=W.t)
    two = received & received.T.shift(1, fill_value=False).T            # a missing month would look like every payer leaving
    out["payer_lost_n"] = by(lost_n).where(two).loc[:, usable.values]
    out["payer_lost_share"] = (by(lost_v) / by(reg_v).where(lambda x: x > 0)).where(two).loc[:, usable.values]
    out["payer_count_ratio"] = _ratio(mask(by(p.astype(float))))
    collections = msum(["collection"])
    card = msum(["pos", "ecom"])
    sector = data["customers"].set_index("customer_id").sector.reindex(W.c)

    def sector_adj(w):                              # same-month median of sector peers neutralises calendar effects
        return w - w.groupby(sector).transform("median")

    out["collections_ratio"] = sector_adj(_ratio(collections, 3))
    card_r = _ratio(card, 3, floor=1.0)
    out["card_ratio"] = sector_adj(card_r)
    own = msum(["own_out"])                          # monthly sums only (register section 5)
    own_u = _usual(own)
    out["own_out_ratio"] = (_recent(own, 2) / own_u.clip(lower=1.0)).clip(0, 50).where(own_u.notna())
    out["own_out_excess_share"] = ((_recent(own, 2) - own_u) / _usual(collections).where(lambda x: x > 0)).clip(-2, 2)
    outgoing = msum(["supplier", "payroll", "tax", "fee", "other_payment"])

    # ------------------------------------------------------------------ balances
    bal = data["balances"]
    g = bal.groupby(["customer_id", _m(bal.date).rename("month")]).eod_balance
    bmean, bmin = mask(W.pivot(g.mean())), mask(W.pivot(g.min()))
    out["bal_mean_ratio"] = _ratio(bmean)
    out["bal_min_ratio"] = _ratio(bmin)
    out["buffer_ratio"] = _ratio(bmean / _recent(outgoing, 3).where(lambda x: x > 0))

    # ------------------------------------------------------------------ payroll files
    pf = data["payroll_files"]
    pf = _late_for_month(pf, pf.cycle)
    g = pf.assign(late=(pf.submitted_at > pf.due_date).astype(float)).groupby([pf.customer_id, pf.cycle.rename("month")])
    files = mask(W.pivot(g.size().astype(float)))
    has = _usual(files) > 0
    out["pay_files_ratio"] = _ratio(files).where(has)
    out["pay_benef_ratio"] = _ratio(mask(W.pivot(g.beneficiaries.sum()))).where(has)
    late = mask(W.pivot(g.late.mean(), fill=np.nan))
    out["pay_late_excess"] = (late.T.rolling(3, min_periods=1).mean().T - late.T.shift(3).rolling(6, min_periods=4).mean().T)

    # ------------------------------------------------------------------ facility events (not feed dependent)
    fe = data["facility_events"]
    for col, kind in (("fac_early_repay", "early_repayment"), ("fac_renewal", "renewal")):
        e = fe[fe.event == kind]
        w = W.pivot(e.groupby(["customer_id", _m(e.available_at).rename("month")]).size().astype(float))
        out[col] = w.T.rolling(6, min_periods=1).sum().T.clip(0, 1)

    # ------------------------------------------------------------------ notes, read by the product's Arabic reader
    it = data["interactions"]
    texts = {t: A.classify(t) for t in it.text.unique()}
    intent = it.text.map(lambda t: "note_" + texts[t]["intent"])
    other = it.text.map(lambda t: texts[t]["other_bank_reference"])
    month = _m(it.available_at)

    def count4(sel):
        w = W.pivot(it[sel].groupby([it.customer_id[sel], month[sel].rename("month")]).size().astype(float))
        return w.T.rolling(4, min_periods=1).sum().T

    for col in CATEGORIES["notes"]:
        if col.startswith("note_type_"):
            et = next(k for k, v in EVENT_TYPES.items() if v == col)
            out[col] = count4(it.event_type == et)
        elif col == "note_other_bank":
            out[col] = count4(other)
        else:
            out[col] = count4(intent == col)

    # ------------------------------------------------------------------ monthly team schema (engagement, and "monthly only")
    mo = data["monthly"]
    mw = lambda c: mask(W.pivot(mo.set_index(["customer_id", "month"])[c], fill=np.nan))
    out["logins_ratio"] = _ratio(mw("digital_logins"))
    out["users_ratio"] = _ratio(mw("active_users"))
    out["failed_ratio"] = (_recent(mw("failed_txn_count"), 2) / _usual(mw("failed_txn_count")).clip(lower=0.5)).clip(0, 20)
    out["inflow_ratio"] = sector_adj(_ratio(mw("inflow_amount"), 3))
    out["outflow_ratio"] = sector_adj(_ratio(mw("outflow_amount"), 3))
    out["m_balance_ratio"] = _ratio(mw("avg_balance"))
    out["headcount_ratio"] = _ratio(mw("payroll_employees"))
    out["payroll_amt_ratio"] = _ratio(mw("payroll_amount"))
    mown = mw("own_transfer_out_other_banks")
    out["m_own_ratio"] = (_recent(mown, 2) / _usual(mown).clip(lower=1.0)).clip(0, 50).where(_usual(mown).notna())

    idx = pd.MultiIndex.from_product([W.c, W.t], names=["customer_id", "month"])
    f = pd.DataFrame({k: v.reindex(index=W.c, columns=W.t).to_numpy().ravel() for k, v in out.items()}, index=idx)
    f["received"] = received.to_numpy().ravel()
    f["mi"] = np.tile(np.arange(len(W.t)), len(W.c))
    return f.reset_index()


def monthly_only(monthly: pd.DataFrame, coverage: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    """MONTHLY_ONLY from the team monthly schema alone, so that it also runs on datasets without event tables."""
    empty = lambda cols: pd.DataFrame({c: pd.Series(dtype=t) for c, t in cols.items()})
    d, s = "datetime64[ns]", "object"
    f = build(dict(
        transactions=empty(dict(customer_id=s, date=d, flow=s, counterparty_id=s, amount=float, available_at=d)),
        balances=empty(dict(customer_id=s, date=d, eod_balance=float)),
        payroll_files=empty(dict(customer_id=s, cycle=d, submitted_at=d, due_date=d, available_at=d, beneficiaries=float)),
        facility_events=empty(dict(customer_id=s, event=s, available_at=d)),
        interactions=empty(dict(customer_id=s, available_at=d, text=s, event_type=s)),
        coverage=coverage, monthly=monthly, customers=customers))
    # card sales come from transactions in `build`; here they come from the monthly table
    c, t = np.sort(customers.customer_id.unique()), pd.DatetimeIndex(np.sort(coverage.month.unique()), name="month")
    W = _Wide(c, t)
    ok = W.pivot(coverage.assign(v=(coverage.status == "received").astype(float)).set_index(["customer_id", "month"]).v).astype(bool)
    card = W.pivot((monthly.set_index(["customer_id", "month"])[["pos_volume", "ecom_volume"]].sum(axis=1))).where(ok)
    r = _ratio(card, 3, floor=1.0)
    sector = customers.set_index("customer_id").sector.reindex(W.c)
    f["card_ratio"] = (r - r.groupby(sector).transform("median")).to_numpy().ravel()
    return f[["customer_id", "month", "received", "mi"] + MONTHLY_ONLY]


NEW = ["inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "months_below_expected", "inflow_vol_12m",
       "products_held_change_12m", "ramadan_share_m", "ramadan_share_next", "months_received_12m",
       "prev_month_late", "prev_month_missing"]
KEYS = ["customer_id", "month", "received", "mi"]
ASSESS_DAY = {"a": 1, "c": 1, "d": 1, "e": 1, "b": 6}  # eval/p7_harness.ASSESS_DAY


def month_ramadan_share(month: pd.Timestamp) -> float:
    """Share of the month's days in Hijri month 9 (Umm al-Qura, as washeej/calendar.py). Known in advance: not leakage."""
    days = pd.date_range(month, month + pd.offsets.MonthEnd(0))
    return float(np.mean([_hijri(d.year, d.month, d.day)[0] == 9 for d in days]))


def _wide(df: pd.DataFrame, col: str, customers, months, received: pd.DataFrame) -> pd.DataFrame:
    w = _Wide(customers, months).pivot(df.set_index(["customer_id", "month"])[col], fill=np.nan)
    return w.where(received)


def _slope(x: np.ndarray) -> float:
    ok = np.isfinite(x)
    if ok.sum() < 4:
        return np.nan
    t = np.arange(len(x))[ok]
    return float(np.polyfit(t, x[ok], 1)[0])


def extras_from(mo: pd.DataFrame, cov: pd.DataFrame, prod: pd.DataFrame, cust: pd.DataFrame) -> pd.DataFrame:
    """The NEW columns from in-memory tables (so a test can cut the tables at a month and compare)."""
    customers = np.sort(cust.customer_id.unique())
    months = pd.DatetimeIndex(np.sort(cov.month.unique()), name="month")
    W = _Wide(customers, months)
    rec = W.pivot(cov.assign(v=(cov.status == "received").astype(float)).set_index(["customer_id", "month"]).v).astype(bool)
    y = _wide(mo, "inflow_amount", customers, months, rec)
    ly = np.log1p(y)
    out: dict[str, pd.DataFrame] = {}
    out["inflow_ratio_own"] = _ratio(y, 3)                                                  # Phase 7 ratio WITHOUT the sector adjustment
    usual12 = y.T.shift(3).rolling(12, min_periods=8).median().T
    out["inflow_ratio_3m"] = (_recent(y, 3) / usual12.where(usual12 > 1e-9)).clip(0, 20)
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


def _empty(cols: dict) -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=t) for c, t in cols.items()})


def columns(bank: str) -> list[str]:
    return list(COLS[bank]) + NEW


def assessment_date(month: pd.Series, bank: str) -> pd.Series:
    """The first moment month m's data may be used (eval/p7_harness.assessment_date)."""
    return month + pd.offsets.MonthBegin(1) + pd.Timedelta(days=ASSESS_DAY[bank] - 1)


def _base(src: Path, fr: Path, bank: str) -> pd.DataFrame:
    """The Phase 7 indicators (events from the source folder, public tables from the first-release copy)."""
    pub = lambda t: pd.read_parquet(fr / "public" / f"{t}.parquet")
    ev = lambda t: pd.read_parquet(src / "events" / f"{t}.parquet") if (src / "events" / f"{t}.parquet").exists() else None
    cov, cust = pub("data_coverage"), pub("customers")[["customer_id", "sector"]]
    if bank == "b":
        return monthly_only(pub("monthly"), cov, cust)
    dt, o = "datetime64[ns]", "object"
    bal = ev("balances")
    bal = bal[bal.available_at <= bal.date.dt.to_period("M").dt.to_timestamp() + pd.offsets.MonthEnd(0)]
    pf = ev("payroll_files") if ev("payroll_files") is not None else _empty(
        dict(customer_id=o, cycle=dt, submitted_at=dt, due_date=dt, available_at=dt, beneficiaries=float))
    it = ev("interactions") if ev("interactions") is not None else _empty(dict(customer_id=o, available_at=dt, text=o, event_type=o))
    return build(dict(transactions=ev("transactions"), balances=bal, coverage=cov, monthly=pub("monthly"), customers=cust,
                      payroll_files=pf, facility_events=ev("facility_events"), interactions=it))


def _extras(fr: Path) -> pd.DataFrame:
    d = fr / "public"
    return extras_from(pd.read_parquet(d / "monthly.parquet"), pd.read_parquet(d / "data_coverage.parquet"),
                       pd.read_parquet(d / "products.parquet"), pd.read_parquet(d / "customers.parquet"))


def build_table(src: Path, fr: Path, bank: str) -> pd.DataFrame:
    """customer x month, all months, the bank's columns that were delivered, and A (eval/s2_features.table, without the cache)."""
    base = _base(src, fr, bank)
    f = base.merge(_extras(fr), on=["customer_id", "month"], how="left")
    keep = KEYS + [c for c in columns(bank) if c in f.columns]
    f = f[keep]
    f["A"] = assessment_date(f.month, bank)
    return f


def table(name: str) -> pd.DataFrame:
    """The feature table of a first-release copy (washeej.model_e2.domain checks the copy first)."""
    import json
    from washeej import config
    fr = config.SYNTH / name
    meta = json.loads((fr / "meta" / "first_release.json").read_text(encoding="utf-8"))
    return build_table(config.SYNTH / meta["source"], fr, str(meta["bank"]).lower())

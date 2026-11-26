"""Phase 4.2 indicators from the PUBLIC event tables (experiment only, never in the product path). SYNTHETIC DATA ONLY.

Definitions: deliverables/data_intelligence/09_Experiment_Register.md section 4. One row per customer and data month m,
built only from rows with available_at up to the last day of m. "Usual" = the customer's own median of months m-8..m-3.
Nothing under hidden/ is read here. Counterparty IDs are opaque labels. Own-account transfers are monthly sums only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from washeej import config
from washeej.team import arabic as A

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


def load_public(name: str) -> dict:
    d = config.SYNTH / name
    ev = lambda t: pd.read_parquet(d / "events" / f"{t}.parquet")
    return dict(transactions=ev("transactions"), balances=ev("balances"), payroll_files=ev("payroll_files"),
                facility_events=ev("facility_events"), interactions=ev("interactions"), coverage=ev("coverage"),
                monthly=pd.read_parquet(d / "public" / "monthly.parquet"),
                customers=pd.read_parquet(d / "public" / "customers.parquet")[["customer_id", "sector"]])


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


def features(name: str) -> pd.DataFrame:
    return build(load_public(name))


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

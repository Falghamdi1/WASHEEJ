"""Synthetic corporate banking ledger generator. SYNTHETIC DATA ONLY.

Each fictional customer is driven by hidden latent variables:
  * business activity  A(d): size x growth x empirical sector seasonality x day-of-week x AR(1) noise
  * bank share per product: how much of that activity runs through THIS bank (POS, payers, payroll...)
  * payer / payee pools with switch dates (counterparty behaviour)
  * scenario overlays (contraction, migration, product decline, disruption, shocks, growth, ...)

The ledger records only what a bank would see: transactions, balances, accounts, holdings and
facilities. Latents and scenario labels go to *_hidden files that detection, diagnosis and agent code
must never read (tests/test_separation.py). Labels come from the scenario that set the latents, not
from any detector rule.

Usage:  python -m washeej.sim.generator dev|holdout [--n 400]
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from washeej import config
from washeej.taxonomy import FLOWS, OTHER_BANKS, OUR_BANK
from washeej.sim.seasonality import DOW, daily_index

SIM_START = pd.Timestamp("2021-07-04")
SIM_END = pd.Timestamp("2025-06-28")

# Per-sector business profile. ASSUMPTIONS for a hackathon simulator (documented, not calibrated
# to any bank). pos/ecom shares are shares of collections; the rest arrives as transfers.
SECTOR_PROFILE = {
    "restaurants_cafes":  dict(pos=0.85, ecom=0.05, ecom_p=0.3, cost=0.62, payroll=0.25, wcf_p=0.30, trade_p=0.00, ticket=85),
    "hotels":             dict(pos=0.60, ecom=0.15, ecom_p=0.6, cost=0.55, payroll=0.28, wcf_p=0.35, trade_p=0.05, ticket=650),
    "clothing_retail":    dict(pos=0.80, ecom=0.10, ecom_p=0.5, cost=0.65, payroll=0.15, wcf_p=0.35, trade_p=0.10, ticket=240),
    "fuel_stations":      dict(pos=0.90, ecom=0.00, ecom_p=0.0, cost=0.85, payroll=0.06, wcf_p=0.25, trade_p=0.00, ticket=110),
    "building_materials": dict(pos=0.15, ecom=0.00, ecom_p=0.0, cost=0.72, payroll=0.12, wcf_p=0.55, trade_p=0.50, ticket=1500),
    "logistics":          dict(pos=0.00, ecom=0.00, ecom_p=0.0, cost=0.60, payroll=0.30, wcf_p=0.45, trade_p=0.40, ticket=0),
    "healthcare_clinics": dict(pos=0.50, ecom=0.05, ecom_p=0.3, cost=0.45, payroll=0.40, wcf_p=0.30, trade_p=0.00, ticket=420),
}
SECTORS = tuple(SECTOR_PROFILE)
SIZE_WEEKLY_REV = {"S": (50e3, 200e3), "M": (200e3, 1e6), "L": (1e6, 5e6)}   # SAR / week, log-uniform
SIZE_P = {"S": 0.5, "M": 0.35, "L": 0.15}

EXPECTED = {  # scenario -> (expected outcome, expected scope)
    "none": ("no_alert", "n/a"), "seasonal_amplified": ("no_alert", "n/a"), "growth": ("no_alert", "n/a"),
    "one_off_shock": ("no_alert", "n/a"), "operational_disruption": ("no_alert", "n/a"),
    "sparse_history": ("no_alert", "n/a"),
    "contraction": ("contraction", "relationship_wide"),
    "migration_gradual": ("deterioration", "relationship_wide"),
    "migration_abrupt": ("deterioration", "relationship_wide"),
    "migration_partial": ("deterioration", "multi_product"),
    "product_decline": ("deterioration", "single_product"),
    "ambiguous_mixed": ("inconclusive", "n/a"),
}


@dataclass
class Variant:
    """Scenario parameter ranges. 'holdout' shifts ranges so it is not a copy of 'dev'."""
    mix: dict[str, float]
    scen_window: tuple[str, str]
    contraction_I: tuple[float, float]
    contraction_ramp_w: tuple[int, int]
    gradual_I: tuple[float, float]
    gradual_ramp_w: tuple[int, int]
    abrupt_I: tuple[float, float]
    abrupt_ramp_w: tuple[int, int]
    partial_I: tuple[float, float]
    product_I: tuple[float, float]
    disruption_depth: tuple[float, float]
    disruption_days: tuple[int, int]
    noise_sigma: tuple[float, float]
    season_amp: tuple[float, float]
    sparse_share: float = 0.03
    dq_rates: dict[str, float] = field(default_factory=dict)


_MIX = {"none": 0.50, "seasonal_amplified": 0.06, "growth": 0.04, "contraction": 0.08,
        "migration_gradual": 0.06, "migration_abrupt": 0.04, "migration_partial": 0.04,
        "product_decline": 0.05, "operational_disruption": 0.05, "one_off_shock": 0.04,
        "ambiguous_mixed": 0.04}
_DQ = {"exact_duplicate": 0.003, "reversal_pair": 0.002, "missing_account": 0.0005,
       "customer_mismatch": 0.0005, "invalid_date": 0.0003, "non_sar_currency": 0.0003,
       "negative_amount": 0.0003}

VARIANTS = {
    "dev": Variant(mix=_MIX, scen_window=("2024-10-01", "2025-03-15"),
                   contraction_I=(0.25, 0.50), contraction_ramp_w=(6, 16),
                   gradual_I=(0.45, 0.85), gradual_ramp_w=(8, 20), abrupt_I=(0.60, 0.90), abrupt_ramp_w=(1, 3),
                   partial_I=(0.25, 0.40), product_I=(0.50, 0.85), disruption_depth=(0.40, 0.70),
                   disruption_days=(14, 28), noise_sigma=(0.05, 0.22), season_amp=(0.7, 1.3), dq_rates=_DQ),
    "holdout": Variant(mix=_MIX, scen_window=("2024-09-15", "2025-03-31"),
                       contraction_I=(0.20, 0.55), contraction_ramp_w=(4, 20),
                       gradual_I=(0.40, 0.90), gradual_ramp_w=(6, 24), abrupt_I=(0.55, 0.95), abrupt_ramp_w=(1, 4),
                       partial_I=(0.20, 0.45), product_I=(0.45, 0.90), disruption_depth=(0.35, 0.75),
                       disruption_days=(10, 35), noise_sigma=(0.06, 0.28), season_amp=(0.6, 1.4), dq_rates=_DQ),
}


def _ramp(n_days: int, start: int, ramp_days: int) -> np.ndarray:
    x = (np.arange(n_days) - start) / max(ramp_days, 1)
    return np.clip(x, 0.0, 1.0)


class _Txns:
    """Column buffers for one customer's transactions."""

    def __init__(self):
        self.cols: dict[str, list] = {k: [] for k in ("day", "flow", "amount", "n_items", "cp", "bank", "own", "acct")}

    def add(self, day, flow, amount, n_items, cp, bank, own, acct):
        # amounts that round to zero are not postings (e.g. the first days after onboarding,
        # when lagged activity is still zero); drop them rather than emit invalid rows
        day = np.asarray(day, dtype=np.int32)
        amount = np.round(np.asarray(amount, dtype=float), 2)
        keep = amount >= 0.01
        if not keep.all():
            day, amount = day[keep], amount[keep]
            n_items = np.broadcast_to(np.asarray(n_items), keep.shape)[keep]
            cp, bank, own, acct = (np.broadcast_to(np.asarray(x, dtype=object if not isinstance(x, (bool, np.bool_)) else bool), keep.shape)[keep]
                                   for x in (cp, bank, own, acct))
        n = len(day)
        if n == 0:
            return
        self.cols["day"].append(np.asarray(day, dtype=np.int32))
        self.cols["flow"].append(np.full(n, flow, dtype=object))
        self.cols["amount"].append(np.round(np.asarray(amount, dtype=float), 2))
        self.cols["n_items"].append(np.broadcast_to(np.asarray(n_items, dtype=np.int32), (n,)).copy())
        self.cols["cp"].append(np.broadcast_to(np.asarray(cp, dtype=object), (n,)).copy())
        self.cols["bank"].append(np.broadcast_to(np.asarray(bank, dtype=object), (n,)).copy())
        self.cols["own"].append(np.broadcast_to(np.asarray(own, dtype=bool), (n,)).copy())
        self.cols["acct"].append(np.broadcast_to(np.asarray(acct, dtype=object), (n,)).copy())

    def frame(self) -> pd.DataFrame:
        if not self.cols["day"]:
            return pd.DataFrame({"day": np.array([], dtype=np.int32), "flow": np.array([], dtype=object),
                                 "amount": np.array([], dtype=float), "n_items": np.array([], dtype=np.int32),
                                 "cp": np.array([], dtype=object), "bank": np.array([], dtype=object),
                                 "own": np.array([], dtype=bool), "acct": np.array([], dtype=object)})
        return pd.DataFrame({k: np.concatenate(v) for k, v in self.cols.items()})


def _pick_scenarios(rng: np.random.Generator, n: int, v: Variant) -> list[str]:
    names = list(v.mix)
    p = np.array([v.mix[k] for k in names])
    counts = np.floor(p / p.sum() * n).astype(int)
    counts[names.index("none")] += n - counts.sum()
    out = [nm for nm, c in zip(names, counts) for _ in range(c)]
    rng.shuffle(out)
    return out


def _simulate_customer(i: int, rng: np.random.Generator, scenario: str, sector: str, size: str,
                       v: Variant, dates: pd.DatetimeIndex, sidx: pd.DataFrame) -> dict:
    D = len(dates)
    cid = f"C-{i:04d}"
    prof = SECTOR_PROFILE[sector]
    lo, hi = SIZE_WEEKLY_REV[size]
    weekly_rev = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
    base_daily = weekly_rev / 7.0
    growth = rng.normal(0.04, 0.06)
    sigma = rng.uniform(*v.noise_sigma)
    amp = rng.uniform(*v.season_amp)
    multi_banked = rng.random() < 0.35

    onboard = 0
    if scenario == "sparse_history":
        onboard = int((pd.Timestamp("2024-02-01") - SIM_START).days + rng.integers(0, 200))
    alive = np.arange(D) >= onboard

    # ---- latent business activity --------------------------------------------------------
    t = np.arange(D) / 365.25
    if scenario == "seasonal_amplified":
        amp = rng.uniform(1.6, 2.0)
    season = np.clip(1.0 + amp * (sidx[sector].to_numpy() - 1.0), 0.05, None)
    dow = DOW[sector][dates.day_of_week.to_numpy()]
    eps = rng.normal(0, sigma * 0.5, D)
    ar = np.empty(D)
    ar[0] = eps[0]
    for k in range(1, D):
        ar[k] = 0.85 * ar[k - 1] + eps[k]
    biz = np.exp(growth * t)                           # slow-moving business level (no seasonality)
    shares = {k: np.ones(D) for k in ("pos", "ecom", "out", "payroll")}
    sweep_rate = np.zeros(D)
    events: dict = {}

    s0, s1 = (pd.Timestamp(x) for x in v.scen_window)
    start = int((s0 - SIM_START).days + rng.integers(0, (s1 - s0).days))
    intensity, ramp_days, affected = 0.0, 0, []
    payroll_move_day = None
    wcf_refinance_day = None
    stop_trade_day = None
    extra_wcf_draw_day = None
    payer_switch_frac, payer_switch_span = 0.0, (0, 0)
    payee_switch_frac = 0.0

    if scenario == "growth":
        intensity = rng.uniform(0.3, 0.6)
        biz = biz * (1 + intensity * _ramp(D, start, 26 * 7))
        affected = ["all"]
    elif scenario in ("contraction", "ambiguous_mixed"):
        I = rng.uniform(*v.contraction_I) if scenario == "contraction" else rng.uniform(0.12, 0.22)
        ramp_days = 7 * int(rng.integers(*v.contraction_ramp_w))
        intensity = I
        biz = biz * (1 - I * _ramp(D, start, ramp_days))
        payee_switch_frac = 0.0
        extra_wcf_draw_day = start + ramp_days // 2
        affected = ["all"]
        events["contraction_I"] = I
    if scenario in ("migration_gradual", "migration_abrupt", "migration_partial", "ambiguous_mixed"):
        if scenario == "migration_gradual":
            I, ramp_days = rng.uniform(*v.gradual_I), 7 * int(rng.integers(*v.gradual_ramp_w))
        elif scenario == "migration_abrupt":
            I, ramp_days = rng.uniform(*v.abrupt_I), 7 * int(rng.integers(*v.abrupt_ramp_w))
        elif scenario == "migration_partial":
            I, ramp_days = rng.uniform(*v.partial_I), 7 * int(rng.integers(8, 20))
        else:  # ambiguous: mild migration on top of mild contraction
            I, ramp_days = rng.uniform(0.15, 0.28), max(ramp_days, 7 * int(rng.integers(8, 16)))
        intensity = max(intensity, I) if scenario == "ambiguous_mixed" else I
        r = _ramp(D, start, ramp_days)
        shares["pos"] *= 1 - I * r * rng.uniform(0.7, 1.0)
        shares["ecom"] *= 1 - I * r
        payer_switch_frac = I * rng.uniform(0.8, 1.0)
        payer_switch_span = (start, start + ramp_days)
        sweep_rate = sweep_rate + (I * rng.uniform(0.2, 0.5) * r if rng.random() < 0.6 else 0)
        # operating payments mostly continue through this bank; late in a full migration they fade too
        if scenario != "migration_partial":
            shares["out"] *= 1 - 0.35 * I * _ramp(D, start + ramp_days, 8 * 7)
            if rng.random() < 0.5:
                payroll_move_day = start + ramp_days + int(rng.integers(0, 42))
            if rng.random() < 0.7:
                wcf_refinance_day = start + ramp_days // 2
            stop_trade_day = start
        affected = ["collections", "POS", "ECOM"] + (["PAYROLL"] if payroll_move_day else [])
    elif scenario == "product_decline":
        I = rng.uniform(*v.product_I)
        ramp_days = 7 * int(rng.integers(2, 10))
        intensity = I
        if prof["pos"] >= 0.5:
            shares["pos"] *= 1 - I * _ramp(D, start, ramp_days)
            affected = ["POS"]
        else:
            payroll_move_day = start
            affected = ["PAYROLL"]
    elif scenario == "operational_disruption":
        depth = rng.uniform(*v.disruption_depth)
        dur = int(rng.integers(*v.disruption_days))
        intensity, ramp_days = depth, dur
        mask = (np.arange(D) >= start) & (np.arange(D) < start + dur)
        biz = biz * np.where(mask, 1 - depth, 1.0)
        affected = ["all"]
    elif scenario == "one_off_shock":
        dur = int(rng.integers(2, 6))
        depth = rng.uniform(0.5, 0.9)
        intensity, ramp_days = depth, dur
        mask = (np.arange(D) >= start) & (np.arange(D) < start + dur)
        biz = biz * np.where(mask, 1 - depth, 1.0)
        affected = ["all"]

    A = base_daily * biz * season * dow * np.exp(ar) * alive
    A_out = np.roll(A, 7)
    A_out[:7] = A[:7]

    tx = _Txns()
    op_acct = f"A-{i:04d}-01"
    has_coll_acct = rng.random() < 0.3
    coll_acct = f"A-{i:04d}-02" if has_coll_acct else op_acct
    days = np.arange(D)

    # ---- adoption -------------------------------------------------------------------------
    adopt = {"CASA": True, "XFER": True, "GOVPAY": True,
             "POS": prof["pos"] > 0, "ECOM": prof["ecom"] > 0 and rng.random() < prof["ecom_p"],
             "PAYROLL": rng.random() < 0.85, "WCF": size != "S" and rng.random() < prof["wcf_p"],
             "POSFIN": prof["pos"] >= 0.5 and rng.random() < 0.15,
             "LG": rng.random() < prof["trade_p"], "LC": rng.random() < prof["trade_p"] * 0.6}
    pos_sh = prof["pos"] if adopt["POS"] else 0.0
    ecom_sh = prof["ecom"] if adopt["ECOM"] else 0.0
    xfer_sh = 1.0 - pos_sh - ecom_sh

    # ---- POS / ECOM settlements (daily batch) ----------------------------------------------
    if pos_sh > 0:
        amt = A * pos_sh * shares["pos"] * rng.lognormal(0, 0.04, D)
        ok = amt > 1
        n_items = np.maximum(1, (amt / prof["ticket"]).astype(int))
        tx.add(days[ok], "pos_settlement", amt[ok], n_items[ok], "ACQ-SETTLE", OUR_BANK, False, coll_acct)
        wk = days[ok & (dates.day_of_week.to_numpy() == 6)]
        tx.add(wk, "pos_refund", amt[wk] * rng.uniform(0.005, 0.02, len(wk)) * 7, 1, "ACQ-SETTLE", OUR_BANK, False, coll_acct)
    if ecom_sh > 0:
        amt = A * ecom_sh * shares["ecom"] * rng.lognormal(0, 0.08, D)
        ok = amt > 1
        tx.add(days[ok], "ecom_settlement", amt[ok], np.maximum(1, (amt[ok] / 300).astype(int)), "PGW-SETTLE", OUR_BANK, False, coll_acct)

    # ---- transfer collections from a payer pool -------------------------------------------
    b2b_dow = DOW["logistics"][dates.day_of_week.to_numpy()]
    if xfer_sh > 0:
        k_total = {"S": rng.uniform(4, 12), "M": rng.uniform(8, 25), "L": rng.uniform(15, 45)}[size]
        n_payers = int(np.clip(k_total * rng.uniform(1.5, 3.0), 5, 80))
        w = rng.pareto(1.2, n_payers) + 0.1
        w = w / w.sum()
        switch = np.full(n_payers, D + 1)
        if payer_switch_frac > 0:
            order = rng.permutation(n_payers)
            cum = np.cumsum(w[order])
            movers = order[: max(1, int(np.searchsorted(cum, payer_switch_frac)) + 1)]
            a, b = payer_switch_span
            switch[movers] = rng.integers(a, max(b, a + 1) + 1, len(movers))
        for j in range(n_payers):
            lam = k_total * w[j] / 7.0 * b2b_dow * alive * (days < switch[j])
            cnt = rng.poisson(lam)
            hit = np.nonzero(cnt)[0]
            if len(hit) == 0:
                continue
            exp_amt = A[hit] * xfer_sh * w[j] / np.maximum(lam[hit], 1e-9)
            amt = exp_amt * cnt[hit] * rng.lognormal(-0.06, 0.35, len(hit))
            tx.add(hit, "transfer_collection", amt, cnt[hit], f"P-{i:04d}-{j:03d}",
                   OTHER_BANKS[j % len(OTHER_BANKS)] if j % 3 else OUR_BANK, False, op_acct)

    # ---- supplier payments to a payee pool -------------------------------------------------
    m_total = {"S": rng.uniform(3, 8), "M": rng.uniform(6, 15), "L": rng.uniform(10, 25)}[size]
    n_payees = int(np.clip(m_total * rng.uniform(1.2, 2.5), 3, 50))
    wp = rng.pareto(1.3, n_payees) + 0.1
    wp = wp / wp.sum()
    supplier_share = prof["cost"] - prof["payroll"] * 1.12
    for j in range(n_payees):
        lam = m_total * wp[j] / 7.0 * b2b_dow * alive
        cnt = rng.poisson(lam)
        hit = np.nonzero(cnt)[0]
        if len(hit) == 0:
            continue
        exp_amt = A_out[hit] * max(supplier_share, 0.1) * shares["out"][hit] * wp[j] / np.maximum(lam[hit], 1e-9)
        amt = exp_amt * cnt[hit] * rng.lognormal(-0.05, 0.3, len(hit))
        tx.add(hit, "supplier_payment", amt, cnt[hit], f"S-{i:04d}-{j:03d}",
               OTHER_BANKS[(j + 2) % len(OTHER_BANKS)], False, op_acct)

    # ---- monthly items: payroll, GOSI, VAT, fees ------------------------------------------
    month_starts = pd.date_range(dates[0].replace(day=1), dates[-1], freq="MS")
    payday = int(rng.choice([25, 26, 27, 28, 1], p=[0.15, 0.2, 0.35, 0.15, 0.15]))
    wage = rng.uniform(5500, 9500)
    roll_biz = pd.Series(biz * alive).rolling(90, min_periods=1).mean().to_numpy()
    hc0 = max(2, int(prof["payroll"] * weekly_rev * 52 / 12 / wage))
    for ms in month_starts:
        def _day(dom):
            d = ms + pd.Timedelta(days=min(dom, ms.days_in_month) - 1)
            return int((d - SIM_START).days)
        pd_day = _day(payday)
        if 0 <= pd_day < D and alive[pd_day]:
            hc = max(1, int(round(hc0 * roll_biz[pd_day] * rng.uniform(0.98, 1.02))))
            payroll_amt = hc * wage * rng.uniform(0.98, 1.03)
            if adopt["PAYROLL"] and (payroll_move_day is None or pd_day < payroll_move_day):
                tx.add([pd_day], "payroll_run", [payroll_amt], hc, "WPS-BATCH", OUR_BANK, False, op_acct)
            g_day = _day(int(rng.integers(10, 16)))
            if 0 <= g_day < D and alive[g_day]:
                tx.add([g_day], "government_payment", [payroll_amt * 0.1175 * shares["out"][g_day]], 1, "GOV-GOSI", OUR_BANK, False, op_acct)
        f_day = _day(1)
        if 0 <= f_day < D and alive[f_day]:
            tx.add([f_day], "account_fee", [rng.uniform(50, 500)], 1, "BANK-FEE", OUR_BANK, False, op_acct)
        if ms.month in (1, 4, 7, 10):
            v_day = _day(28)
            if 90 <= v_day < D and alive[v_day]:
                vat = A[v_day - 90:v_day].sum() * 0.15 * 0.25 * shares["out"][v_day]
                tx.add([v_day], "government_payment", [vat], 1, "GOV-ZATCA", OUR_BANK, False, op_acct)
        # trade finance fees (quarterly-ish)
        for prod, flow in (("LG", "lg_issuance_fee"), ("LC", "lc_issuance_fee")):
            if adopt[prod] and rng.random() < 0.35:
                tf_day = _day(int(rng.integers(1, 28)))
                if 0 <= tf_day < D and alive[tf_day] and (stop_trade_day is None or tf_day < stop_trade_day):
                    tx.add([tf_day], flow, [weekly_rev * rng.uniform(0.02, 0.08)], 1, f"TF-{prod}", OUR_BANK, False, op_acct)

    # ---- financing ----------------------------------------------------------------------------
    facilities, holdings_closed = [], {}
    if adopt["WCF"]:
        limit = weekly_rev * rng.uniform(4, 12)
        drawn = limit * 0.5
        d0 = onboard + int(rng.integers(0, 60))
        tx.add([d0], "wcf_drawdown", [drawn], 1, "WCF", OUR_BANK, False, op_acct)
        repay = drawn / 24
        closed_day = None
        for ms in month_starts:
            rd = int((ms + pd.Timedelta(days=4) - SIM_START).days)
            if rd <= d0 or rd >= D:
                continue
            if wcf_refinance_day is not None and rd >= wcf_refinance_day:
                tx.add([wcf_refinance_day], "wcf_repayment", [max(drawn, 0) + repay], 1, "WCF", OUR_BANK, False, op_acct)
                closed_day = wcf_refinance_day
                break
            tx.add([rd], "wcf_repayment", [repay], 1, "WCF", OUR_BANK, False, op_acct)
            drawn -= repay
            if drawn < limit * 0.1:          # annual-style redraw
                tx.add([rd + 1], "wcf_drawdown", [limit * 0.5], 1, "WCF", OUR_BANK, False, op_acct)
                drawn += limit * 0.5
        if extra_wcf_draw_day is not None and extra_wcf_draw_day < D:
            tx.add([extra_wcf_draw_day], "wcf_drawdown", [limit * 0.3], 1, "WCF", OUR_BANK, False, op_acct)
        facilities.append(dict(facility_id=f"F-{i:04d}-WCF", customer_id=cid, product_code="WCF", limit_sar=round(limit, 2),
                               start_date=dates[d0].date(), end_date=dates[closed_day].date() if closed_day else None))
        if closed_day:
            holdings_closed["WCF"] = dates[closed_day].date()
    if adopt["POSFIN"]:
        lim = weekly_rev * rng.uniform(2, 5)
        d0 = onboard + int(rng.integers(0, 120))
        tx.add([d0], "posfin_drawdown", [lim], 1, "POSFIN", OUR_BANK, False, op_acct)
        for ms in month_starts:
            rd = int((ms + pd.Timedelta(days=9) - SIM_START).days)
            if d0 < rd < min(D, d0 + 540):
                tx.add([rd], "posfin_repayment", [lim / 18], 1, "POSFIN", OUR_BANK, False, op_acct)
        facilities.append(dict(facility_id=f"F-{i:04d}-POSFIN", customer_id=cid, product_code="POSFIN", limit_sar=round(lim, 2),
                               start_date=dates[d0].date(), end_date=dates[min(D - 1, d0 + 540)].date()))

    # ---- own-account sweeps and balance-driven top-ups --------------------------------------
    df = tx.frame()
    df["dir"] = df["flow"].map(lambda f: FLOWS[f].direction)
    signed = np.where(df["dir"] == "in", df["amount"], -df["amount"])
    net = np.bincount(df["day"], weights=signed, minlength=D)
    coll_mask = df["flow"].isin(["pos_settlement", "ecom_settlement", "transfer_collection"]).to_numpy()
    coll_daily = np.bincount(df["day"][coll_mask], weights=df["amount"][coll_mask], minlength=D)
    out_daily = np.bincount(df["day"][df["dir"] == "out"], weights=df["amount"][df["dir"] == "out"], minlength=D)
    other_own = OTHER_BANKS[i % len(OTHER_BANKS)]
    extra = _Txns()
    if multi_banked:   # routine monthly sweep of a small share of collections to own account elsewhere
        share = rng.uniform(0.03, 0.08)
        for ms in month_starts:
            sd = int((ms + pd.Timedelta(days=int(rng.integers(2, 8))) - SIM_START).days)
            if 30 <= sd < D and alive[sd]:
                extra.add([sd], "own_account_out", [coll_daily[sd - 30:sd].sum() * share], 1, f"OWN-{i:04d}", other_own, True, op_acct)
    if sweep_rate.max() > 0:  # migration sweeps: weekly, rising with the ramp
        for sd in range(7, D, 7):
            if sweep_rate[sd] > 0.01:
                extra.add([sd], "own_account_out", [coll_daily[sd - 7:sd].sum() * sweep_rate[sd]], 1, f"OWN-{i:04d}", other_own, True, op_acct)
    ex = extra.frame()
    if len(ex):
        net -= np.bincount(ex["day"], weights=ex["amount"], minlength=D)
    avg_out = max(out_daily[alive].mean() if alive.any() else 1.0, 1.0)
    bal = np.zeros(D)
    b = avg_out * rng.uniform(20, 40)
    floor, refill = avg_out * 5, avg_out * 20
    ceiling, target = avg_out * 60, avg_out * 35
    # Excess cash is moved out monthly (profit distribution / placement). Multi-banked customers
    # move it to their own account at another bank; others to an own account at this bank.
    excess_bank = other_own if multi_banked else OUR_BANK
    month_first = dates.day.to_numpy() == 1
    topups_d, topups_a, ex_d, ex_a = [], [], [], []
    for k in range(D):
        if not alive[k]:
            continue
        b += net[k]
        if b < floor:
            amt = refill - b
            topups_d.append(k)
            topups_a.append(amt)
            b += amt
        elif month_first[k] and b > ceiling:
            ex_d.append(k)
            ex_a.append(b - target)
            b = target
        bal[k] = b
    extra.add(topups_d, "own_account_in", topups_a, 1, f"OWN-{i:04d}", other_own, True, op_acct)
    extra.add(ex_d, "own_account_out", ex_a, 1, f"OWN-{i:04d}", excess_bank, True, op_acct)
    df = pd.concat([df.drop(columns=["dir"]), extra.frame()], ignore_index=True)

    # ---- assemble -----------------------------------------------------------------------------
    df = df[df["day"] < D].sort_values(["day", "flow"], kind="stable").reset_index(drop=True)
    df.insert(0, "customer_id", cid)
    onboard_date = dates[onboard].date()
    accounts = [dict(account_id=op_acct, customer_id=cid, account_type="operating", open_date=onboard_date, close_date=None)]
    if has_coll_acct:
        accounts.append(dict(account_id=coll_acct, customer_id=cid, account_type="collections", open_date=onboard_date, close_date=None))
    holdings = []
    for prod, ok in adopt.items():
        acct = coll_acct if prod in ("POS", "ECOM") else op_acct
        if ok:
            holdings.append(dict(customer_id=cid, product_code=prod, account_id=acct, eligible_date=onboard_date,
                                 offered_date=onboard_date, adopted_date=onboard_date, closed_date=holdings_closed.get(prod)))
        elif prod in ("ECOM", "WCF") and rng.random() < 0.5:   # eligible / offered but never adopted
            holdings.append(dict(customer_id=cid, product_code=prod, account_id=None, eligible_date=onboard_date,
                                 offered_date=onboard_date if rng.random() < 0.5 else None, adopted_date=None, closed_date=None))
    expected, scope = EXPECTED[scenario]
    hidden = dict(customer_id=cid, scenario=scenario, expected_outcome=expected, expected_scope=scope,
                  start_date=dates[min(start, D - 1)].date() if scenario not in ("none", "seasonal_amplified", "sparse_history") else None,
                  ramp_days=int(ramp_days), intensity=round(float(intensity), 3), affected=",".join(affected),
                  params_json=json.dumps(dict(weekly_rev=round(weekly_rev), growth=round(growth, 4), sigma=round(sigma, 3),
                                              season_amp=round(amp, 3), multi_banked=multi_banked,
                                              payroll_move_day=payroll_move_day, wcf_refinance_day=wcf_refinance_day,
                                              payer_switch_frac=round(payer_switch_frac, 3), **{k: round(float(x), 3) for k, x in events.items()})))
    customer = dict(customer_id=cid, sector=sector, size_band=size, rm_id=f"RM-{(i % 8) + 1:02d}",
                    onboard_date=onboard_date, region=str(rng.choice(["Riyadh", "Makkah", "Eastern", "Qassim", "Madinah"])))
    bal_df = pd.DataFrame({"account_id": op_acct, "customer_id": cid, "date": dates[alive].date, "eod_balance_sar": np.round(bal[alive], 2)})
    return dict(txns=df, accounts=accounts, holdings=holdings, facilities=facilities, hidden=hidden, customer=customer, balances=bal_df)


def _inject_defects(tx: pd.DataFrame, rng: np.random.Generator, rates: dict[str, float],
                    accounts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (raw transactions with defects, hidden log of injected defects)."""
    n = len(tx)
    log = []
    tx = tx.copy()
    used: set[int] = set()

    def pick(rate):
        k = max(1, int(n * rate))
        idx = rng.choice(n, k, replace=False)
        idx = [x for x in idx if x not in used]
        used.update(idx)
        return idx

    other_cust = accounts["customer_id"].unique()
    for x in pick(rates["missing_account"]):
        log.append(dict(txn_id=tx.at[x, "txn_id"], defect="missing_account"))
        tx.at[x, "account_id"] = None
    for x in pick(rates["customer_mismatch"]):
        wrong = rng.choice(other_cust)
        if wrong == tx.at[x, "customer_id"]:
            continue
        log.append(dict(txn_id=tx.at[x, "txn_id"], defect="customer_mismatch"))
        tx.at[x, "customer_id"] = wrong
    for x in pick(rates["invalid_date"]):
        log.append(dict(txn_id=tx.at[x, "txn_id"], defect="invalid_date"))
        tx.at[x, "value_date"] = pd.Timestamp("2031-01-01").date() if rng.random() < 0.5 else pd.Timestamp("1900-01-01").date()
    for x in pick(rates["non_sar_currency"]):
        log.append(dict(txn_id=tx.at[x, "txn_id"], defect="non_sar_currency"))
        tx.at[x, "currency"] = "USD"
    for x in pick(rates["negative_amount"]):
        log.append(dict(txn_id=tx.at[x, "txn_id"], defect="negative_amount"))
        tx.at[x, "amount_sar"] = -abs(tx.at[x, "amount_sar"])
    dups = tx.iloc[pick(rates["exact_duplicate"])].copy()
    log += [dict(txn_id=t, defect="exact_duplicate") for t in dups["txn_id"]]
    # reversal pairs: an erroneous posting (new id) plus its reversal; net effect must be zero
    base = tx.iloc[pick(rates["reversal_pair"])].copy()
    err = base.copy()
    err["txn_id"] = err["txn_id"] + "-E"
    rev = err.copy()
    rev["txn_id"] = rev["txn_id"] + "R"
    rev["status"] = "reversal"
    rev["reversal_of"] = err["txn_id"].to_numpy()
    log += [dict(txn_id=t, defect="reversal_pair") for t in err["txn_id"]]
    raw = pd.concat([tx, dups, err, rev], ignore_index=True)
    raw = raw.sample(frac=1.0, random_state=int(rng.integers(1 << 31))).reset_index(drop=True)  # arrival order is not sorted
    return raw, pd.DataFrame(log)


def generate(name: str, n_customers: int = 400, out_dir=None) -> dict[str, pd.DataFrame]:
    seed = config.DATASETS[name]
    v = VARIANTS[name]
    rng = np.random.default_rng(seed)
    dates = pd.date_range(SIM_START, SIM_END, freq="D")
    sidx = daily_index(dates).reindex(dates)
    if sidx.isna().any().any():
        raise RuntimeError("seasonal index has gaps over the simulation window")
    scenarios = _pick_scenarios(rng, n_customers, v)
    # sparse-history overlay replaces some 'none' customers
    nones = [k for k, s in enumerate(scenarios) if s == "none"]
    for k in rng.choice(nones, max(1, int(v.sparse_share * n_customers)), replace=False):
        scenarios[k] = "sparse_history"
    sectors = rng.choice(SECTORS, n_customers)
    sizes = rng.choice(list(SIZE_P), n_customers, p=list(SIZE_P.values()))
    parts = [_simulate_customer(i + 1, np.random.default_rng([seed, i]), scenarios[i], str(sectors[i]), str(sizes[i]), v, dates, sidx)
             for i in range(n_customers)]

    tx = pd.concat([p["txns"] for p in parts], ignore_index=True)
    tx["day"] = tx["day"].astype(np.int64)
    tx["value_date"] = dates[tx["day"].to_numpy()].date
    tx["txn_id"] = tx["customer_id"].str.replace("C-", "T", regex=False) + "-" + tx.groupby("customer_id").cumcount().astype(str).str.zfill(7)
    tx = tx.rename(columns={"flow": "flow_type", "amount": "amount_sar", "cp": "counterparty_id", "bank": "counterparty_bank",
                            "own": "is_own_account", "acct": "account_id"})
    tx["product_code"] = tx["flow_type"].map(lambda f: FLOWS[f].product)
    tx["direction"] = tx["flow_type"].map(lambda f: FLOWS[f].direction)
    tx["currency"] = "SAR"
    tx["status"] = "posted"
    tx["reversal_of"] = None
    tx["source_system"] = "synthetic_core_v1"
    tx = tx[["txn_id", "account_id", "customer_id", "value_date", "flow_type", "product_code", "direction", "amount_sar",
             "currency", "n_items", "status", "reversal_of", "counterparty_id", "counterparty_bank", "is_own_account", "source_system"]]

    accounts = pd.DataFrame([a for p in parts for a in p["accounts"]])
    raw, dq_log = _inject_defects(tx, np.random.default_rng([seed, 999]), v.dq_rates, accounts)
    out = {
        "customers": pd.DataFrame([p["customer"] for p in parts]),
        "accounts": accounts,
        "product_holdings": pd.DataFrame([h for p in parts for h in p["holdings"]]),
        "facilities": pd.DataFrame([f for p in parts for f in p["facilities"]]),
        "balances": pd.concat([p["balances"] for p in parts], ignore_index=True),
        "transactions_raw": raw,
        "scenarios_hidden": pd.DataFrame([p["hidden"] for p in parts]),
        "dq_injections_hidden": dq_log,
    }
    out_dir = out_dir or config.dataset_dir(name)
    out_dir.mkdir(parents=True, exist_ok=True)
    for k, df in out.items():
        df.to_parquet(out_dir / f"{k}.parquet", index=False)
    meta = dict(dataset=name, seed=seed, n_customers=n_customers, sim_start=str(SIM_START.date()), sim_end=str(SIM_END.date()),
                label=config.SYNTHETIC_LABEL, generator="washeej.sim.generator", variant=v.__dict__)
    (out_dir / "sim_params_hidden.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    (out_dir / "README.txt").write_text(
        f"{config.SYNTHETIC_LABEL}\nGenerated by washeej.sim.generator, dataset={name}, seed={seed}.\n"
        "Files ending in _hidden are ground truth: only eval/ may read them, after prediction.\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    ap.add_argument("--n", type=int, default=400)
    a = ap.parse_args()
    res = generate(a.dataset, a.n)
    print({k: len(v) for k, v in res.items()})
    print(res["scenarios_hidden"]["scenario"].value_counts().to_dict())

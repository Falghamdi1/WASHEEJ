"""Synthetic generator v4 (Program Phase 6): a COPY of generator v3.1 (washeej/sim/team_generator_v3.py, unchanged), with
the changes C1-C13 of deliverables/data_intelligence/15_Generator_v4_Design.md (approved 27 Nov 2026, V-1 to V-4).
SYNTHETIC DATA; every company and bank is fictional. Every distribution is a GENERATOR ASSUMPTION (register: 15 section 5).

  python -m simgen.generator_v4 p6v4_a_central_dev1 --seed 81001 --bank a --regime central

What changed from v3.1 (issue IDs from 14_P6_Data_Audit.md):
  C1  payers redirect a drawn share of their volume (whole with probability 0.35), and healthy payers drift   (I-18)
  C2  payroll moves a drawn share of a branch's beneficiaries; healthy branches close or shrink               (I-19, I-12)
  C3  late payroll files from a customer propensity and bad months in every role; a move raises it gradually  (I-17)
  C4  renewals for every customer with a facility; early repayment also for healthy customers                (I-14, I-15)
  C5  a month-end sweep habit in 15% of customers of every role                                               (I-16)
  C6  opaque counterparty IDs                                                                                 (I-20)
  C7  available_at on every source; late batches, revisions, partial days, outages, backfilled gaps           (I-07, I-21)
  C8  accounts table; transactions keyed by account                                                           (I-22)
  C9  customer volatility scale                                                                               (I-24)
  C10 healthy T_liquidity: a liquidity dip that recovers
  C11 hidden first_observable_at per decliner and component
  C12 fictional banks: separate populations with their own sources, decliner share and feed lateness          (I-28, I-06)
  C13 1,500 customers per bank and dataset                                                                    (I-29)
NOT changed (non-goals, 15 section 1): lead-time regimes, footprint probabilities and channels, onset definition,
pathways, note pool. Hidden truth keeps the v3 file names so existing evaluation code reads it.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from washeej import config
from washeej.calendar import _hijri
from washeej.sim import team_generator as TG          # shared constants and the workbook writer; not modified
from washeej.sim import team_generator_v2 as G2       # shared Arabic note texts and product names; not modified
from washeej.sim import team_generator_v3 as V3       # regimes and pathway tables reused unchanged; not modified

REGIMES = V3.REGIMES                                             # carried over UNCHANGED (non-goal, 15 section 1)
REGIMES_V4 = ("pessimistic", "central", "favourable")             # optimistic dropped (decision V-3)
STARTS = ("2022-11-01", "2023-02-01", "2023-05-01")             # development calendars
# each split has its own calendar, chosen so that the periods in which declines START do not overlap (out-of-time evaluation)
SPLIT_STARTS = {"dev": STARTS, "val": ("2025-04-01", "2025-05-01", "2025-06-01"), "test": ("2027-05-01", "2027-06-01", "2027-07-01")}
SPLIT_OF_SEEDS = {82: "val", 83: "test"}                         # seed // 1000; every other seed block is development
P_UNSEEN_SHAPE, P_COMBO = 0.30, 0.50                             # test split only: share of decliners / of P01 decliners
BUSINESS_IN = ("collection", "pos", "ecom")                      # external business inflows (own-account and loan flows excluded)
BUSINESS_OUT = ("supplier", "payroll", "tax", "own_out", "fee", "other_payment")
# decline pathways: weight, products forced, components that lose share, always-abrupt
DECLINE = {
    "P01": (0.17, (), ("collections",), False), "P02": (0.05, (), ("collections",), True),
    "P03": (0.11, (), ("sweep",), False), "P04": (0.14, ("PAYROLL",), ("payroll",), False),
    "P05": (0.09, ("WCF",), ("facility",), False), "P06": (0.08, ("POS",), ("pos",), False),
    "P07": (0.09, (), ("collections", "payroll", "engagement"), False), "P08": (0.07, (), ("collections", "pos"), False),
    "P09": (0.07, (), ("engagement", "collections", "payroll", "pos"), False), "P10": (0.05, (), ("sweep", "payroll"), False),
    "P11": (0.05, (), ("collections", "payroll", "pos", "sweep", "engagement"), True), "P12": (0.03, (), ("sweep", "collections"), False),
}
FOOTPRINT_NOTES = {"P01": ["deposit_rate", "statement"], "P02": [], "P03": ["statement", "deposit_rate"], "P04": ["payroll_offer"],
                   "P05": ["credit_inquiry"], "P06": ["mdr"], "P07": ["service_fail", "service_fail", "service_fail"],
                   "P08": ["price", "price"], "P09": ["users_removed"], "P10": ["mgmt", "mgmt"], "P11": [], "P12": ["distress"]}
# healthy twins: one per signal family, each a benign reason for the same observable pattern (weights are assumptions)
TWINS = {"H00": 0.42, "T_liquidity": 0.04, "T_churn": 0.07, "T_treasury": 0.05, "T_restructure": 0.05, "T_renewal": 0.05, "T_service": 0.05,
         "T_price": 0.05, "T_mgmt": 0.04, "T_contraction": 0.05, "T_season": 0.06, "T_shock": 0.04, "T_channel": 0.03}
# base monthly probability of an interaction of each kind, in EVERY customer (shared note pool)
BASE_NOTES = {"routine": 0.18, "positive": 0.02, "minor_complaint": 0.015, "benign_other_bank": 0.01, "negation": 0.006,
              "audit_statement": 0.008, "expansion": 0.008, "price": 0.010, "deposit_rate": 0.004, "payroll_offer": 0.002,
              "service_fail": 0.012, "mgmt": 0.004, "credit_inquiry": 0.009, "clearance": 0.002, "users_removed": 0.003, "statement": 0.006,
              # every kind a pathway or twin can emit also happens at a base rate, so no note kind belongs to one role only
              "mdr": 0.004, "distress": 0.004, "facility_renewal": 0.004, "disruption": 0.004, "project_gap": 0.004, "ecom": 0.003,
              "costcut": 0.004, "treasury": 0.004, "seasonal": 0.005, "recovery_meeting": 0.002}
PRODUCT_AR = G2.PRODUCT_AR
TYPE_NEG = G2.NEGATIVE
TYPE_POS = G2.POSITIVE

# ------------------------------------------------------------------------------------------------ v4 additions
P_WHOLE = 0.35                     # C1/C2: a payer or branch that moves, moves entirely with this probability (assumption)
VOL_SCALE = 0.32                   # C9 (V-2): median sd of monthly log money-in change 0.43 on a calibration seed (v3.1: 0.17 -> 0.29)
FEED_SOURCES = ("transactions", "monthly_flows", "balances", "payroll_files", "facility_events", "interactions")
_ALL = {"transactions", "balances", "payroll_files", "facility_events", "interactions", "accounts"}
BANKS = {   # C12: each bank is its own population (assumptions; 15 section 5)
    "a": dict(index=1, decline_share=0.06, late_p=0.03, sources=_ALL, schema="a"),
    "b": dict(index=2, decline_share=0.08, late_p=0.03, sources={"monthly_flows", "facility_events", "interactions"}, schema="b"),
    "c": dict(index=3, decline_share=0.10, late_p=0.10, sources=_ALL, schema="c"),
    "d": dict(index=4, decline_share=0.12, late_p=0.03, sources={"transactions", "balances", "facility_events", "accounts"}, schema="d"),
    "e": dict(index=5, decline_share=0.08, late_p=0.03, sources=_ALL, schema="e"),            # unseen schema; sealed test only
}
OBS_NOISE = {"payroll": 0.03, "sweep": 0.4, "engagement": 0.15, "facility": 0.04}   # C11; collections and POS use the customer's sigma


PAYROLL_TYPES = dict(cycle="datetime64[ns]", due_date="datetime64[ns]", submitted_at="datetime64[ns]", available_at="datetime64[ns]",
                     beneficiaries="int64", amount="float64", rejected_items="int64")
FACILITY_TYPES = dict(date="datetime64[ns]", available_at="datetime64[ns]")
INTERACTION_TYPES = dict(occurred_at="datetime64[ns]", available_at="datetime64[ns]", resolution_days="int64")


def _typed(df: pd.DataFrame, types: dict) -> pd.DataFrame:
    """Per-customer frames can be empty (object columns); fix the types once they are joined."""
    return df.astype({c: t for c, t in types.items() if c in df.columns})


def delivered(sim: dict) -> set[str]:
    return set(BANKS[sim["bank"]]["sources"])


@dataclass(frozen=True)
class V4Config:
    n_customers: int = 1500
    months: int = 48
    regime: str = "central"
    bank: str = "a"
    decline_share: float | None = None    # None: the bank's share (BANKS)
    distress_share: float = 0.02
    recovery_share: float = 0.01
    apart_share: float = 0.02
    p_concurrent: float = 0.25
    external_credit: bool = True          # D4: other-lender inquiries are generated; evaluation also runs without them
    start: str | None = None
    split: str = "dev"                    # dev | val | test; only `test` switches on the unseen variants
    cash_model: str = "v31"               # surplus cash: "v31" steady payments to others; "v30" the flawed month-end sweep
    vol_scale: float = VOL_SCALE


# ============================================================================================ small helpers
def _rng(seed: int, k: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([seed, k, stream])


def _pick(rng, weights: dict) -> str:
    keys = list(weights)
    p = np.array([weights[x] for x in keys], dtype=float)
    return str(rng.choice(keys, p=p / p.sum()))


def asof_view(df: pd.DataFrame, t: pd.Timestamp) -> pd.DataFrame:
    """The rows the bank could see on day t. The one place where as-of reads are defined."""
    return df[df.available_at <= pd.Timestamp(t)]


def monthly_inflow(tx: pd.DataFrame) -> pd.DataFrame:
    t = tx[tx.flow.isin(BUSINESS_IN)]
    g = t.groupby([t.customer_id, t.date.dt.to_period("M").dt.to_timestamp().rename("month")]).amount.sum()
    return g.rename("inflow_amount").reset_index()


class _Cal:
    def __init__(self, start: str, months: int):
        self.months = pd.date_range(start, periods=months, freq="MS")
        self.days = pd.date_range(self.months[0], self.months[-1] + pd.offsets.MonthEnd(0), freq="D")
        self.D, self.T = len(self.days), months
        self.mi = ((self.days.year - self.months[0].year) * 12 + self.days.month - self.months[0].month).to_numpy()
        self.first = np.searchsorted(self.mi, np.arange(months))
        self.last = np.r_[self.first[1:], self.D] - 1
        hij = np.array([_hijri(d.year, d.month, d.day)[0] for d in self.days])
        self.ramadan = np.bincount(self.mi, weights=(hij == 9).astype(float)) / np.bincount(self.mi)
        self.hajj = np.bincount(self.mi, weights=(hij == 12).astype(float)) / np.bincount(self.mi)
        m = self.months.month.to_numpy()
        self.summer = np.isin(m, [7, 8]).astype(float)
        self.qend = np.isin(m, [3, 6, 9, 12]).astype(float)
        self.dow = np.where(self.days.day_of_week.to_numpy() == 4, 0.35, np.where(self.days.day_of_week.to_numpy() == 5, 0.65, 1.12))


# ============================================================================================ profile, role, timeline
def _allocation(seed: int, cfg: V4Config) -> list[tuple[str, str]]:
    """(role, scenario) per customer; independent of the regime."""
    rng = _rng(seed, 0, 99)
    n = cfg.n_customers
    counts = {r: int(round(n * s)) for r, s in (("decline", cfg.decline_share), ("distress", cfg.distress_share),
                                                  ("recovery", cfg.recovery_share), ("apart", cfg.apart_share))}
    out = []
    ids = list(DECLINE)
    w = np.array([DECLINE[i][0] for i in ids])
    quota = np.floor(counts["decline"] * w / w.sum()).astype(int)
    rest = counts["decline"] - quota.sum()
    quota[rng.choice(len(ids), size=rest, replace=False, p=w / w.sum())] += 1
    for i, q in zip(ids, quota):
        out += [("decline", i)] * int(q)
    out += [("distress", "P13")] * counts["distress"]
    out += [("recovery", "R14")] * counts["recovery"]
    out += [("apart", "A_split")] * counts["apart"]
    out += [("healthy", _pick(rng, TWINS)) for _ in range(n - len(out))]
    rng.shuffle(out)
    return [tuple(x) for x in out]


def _variant(seed: int, k: int, role: str, scen: str, cfg: V4Config) -> dict:
    """Test-only variants, on their own random stream (so the regimes still share one population). Empty elsewhere."""
    out = dict(shape=None, severity=1.0, combo=False)
    if cfg.split != "test" or role != "decline":
        return out
    v = _rng(seed, k, 13)
    u_shape, shape = float(v.random()), str(v.choice(["two_phase", "logistic_late"]))
    sev, u_combo = float(v.choice([0.9, 1.1])), float(v.random())
    out["severity"] = sev
    if u_shape < P_UNSEEN_SHAPE and not DECLINE[scen][3]:                         # abrupt pathways stay abrupt
        out["shape"] = shape
    out["combo"] = scen == "P01" and u_combo < P_COMBO                            # payer migration together with a service exit
    return out


def _profile(seed: int, k: int, role: str, scen: str, shift: pd.Timedelta = pd.Timedelta(0), vol: float = VOL_SCALE) -> dict:
    r = _rng(seed, k, 1)
    sector = str(TG.SECTORS_AR[r.integers(len(TG.SECTORS_AR))])
    if scen in ("P06", "T_channel"):
        sector = ["تجزئة", "أغذية ومطاعم", "صحة"][r.integers(3)]
    seg = int(r.choice(4, p=[0.25, 0.4, 0.25, 0.1]))
    (e_lo, e_hi), inflow_med, users = TG.SEG[seg]
    forced = set(DECLINE[scen][1]) if scen in DECLINE else set()
    if scen in ("T_renewal",):
        forced.add("WCF")
    if scen in ("A_split", "T_restructure"):
        forced.add("PAYROLL")
    if scen == "T_channel":
        forced.add("POS")
    retail = sector in ("تجزئة", "أغذية ومطاعم", "صحة")
    has_pos = "POS" in forced or (retail and r.random() < 0.8) or r.random() < 0.1
    has_ecom = (has_pos and r.random() < 0.35) or (sector == "تقنية" and r.random() < 0.6)
    multibank = bool(r.random() < 0.4)
    return dict(
        sector=sector, seg=seg, users=users, emp=int(r.integers(e_lo, e_hi + 1)), base=float(inflow_med * r.lognormal(0, 0.45)),
        has_pos=bool(has_pos), has_ecom=bool(has_ecom), has_pay=bool("PAYROLL" in forced or r.random() < 0.85),
        has_wcf=bool("WCF" in forced or r.random() < 0.45), has_card=bool(r.random() < 0.4), multibank=multibank,
        wallet=float(r.uniform(0.5, 0.95)) if multibank else 1.0,
        n_payers=int(r.integers(*[(3, 16), (8, 41), (15, 81), (25, 121)][seg])), alpha=float(r.uniform(0.8, 2.0)),
        shift=shift, n_payees=int(r.integers(5, 30)), branches=int(min(1 + seg, 1 + r.integers(0, 4))), salary=float(r.uniform(5_000, 11_000)),
        payday=int(r.choice([25, 26, 27, 28, 1])), buffer=float(r.uniform(0.2, 2.0)), cost=float(r.uniform(0.80, 0.94)),
        amp=float(r.lognormal(0, 0.35)), sigma=float(min(vol * r.lognormal(0, 0.45) * G2.SECTOR_VOL.get(sector, 1.0), 0.6)),
        onboard=pd.Timestamp("2015-01-01") + pd.Timedelta(days=int(r.integers(0, 2700))), rm=int(r.integers(1, 9)),
        group=bool(r.random() < 0.15), other_banks=int(r.integers(2, 5)) if multibank else int(r.integers(0, 2)),
        service_rm=bool(seg >= 2 or r.random() < 0.3), name=f"{TG.NAME_A[r.integers(3)]} {TG.NAME_B[r.integers(len(TG.NAME_B))]} {TG.NAME_C[sector]}")


def _timeline(seed: int, k: int, role: str, scen: str, cfg: V4Config, cal: _Cal) -> dict:
    """Latent dates and the share-loss path. Only has_footprint and the lead depend on the regime (stream 4)."""
    r = _rng(seed, k, 3)
    o = int(r.integers(cal.first[18], cal.first[cal.T - 8]))                    # planned onset day
    final = float(r.uniform(0.35, 1.0))
    prog = int(r.integers(30, 181))
    shape = str(r.choice(["linear", "logistic", "step"], p=[0.45, 0.35, 0.20]))
    driver_extra = int(r.integers(0, 61))
    confirm = int(r.integers(14, 121))
    var = _variant(seed, k, role, scen, cfg)
    final = min(1.0, final * var["severity"])
    shape = var["shape"] or shape
    reg = _rng(seed, k, 4)
    u_none, u_lead = float(reg.random()), float(reg.random())
    t = np.arange(cal.D, dtype=float)
    loss = np.zeros(cal.D)
    info = dict(o=o, has_footprint=False, lead=0, final=0.0, shape=shape, prog=prog, driver=None, fp_start=None, onset=None,
                outcome=None, confirm=None, recovery=None)
    if role == "decline":
        abrupt = DECLINE[scen][3]
        spec = REGIMES[cfg.regime]
        fp = (not abrupt) and u_none >= spec["p_none"]
        lead = int(round(spec["lead"][0] + u_lead * (spec["lead"][1] - spec["lead"][0]))) if fp else 0
        if fp:                                                                   # precursor: share slips towards, not past, 15%
            a = o - lead
            loss = np.where((t >= a) & (t < o), 0.149 * (t - a + 1) / (lead + 1), loss)
        x = np.clip((t - o) / prog, 0, 1)
        if shape == "logistic":
            x = 1 / (1 + np.exp(-10 * (x - 0.5)))
            x = np.where(t >= o + prog, 1.0, x)
            x = np.where(t <= o, 0.0, (x - x[min(o, cal.D - 1)]).clip(0) / (1 - 1 / (1 + np.exp(5))))
        if shape == "two_phase":                                                 # half way, a pause, then the rest
            y = np.clip((t - o) / prog, 0, 1)
            x = np.where(y < 0.35, y / 0.35 * 0.5, np.where(y < 0.65, 0.5, 0.5 + (y - 0.65) / 0.35 * 0.5))
        elif shape == "logistic_late":
            y = np.clip((t - o) / prog, 0, 1)
            lo_, hi_ = 1 / (1 + np.exp(9.0)), 1 / (1 + np.exp(-3.0))
            x = (1 / (1 + np.exp(-12 * (y - 0.75))) - lo_) / (hi_ - lo_)
        main = final if (shape == "step" or abrupt) else 0.16 + (final - 0.16) * np.clip(x, 0, 1)
        loss = np.where(t >= o, main, loss)
        done = int(np.argmax(loss >= 0.95 * final - 1e-9))
        info |= dict(has_footprint=fp, lead=lead, final=final, onset=o, driver=max(0, o - lead - driver_extra),
                     fp_start=o - lead if fp else None, outcome=max(done, o), confirm=confirm)
    elif role == "recovery":                                                     # slips to at most 12%, then returns
        a = o - 90
        up = np.clip((t - a) / 90, 0, 1)
        down = np.clip((t - o) / 90, 0, 1)
        loss = 0.12 * np.clip(up - down, 0, 1)
        info |= dict(driver=max(0, a - driver_extra), recovery=min(o + 90, cal.D - 1))
    elif role == "apart":
        loss = np.where(t >= o, float(r.uniform(0.2, 0.4)) * np.clip((t - o) / 45, 0, 1), 0.0)
        info |= dict(driver=o)
    info["loss"] = loss
    return info


def _distress(seed: int, k: int, o: int, cal: _Cal) -> tuple[np.ndarray, int, int | None]:
    r = _rng(seed, k, 8)
    t = np.arange(cal.D, dtype=float)
    depth, recovers = float(r.uniform(0.3, 0.6)), bool(r.random() < 0.55)
    f = 1 - depth * np.clip((t - (o - 120)) / 150, 0, 1)
    rec = None
    if recovers:
        back = o + 30 + int(r.integers(60, 181))
        f = np.where(t >= back, np.minimum(1.0, f + depth * np.clip((t - back) / 120, 0, 1)), f)
        rec = min(back + 120, cal.D - 1)
    onset = int(np.argmax(f <= 0.85)) if (f <= 0.85).any() else o
    return f, onset, rec


# ============================================================================================ one customer
def _customer(seed: int, k: int, cid: str, role: str, scen: str, cfg: V4Config, cal: _Cal, truth_only: bool) -> dict:
    tl = _timeline(seed, k, role, scen, cfg, cal)
    var = _variant(seed, k, role, scen, cfg)
    names_v = [x for x in (var["shape"], "P01+P07" if var["combo"] else None) if x]
    biz_distress = None
    if role == "distress":
        biz_distress, onset, rec = _distress(seed, k, tl["o"], cal)
        tl |= dict(onset=onset, driver=max(0, onset - 60), recovery=rec)
    day = lambda i: pd.NaT if i is None else cal.days[int(i)]
    month_of = lambda i: pd.NaT if i is None else cal.months[cal.mi[int(i)]]
    truth = dict(customer_id=cid, scenario_id=scen, role=role, regime=cfg.regime, has_footprint=bool(tl["has_footprint"]),
                 lead_days_planned=int(tl["lead"]), severity=round(float(tl["final"]), 3), driver_at=day(tl["driver"]),
                 footprint_start_at=day(tl["fp_start"]), onset_at=day(tl["onset"]) if role in ("decline", "distress") else pd.NaT,
                 legacy_onset_month=month_of(tl["outcome"]) if role == "decline" else (month_of(tl["onset"]) if role == "distress" else pd.NaT),
                 outcome_at=day(tl["outcome"]),
                 outcome_confirmed_at=day(tl["outcome"]) + pd.Timedelta(days=tl["confirm"]) if tl["outcome"] is not None else pd.NaT,
                 recovery_at=day(tl["recovery"]), variant=",".join(names_v), bank=cfg.bank)
    shift = cal.months[0] - pd.Timestamp(STARTS[seed % len(STARTS)])               # zero for development: ages stay comparable
    if cfg.split == "dev":
        shift = pd.Timedelta(0)
    p = _profile(seed, k, role, scen, shift, cfg.vol_scale)
    if p["shift"]:                                                   # untouched for development, so its output is unchanged
        p["onboard"] = p["onboard"] + p["shift"]
    cx = _rng(seed, k, 7)
    concurrent = str(cx.choice(["T_season", "T_feed", "T_restructure", "T_treasury", "T_service"])) if cx.random() < cfg.p_concurrent else None
    truth |= dict(scenario_secondary=concurrent or "")
    if truth_only:
        return dict(truth=truth, loss=tl["loss"])

    b = _rng(seed, k, 2)
    D, T, mi, t = cal.D, cal.T, cal.mi, np.arange(cal.D)
    loss = tl["loss"]
    comps = set(DECLINE[scen][2]) if scen in DECLINE else ({"payroll"} if scen == "A_split" else set())
    if var["combo"]:
        comps |= set(DECLINE["P07"][2])
    if scen == "R14":
        comps = {str(_rng(seed, k, 9).choice(["collections", "payroll", "sweep"]))}
    L = {c: (loss if c in comps else np.zeros(D)) for c in ("collections", "sweep", "payroll", "facility", "pos", "engagement")}
    marks = {x for x in (scen, concurrent) if x and x.startswith("T_")}
    tw = _rng(seed, k, 10)
    t0 = int(tw.integers(cal.first[12], cal.first[T - 8]))                       # start day of a benign twin pattern
    u = (t - t0).astype(float)

    # ---------------------------------------------------------------- business activity (monthly level, daily shape)
    amp = p["amp"] * (2.0 if "T_season" in marks else 1.0)
    retail = p["sector"] in ("تجزئة", "أغذية ومطاعم")
    season = 1 + amp * ((0.22 if retail else -0.10) * cal.ramadan - 0.08 * cal.hajj
                        - (0.12 if p["sector"] in ("مقاولات", "عقار") else 0.04) * cal.summer + (0.0 if retail else 0.07) * cal.qend)
    e = np.zeros(T)
    phi = float(b.uniform(0.15, 0.55))
    z = b.standard_normal(T)
    e[0] = p["sigma"] * z[0]
    for i in range(1, T):
        e[i] = phi * e[i - 1] + np.sqrt(1 - phi * phi) * p["sigma"] * z[i]
    shock = np.where(b.random(T) < 0.04, b.normal(0, 0.35, T), 0.0)
    trend = np.exp(np.cumsum(b.normal(float(b.normal(0.002, 0.004)), 0.010, T)))
    level = p["base"] * np.clip(season, 0.2, None) * trend * np.exp(e + shock)
    activity = level[mi] / 30.4 * cal.dow
    factor = np.ones(D)
    if biz_distress is not None:
        factor *= biz_distress
    if scen == "P12":
        factor *= 1 - 0.35 * np.clip((t - (tl["o"] - 60)) / 150, 0, 1)
    if "T_contraction" in marks:
        factor *= 1 - float(tw.uniform(0.25, 0.5)) * np.clip(u / 120, 0, 1)
    if "T_shock" in marks:
        factor = np.where((u >= 0) & (u < int(tw.integers(25, 60))), factor * float(tw.uniform(0.4, 0.6)), factor)
    activity = activity * factor

    rows: list[tuple[np.ndarray, str, str, np.ndarray, np.ndarray, np.ndarray, bool]] = []

    def add(days, flow, direction, cp, amount, count=None, own=False):
        days = np.asarray(days, dtype=int)
        amount = np.round(np.asarray(amount, dtype=float), 2)
        keep = (days >= 0) & (days < D) & (amount >= 0.01)
        if keep.any():
            n = days.size
            cnt = np.ones(n, dtype=int) if count is None else np.broadcast_to(np.asarray(count, dtype=int), (n,))
            rows.append((days[keep], flow, direction, np.broadcast_to(np.asarray(cp, dtype=object), (n,))[keep], amount[keep], cnt[keep], own))

    pos_share = float(b.uniform(0.3, 0.7)) if p["has_pos"] else 0.0
    eco_share = float(b.uniform(0.05, 0.2)) if p["has_ecom"] else 0.0
    shift = np.zeros(D)
    if "T_channel" in marks:
        shift = 0.6 * np.clip(u / 90, 0, 1)

    # ---------------------------------------------------------------- collections: payer pool with ordinary churn
    n = p["n_payers"]
    w = b.pareto(p["alpha"], n) + 0.05
    w /= w.sum()
    leave = np.where(b.random(n) < 1 - (1 - 0.012) ** T, b.integers(0, D, n), D + 1)        # about 14% of payers leave a year
    gap = b.integers(0, 75, n)
    replaced = b.random(n) < 0.8
    if "T_churn" in marks:                                                       # a main contract ends; no bank move
        top = int(np.argmax(w))
        leave[top], replaced[top] = t0, False
    order = b.permutation(n)                                                     # which payers would move first
    if scen == "P02":
        order = np.argsort(-w)
    elsewhere = b.random(n) < (1 - p["wallet"])                                  # always paid into another bank: never visible
    freq = b.choice([1, 2, 4], size=n, p=[0.55, 0.25, 0.20])
    pay = np.repeat(np.arange(n), freq * T)
    month = np.concatenate([np.repeat(np.arange(T), f) for f in freq])
    when = cal.first[month] + (b.random(pay.size) * (cal.last[month] - cal.first[month] + 1)).astype(int)
    coll_month = np.bincount(mi, weights=activity * (1 - pos_share - eco_share))
    pr = _rng(seed, k, 14)
    years = np.arange(T) // 12
    drift = np.exp(pr.normal(0, 0.25, (n, int(years.max()) + 1)))              # C1: healthy volume change per payer and year
    norm_ = (w[:, None] * drift).sum(0)
    amount = (w[pay] * drift[pay, years[month]] / norm_[years[month]] * coll_month[month] / freq[pay]
              * b.lognormal(-0.03, 0.25, pay.size) / max(p["wallet"], 0.4))
    new = when >= leave[pay] + gap[pay]                                          # the replacement payer
    gone = (when >= leave[pay]) & ~(new & replaced[pay])
    s_pay = np.where(pr.random(n) < P_WHOLE, 1.0, pr.uniform(0.2, 0.9, n))     # C1: share of its volume a payer redirects
    wr = w * s_pay
    start_c = np.empty(n)
    start_c[order] = np.cumsum(wr[order]) - wr[order]
    S_ = float(wr.sum())
    lc = L["collections"][when]
    mv = s_pay[pay] * np.clip((lc - start_c[pay]) / np.maximum(wr[pay], 1e-9), 0, 1)
    mv = mv + (1 - mv) * np.clip((lc - S_) / max(1 - S_, 1e-9), 0, 1)          # the weighted share moved equals the latent loss
    amount = amount * (1 - mv)
    keep = ~gone & ~elsewhere[pay] & (mv < 0.999)
    ids_ = pr.integers(0, 2 ** 40, 2 * n)
    names = np.array([f"CP{x:010x}" for x in ids_[:n]], dtype=object)           # C6: opaque, also for replacement payers
    names2 = np.array([f"CP{x:010x}" for x in ids_[n:]], dtype=object)
    cp = np.where(new & replaced[pay], names2[pay], names[pay])
    add(when[keep], "collection", "in", cp[keep], amount[keep])

    # ---------------------------------------------------------------- POS and e-commerce settlements (daily)
    terminals = max(1, int(round(p["emp"] / 12))) if p["has_pos"] else 0
    noise_pos, noise_eco = b.lognormal(0, 0.12, D), b.lognormal(0, 0.18, D)
    if p["has_pos"]:
        amt = activity * pos_share * noise_pos * (1 - L["pos"]) * (1 - shift)
        add(t, "pos", "in", "POS-NETWORK", amt, np.maximum((amt / 250).astype(int), 1))
    if p["has_ecom"] or "T_channel" in marks:
        amt = activity * (eco_share * noise_eco + pos_share * shift * noise_pos)
        add(t, "ecom", "in", "ECOM-GATEWAY", amt, np.maximum((amt / 400).astype(int), 1))

    # ---------------------------------------------------------------- payroll files, one per branch and cycle
    emp0 = max(1, int(round(p["emp"] * b.uniform(0.85, 1.0)))) if p["has_pay"] else 0
    walk = np.exp(np.cumsum(b.normal(0, 0.012, T)))
    head = emp0 * walk / walk[0]
    if "T_restructure" in marks:
        head *= 1 - float(tw.uniform(0.2, 0.4)) * np.clip((np.arange(T) - mi[t0]) / 3, 0, 1)
    if "T_contraction" in marks:
        head *= 1 - float(tw.uniform(0.1, 0.3)) * np.clip((np.arange(T) - mi[t0]) / 4, 0, 1)
    if biz_distress is not None:
        head *= 1 - 0.5 * (1 - biz_distress[cal.last])
    files = []
    jit, late_u = b.integers(0, 3, (T, p["branches"])), b.random((T, p["branches"]))
    br_w = b.dirichlet(np.full(p["branches"], 4.0))
    br_order = b.permutation(p["branches"])
    rej_u = b.random((T, p["branches"]))                                     # drawn up front: later draws do not depend on the regime
    pay_noise = b.lognormal(0, 0.01, T)
    pw = _rng(seed, k, 15)
    nb = p["branches"]
    s_br = np.where(pw.random(nb) < P_WHOLE, 1.0, pw.uniform(0.2, 1.0, nb))      # C2: share of a branch that moves
    close_m = np.where(pw.random(nb) < 1 - (1 - 0.03) ** (T / 12), pw.integers(6, T, nb), T + 1)   # C2: healthy closure or cut
    close_f = np.where(pw.random(nb) < 0.5, 0.0, pw.uniform(0.3, 0.8, nb))
    prop, bad, mult = float(pw.beta(1.5, 48.5)), pw.random(T) < 0.05 / 12, float(pw.uniform(1.0, 2.0))   # C3
    if p["has_pay"]:
        wo = br_w[br_order] * s_br[br_order]
        cdf = np.cumsum(wo) - wo
        S_b = float(wo.sum())
        for i in range(T):
            due = int(min(cal.first[i] + p["payday"] - 1, cal.last[i]))
            lost = float(L["payroll"][due])
            for j, br in enumerate(br_order):
                mv_ = s_br[br] * np.clip((lost - cdf[j]) / max(wo[j], 1e-9), 0, 1)
                mv_ = mv_ + (1 - mv_) * np.clip((lost - S_b) / max(1 - S_b, 1e-9), 0, 1)
                kept = (1 - mv_) * (close_f[br] if i >= close_m[br] else 1.0)
                ben = int(round(head[i] * br_w[br] * kept))
                if ben <= 0:
                    continue
                late = late_u[i, br] < (0.30 if bad[i] else prop) * (1 + (mult - 1) * min(lost / 0.3, 1.0))
                sub = due + (int(jit[i, br]) + 1 if late else -int(jit[i, br]))
                sub = int(np.clip(sub, cal.first[i], cal.last[i]))                # a cycle is paid inside its own month
                bonus = 1.12 if cal.months[i].month in (12,) else 1.0
                value = round(float(ben * p["salary"] * pay_noise[i] * bonus), 2)
                files.append(dict(customer_id=cid, branch=f"B{br + 1}", cycle=cal.months[i], due_date=cal.days[due],
                                  submitted_at=cal.days[sub], available_at=cal.days[sub], beneficiaries=ben, amount=value,
                                  rejected_items=int(rej_u[i, br] < 0.05)))
                add([sub], "payroll", "out", f"{cid}-BR{br + 1}", [value], [ben])

    # ---------------------------------------------------------------- suppliers, tax, fees
    biz_month = np.bincount(mi, weights=activity)
    sup_month = np.maximum(biz_month * p["cost"] - (head * p["salary"] if p["has_pay"] else 0), biz_month * 0.3)
    sup_month = sup_month * b.lognormal(0, 0.10, T)
    moved_supply = 1 - (loss[cal.last] if scen in ("P09", "P11") else 0.0)       # only a full exit takes payables with it
    sup_month = sup_month * moved_supply * (1 - (loss[cal.last] * 0.6 if scen in ("P01", "P02", "P08") else 0.0))
    m = p["n_payees"]
    ww = b.pareto(1.5, m) + 0.2
    ww /= ww.sum()
    pm = np.repeat(np.arange(T), m)
    wv = np.tile(ww, T)
    pd_ = cal.first[pm] + (b.random(pm.size) * (cal.last[pm] - cal.first[pm] + 1)).astype(int)
    add(pd_, "supplier", "out", np.tile(np.array([f"{cid}-SU{i:02d}" for i in range(m)], dtype=object), T),
        wv * sup_month[pm] * b.lognormal(-0.02, 0.2, pm.size))
    for i in range(3, T, 3):
        add([cal.first[i] + 20], "tax", "out", "ZATCA", [0.04 * biz_month[i - 3:i].sum() * b.lognormal(0, 0.08)])
    add(cal.first + 2, "fee", "out", "BANK-FEES", np.maximum(biz_month * 0.001, 50))

    # ---------------------------------------------------------------- facility, DPD
    limit = p["base"] * float(b.uniform(1.0, 2.0)) if p["has_wcf"] else 0.0
    util = np.clip(float(b.uniform(0.35, 0.7)) + np.cumsum(b.normal(0, 0.015, T)) + b.normal(0, 0.04, T), 0.05, 0.98) if p["has_wcf"] else np.zeros(T)
    facility_events, closures, reopens = [], [], []
    liq_frac, liq_dur = (float(tw.uniform(0.2, 0.5)), int(tw.integers(1, 4))) if "T_liquidity" in marks else (0.0, 0)
    dpd = np.zeros(T)
    if b.random() < 0.03:
        dpd[int(b.integers(6, T - 2))] = float(b.integers(5, 26))
    if p["has_wcf"]:
        if "facility" in comps:
            util = util * (1 - L["facility"][cal.last])
            if role == "decline":
                closures.append(("WCF", tl["outcome"]))
                facility_events.append(("early_repayment", tl["outcome"]))
        if "T_renewal" in marks:
            util[mi[t0]] = 0.0
            closures.append(("WCF", t0))
            reopens.append(("WCF", min(t0 + 25, D - 1)))
            facility_events.append(("renewal", t0))
        fr_ = _rng(seed, k, 16)
        anniv = int(fr_.integers(0, 12))
        for i in range(anniv, T, 12):                                            # C4: yearly renewal, every role
            d_ = int(cal.first[i] + fr_.integers(0, 28))
            if role == "decline" and tl["driver"] is not None and d_ >= tl["driver"]:
                if d_ >= (tl["outcome"] if tl["outcome"] is not None else D) or fr_.random() >= 0.7:
                    continue
            facility_events.append(("renewal", d_))
        if not ("facility" in comps and role == "decline") and fr_.random() < 1 - (1 - 0.02) ** (T / 12):
            d_ = int(fr_.integers(cal.first[6], cal.first[T - 2]))                 # C4: early repayment from surplus or refinancing here
            facility_events.append(("early_repayment", d_))
            closures.append(("WCF", d_))
        if liq_dur:
            util[mi[t0]:mi[t0] + liq_dur] = np.clip(util[mi[t0]:mi[t0] + liq_dur] + 0.2, 0, 0.98)
        if biz_distress is not None or scen == "P12":
            f_ = factor[cal.last]
            util = np.clip(util + 0.8 * (1 - f_), 0, 0.99)
            dpd = np.where(f_ < 0.8, np.clip(30 + 200 * (0.8 - f_), 0, 120).round(), dpd)
        loan_m = limit * util
        for i in range(1, T):
            delta = loan_m[i] - loan_m[i - 1]
            if closures and cal.last[i] >= closures[0][1] and not reopens:
                loan_m[i], delta = 0.0, -loan_m[i - 1]
            add([cal.first[i] + 5], "loan_draw" if delta > 0 else "loan_repay", "in" if delta > 0 else "out", "BANK-LOAN", [abs(delta)])
        if closures and not reopens:
            util = np.where(cal.last >= closures[0][1], 0.0, util)
    else:
        loan_m = np.zeros(T)

    # ---------------------------------------------------------------- own-account transfers and balance
    own_share = float(np.clip(b.lognormal(np.log(0.015), 0.7), 0.002, 0.12)) * (4.0 if p["multibank"] else 1.0)
    extra = np.zeros(T)
    if "T_treasury" in marks:
        extra = float(tw.uniform(0.04, 0.10)) * np.clip((np.arange(T) - mi[t0]) / 2, 0, 1)
    own_noise = b.lognormal(0, 0.4, (T, 2))
    own_when = cal.first[:, None] + (b.random((T, 2)) * 27).astype(int)
    visible_coll = np.bincount(mi, weights=activity)
    for half in range(2):
        base_amt = visible_coll * (own_share + extra) / 2 * own_noise[:, half]
        leak = visible_coll * 0.7 * L["sweep"][cal.last] / 2 * own_noise[:, half] ** 0.3
        add(own_when[:, half], "own_out", "out", f"{cid}-OWN-OTHERBANK", base_amt + leak, own=True)
    if liq_dur:                                                                  # C10: one large payment, then the buffer rebuilds
        add([t0], "other_payment", "out", "OTHER-PAYEES", [liq_frac * max(float(np.mean(biz_month[:12])) * p["cost"], 1.0) * p["buffer"]])
    hb = _rng(seed, k, 19)
    habit, habit_share = bool(hb.random() < 0.15), float(hb.uniform(0.3, 0.7))   # C5: month-end sweep habit, every role
    # balance: walk month by month; a shortfall is topped up from the customer's own account elsewhere, excess is moved out
    flat = {x: np.concatenate([r[i] for r in rows]) if rows else np.array([]) for i, x in ((0, "day"), (4, "amt"))}
    sign = np.concatenate([np.full(r[0].size, 1.0 if r[2] == "in" else -1.0) for r in rows])
    daily = np.bincount(flat["day"], weights=flat["amt"] * sign, minlength=D)
    typical_out = max(float(np.mean(biz_month[:12])) * p["cost"], 1.0)
    opening = typical_out * p["buffer"]
    eod, bal = np.empty(D), opening
    for i in range(T):
        a, z_ = cal.first[i], cal.last[i]
        seg_ = bal + np.cumsum(daily[a:z_ + 1])
        low = float(seg_.min())
        if low < 0.02 * typical_out:                                             # top-up on the first day of the month
            top = 0.1 * typical_out - low
            add([a], "own_in", "in", f"{cid}-OWN-OTHERBANK", [top], own=True)
            seg_ = seg_ + round(top, 2)
        if cfg.cash_model == "v30":                                  # kept so the frozen v3.0 data can be reproduced
            cap = typical_out * max(p["buffer"] * 2.5, 1.0) * (1 - 0.7 * L["sweep"][z_])
            if seg_[-1] > cap:
                move = round(float(seg_[-1] - cap * 0.8), 2)
                move = min(move, float(seg_[-1]))
                add([z_], "own_out", "out", f"{cid}-OWN-OTHERBANK", [move], own=True)
                seg_[-1] -= round(move, 2)
        else:
            # v3.1: ordinary surplus is paid out steadily (owners, investments, other payees), a share of the excess each
            # month, never to the customer's own account. Only a LEAKING customer moves its buffer to the own account.
            usual = typical_out * max(p["buffer"] * 2.5, 1.0) * 0.8
            kept = usual * (1 - 0.7 * L["sweep"][z_])
            surplus = round(float(max(seg_[-1] - usual, 0.0)) * 0.35, 2)
            leaked = round(float(max(min(seg_[-1], usual) - kept, 0.0)) * 0.35, 2)
            if surplus >= 0.01:
                to_own = round(surplus * habit_share, 2) if habit else 0.0
                if to_own >= 0.01:
                    add([z_], "own_out", "out", f"{cid}-OWN-OTHERBANK", [to_own], own=True)
                if surplus - to_own >= 0.01:
                    add([z_], "other_payment", "out", "OTHER-PAYEES", [round(surplus - to_own, 2)])
                seg_[-1] -= surplus
            if leaked >= 0.01:
                add([z_], "own_out", "out", f"{cid}-OWN-OTHERBANK", [leaked], own=True)
                seg_[-1] -= leaked
        eod[a:z_ + 1] = seg_
        bal = float(seg_[-1])

    tx = pd.DataFrame(dict(
        customer_id=cid, date=cal.days.values[np.concatenate([r[0] for r in rows])],
        flow=np.concatenate([np.full(r[0].size, r[1], dtype=object) for r in rows]),
        direction=np.concatenate([np.full(r[0].size, r[2], dtype=object) for r in rows]),
        counterparty_id=np.concatenate([r[3] for r in rows]), count=np.concatenate([r[5] for r in rows]),
        amount=np.concatenate([r[4] for r in rows]),
        is_own_account=np.concatenate([np.full(r[0].size, r[6]) for r in rows])))
    tx["available_at"] = tx.date
    tx["revision"] = 0
    balances = pd.DataFrame(dict(customer_id=cid, date=cal.days, opening_balance=opening, eod_balance=eod, available_at=cal.days))

    # ---------------------------------------------------------------- engagement and service
    users = np.full(T, float(p["users"]))
    flip = b.random(T)
    step = b.choice([-1, 1], T)
    for i in range(1, T):
        users[i] = max(1.0, users[i - 1] + (step[i] if flip[i] < 0.03 else 0))
    logins = users * float(b.uniform(10, 20)) * np.exp(b.normal(0, 0.15, T)) * (1 - 0.8 * L["engagement"][cal.last])
    failed = b.poisson(float(b.gamma(2.0, 0.5)) + 0.2, T).astype(float)
    incident = _rng(seed, 0, 20).integers(6, T, 3)                               # bank-wide incident months, all customers
    hit = b.random(3) < 0.35
    for i_, h_ in zip(incident, hit):
        if h_:
            failed[i_] += b.poisson(4)
    if "T_service" in marks:
        failed[mi[t0]:mi[t0] + 3] += float(tw.uniform(2, 4))
    if scen == "P07" or var["combo"]:
        a_ = mi[max(tl["o"] - max(tl["lead"], 1), 0)]
        failed[a_:mi[tl["o"]] + 2] += 3.0 if tl["has_footprint"] else 0.0

    # ---------------------------------------------------------------- products
    held = ["CASA"] + [c for c, h in (("PAYROLL", p["has_pay"]), ("POS", p["has_pos"]), ("ECOM", p["has_ecom"] or "T_channel" in marks),
                                       ("WCF", p["has_wcf"]), ("CARD", p["has_card"])) if h]
    if role == "decline" and loss[-1] >= 0.9:
        closures += [(c, tl["outcome"] + 20) for c, k_ in (("PAYROLL", "payroll"), ("POS", "pos")) if k_ in comps and c in held]
    if p["has_card"] and b.random() < 0.05:
        closures.append(("CARD", int(b.integers(cal.first[4], cal.first[T - 3]))))
    close_at = {}
    for c, d_ in closures:
        if d_ is not None and d_ < D:
            close_at.setdefault(c, int(d_))
    prods = []
    for code in held:
        od = min(p["onboard"] + pd.Timedelta(days=int(b.integers(0, 400))), cal.days[0] - pd.Timedelta(days=30))
        if code in close_at:
            prods.append(dict(client_id=cid, product_type=PRODUCT_AR[code], open_date=od, status="مغلق", close_date=cal.days[close_at[code]], close_reason="طلب العميل"))
        else:
            prods.append(dict(client_id=cid, product_type=PRODUCT_AR[code], open_date=od, status="نشط", close_date=pd.NaT, close_reason=None))
    for code, d_ in reopens:
        prods.append(dict(client_id=cid, product_type=PRODUCT_AR[code], open_date=cal.days[d_], status="نشط", close_date=pd.NaT, close_reason=None))

    # ---------------------------------------------------------------- interactions: shared pool, recording probability and lag
    n_r = _rng(seed, k, 5)
    plan: list[tuple[str, int]] = []
    kinds = list(BASE_NOTES)
    um = n_r.random((T, len(kinds)))
    for i, j in zip(*np.nonzero(um < np.array([BASE_NOTES[x] for x in kinds]))):
        plan.append((kinds[j], int(cal.first[i] + n_r.integers(0, 28))))
    ev_r = _rng(seed, k, 11)

    def maybe(kind, d_, prob):
        v, jit_ = ev_r.random(), int(ev_r.integers(-10, 11))
        if v < prob and 0 <= d_ + jit_ < D:
            plan.append((kind, int(d_ + jit_)))

    if role == "decline" and tl["has_footprint"]:
        for kind in FOOTPRINT_NOTES[scen] + (FOOTPRINT_NOTES["P07"] if var["combo"] else []):
            maybe(kind, tl["fp_start"] + int(ev_r.random() * tl["lead"]), 0.5)
    if role == "decline":
        maybe({"P05": "clearance"}.get(scen, "statement"), tl["onset"] + int(ev_r.integers(0, 45)), 0.3)
    if role == "distress" or scen == "P12":
        maybe("distress", tl["o"] - 30, 0.7)
    if role == "recovery":
        maybe("payroll_offer", tl["o"] - 60, 0.7)
        maybe("recovery_meeting", tl["o"] + 15, 0.6)
    if role == "apart":
        maybe("payroll_offer", tl["o"], 0.4)
    for mark, kind, prob, times in (("T_churn", "project_gap", 0.6, 1), ("T_treasury", "treasury", 0.6, 1), ("T_restructure", "costcut", 0.7, 1),
                                    ("T_renewal", "facility_renewal", 0.8, 1), ("T_service", "service_fail", 0.8, 3), ("T_price", "price", 0.9, 2),
                                    ("T_mgmt", "mgmt", 1.0, 2), ("T_contraction", "costcut", 0.4, 1), ("T_season", "seasonal", 0.4, 1),
                                    ("T_shock", "disruption", 0.8, 1), ("T_channel", "ecom", 0.8, 1),
                                    ("T_liquidity", "disruption", 0.5, 1)):
        if mark in marks:
            for j in range(times):
                maybe(kind, t0 + 25 * j, prob)
    ints = []
    rec_r = _rng(seed, k, 12)
    for kind, d_ in sorted(plan, key=lambda x: x[1]):
        recorded, lag, ev_text = rec_r.random() < 0.85, int(rec_r.geometric(0.25)) - 1, G2.compose(kind, rec_r)
        status_u, res = rec_r.random(), int(rec_r.integers(0, 15))
        if not recorded or (kind == "credit_inquiry" and not cfg.external_credit):
            continue
        avail = min(d_ + min(lag, 30), D - 1)
        etype, text = ev_text
        ints.append(dict(customer_id=cid, kind=kind, occurred_at=cal.days[d_], available_at=cal.days[avail], event_type=etype, text=text,
                         channel=G2.CHANNELS[5 if etype in ("استعلام ائتماني من بنك آخر", "تغيير إداري") else (4 if etype == "اجتماع" else int(status_u * 4))],
                         ai_sentiment="سلبي" if kind in TYPE_NEG else ("إيجابي" if kind in TYPE_POS else "محايد"),
                         status="مفتوح" if kind == "service_fail" and status_u < 0.2 else "محلول", resolution_days=res))

    # ---------------------------------------------------------------- feed coverage and the derived monthly snapshot
    status = np.array(["received"] * T, dtype=object)
    if "T_feed" in marks:
        a_ = mi[t0]
        status[a_:a_ + int(tw.integers(1, 4))] = "missing"
    files_df = pd.DataFrame(files, columns=["customer_id", "branch", "cycle", "due_date", "submitted_at", "available_at", "beneficiaries",
                                            "amount", "rejected_items"])
    fac_df = pd.DataFrame([dict(customer_id=cid, event=e_, date=cal.days[int(d_)], available_at=cal.days[int(d_)])
                           for e_, d_ in facility_events if d_ is not None and d_ < D], columns=["customer_id", "event", "date", "available_at"])
    int_df = pd.DataFrame(ints, columns=["customer_id", "kind", "occurred_at", "available_at", "event_type", "text", "channel", "ai_sentiment",
                                         "status", "resolution_days"])
    tx, balances, files_df, fac_df, int_df, feed = _feeds(seed, k, cid, cfg, cal, status, tx, balances, files_df, fac_df, int_df)
    accounts, tx = _accounts(seed, k, cid, p, tx)
    observable = _observable(cid, role, comps, loss, p, cal)
    tm = tx.assign(m=mi[np.searchsorted(cal.days.values, tx.date.values)])
    files = files_df.to_dict("records")

    def msum(flows, col="amount"):
        s = tm[tm.flow.isin(flows)]
        return np.bincount(s.m, weights=s[col], minlength=T)

    ben = np.zeros(T)
    for f in files:
        ben[cal.months.get_loc(f["cycle"])] += f["beneficiaries"]
    active_terms = np.round(terminals * (1 - L["pos"][cal.last])) if p["has_pos"] else np.zeros(T)
    mo = pd.DataFrame(dict(
        client_id=cid, snapshot_month=cal.months,
        avg_balance=np.bincount(mi, weights=eod) / np.bincount(mi), eom_balance=eod[cal.last],
        inflow_count=msum(BUSINESS_IN, "count"), inflow_amount=msum(BUSINESS_IN),
        outflow_count=msum(BUSINESS_OUT, "count"), outflow_amount=msum(BUSINESS_OUT),
        self_transfer_out_amount=msum(("own_out",)), payroll_employees=ben, payroll_amount=msum(("payroll",)),
        pos_volume=msum(("pos",)), ecom_volume=msum(("ecom",)), active_pos_terminals=active_terms,
        loan_outstanding=loan_m, utilization_pct=np.where(loan_m > 0, util if util.size == T else util[cal.last], 0.0),
        dpd_days=dpd, active_products=0, digital_logins=logins, active_users=users, failed_txn_count=failed,
        bank_revenue=msum(BUSINESS_IN) * 0.004 + loan_m * 0.006 / 12))
    for col in mo.columns[2:]:
        if col != "utilization_pct":
            mo[col] = np.round(np.clip(mo[col].astype(float), 0, None)).astype("int64")
    mo["utilization_pct"] = mo.utilization_pct.clip(0, 1).round(3)
    mend = cal.months + pd.offsets.MonthEnd(0)
    mo["active_products"] = [sum(1 for q in prods if q["open_date"] <= x and (pd.isna(q["close_date"]) or q["close_date"] > x)) for x in mend]
    mo.loc[status != "received", [c for c in mo.columns[2:] if c != "active_products"]] = 0

    customer = dict(
        client_id=cid, company_name=p["name"], sector=p["sector"], segment=TG.SEG_AR[p["seg"]], onboarding_date=p["onboard"],
        annual_revenue_band=TG.BAND_AR[p["seg"]], employees_count=int(mo.payroll_employees.iloc[0]) or int(p["emp"]),
        service_model="مدير علاقة مخصص" if p["service_rm"] else "رقمي ذاتي", rm_id=f"RM-{p['rm']:03d}",
        stc_group_customer=p["group"], other_banks_count=p["other_banks"])

    # ---------------------------------------------------------------- labels (team rule on the PRIMARY onset)
    om = int(cal.mi[tl["onset"]]) if role in ("decline", "distress") else None
    labels = []
    dtype = {"P01": "تحصيل", "P02": "تحصيل", "P03": "سيولة", "P04": "رواتب", "P05": "تمويل", "P06": "تحصيل"}
    for i in range(T - 3):
        if role == "decline" and i >= om:
            break
        pos_ = bool(role == "decline" and om - 3 <= i < om)
        labels.append(dict(client_id=cid, as_of_month=cal.months[i], relationship_state="تراجع جزئي" if pos_ else "مستقر",
                           decline_next_90d=pos_, decline_type=dtype.get(scen, "شامل") if pos_ else "لا ينطبق",
                           decline_start_month=cal.months[om] if om is not None else pd.NaT,
                           root_cause="عرض منافس" if pos_ else "لا ينطبق", scenario_id=scen))

    return dict(truth=truth, customer=customer, monthly=mo, products=prods, interactions=int_df, files=files_df, transactions=tx,
                balances=balances, labels=pd.DataFrame(labels), coverage=pd.DataFrame(dict(client_id=cid, month=cal.months, status=status)),
                facility=fac_df, accounts=accounts, observable=observable, feed=feed)


# ============================================================================================ v4 helpers (C7, C8, C11)
def _day_index(cal, values) -> np.ndarray:
    return np.clip(np.searchsorted(cal.days.values, np.asarray(values, dtype="datetime64[ns]")), 0, cal.D - 1)


def _feeds(seed, k, cid, cfg, cal, status, tx, bal, files, fac, ints):
    """C7: what the bank could see when. Late batches per source and month, backfilled gaps, partial days, outages, revisions."""
    fr = _rng(seed, k, 17)
    bk = BANKS[cfg.bank]
    T, mi = cal.T, cal.mi
    dly = {s_: np.where(fr.random(T) < bk["late_p"], fr.integers(1, 11, T), 0) for s_ in FEED_SOURCES}
    back = np.where(status != "received", fr.integers(90, 181, T), 0)          # a gap (T_feed) is backfilled months later
    tx = tx.copy()
    rev_m = fr.random(T) < 0.01                                                  # revisions: restated 5-30 days later
    di = _day_index(cal, tx.date.values)
    pick = rev_m[mi[di]] & (fr.random(len(tx)) < 0.10)
    corr = None
    if pick.any():
        true = tx.loc[pick, "amount"].to_numpy()
        init = np.round(true * fr.uniform(0.85, 1.15, int(pick.sum())), 2)
        corr = tx.loc[pick].copy()
        corr["amount"] = np.round(true - init, 2)
        corr["revision"] = 1
        corr["available_at"] = corr.date + pd.to_timedelta(fr.integers(5, 31, int(pick.sum())), unit="D")
        tx.loc[pick, "amount"] = init
    partial = fr.random(cal.D) < 0.01                                            # partial days: part of the day arrives 1-2 days late
    late_row = partial[di] & (fr.random(len(tx)) < 0.5)
    tx["available_at"] = tx.available_at + pd.to_timedelta(np.where(late_row, fr.integers(1, 3, len(tx)), 0), unit="D")
    if corr is not None:
        tx = pd.concat([tx, corr[corr.amount != 0]], ignore_index=True)

    def shift(df, at, when, src):
        if df.empty:
            return df
        d_ = _day_index(cal, df[when].values)
        extra = dly[src][mi[d_]] + back[mi[d_]]
        av = df[at].values.astype("datetime64[ns]") + extra.astype("timedelta64[D]")
        floor = cal.days.values[cal.release[d_]]                                   # outage: nothing arrives until it ends
        return df.assign(**{at: np.maximum(av, floor)})

    tx = shift(tx, "available_at", "date", "transactions")
    bal = shift(bal, "available_at", "date", "balances")
    files = shift(files, "available_at", "submitted_at", "payroll_files")
    fac = shift(fac, "available_at", "date", "facility_events")
    ints = shift(ints, "available_at", "occurred_at", "interactions")
    due = (cal.months + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)).values
    rows = []
    for src, df, when in (("transactions", tx, "date"), ("balances", bal, "date"), ("payroll_files", files, "cycle"),
                          ("facility_events", fac, "date"), ("interactions", ints, "occurred_at")):
        m_ = mi[_day_index(cal, df[when].values)] if len(df) else np.array([], dtype=int)
        n_ = np.bincount(m_, minlength=T)
        last = pd.Series(df.available_at.values if len(df) else [], dtype="datetime64[ns]").groupby(m_).max().reindex(range(T))
        empty = due + (dly[src] + back).astype("timedelta64[D]")
        rows.append(pd.DataFrame(dict(customer_id=cid, source_name=src, period=cal.months, due_at=due, rows=n_,
                                      received_at=np.where(n_ > 0, last.values, empty))))
    mdue = due + np.timedelta64(4, "D")                                          # monthly aggregates: due on the 5th
    rows.append(pd.DataFrame(dict(customer_id=cid, source_name="monthly_flows", period=cal.months, due_at=mdue, rows=1,
                                  received_at=mdue + (dly["monthly_flows"] + back).astype("timedelta64[D]"))))
    feed = pd.concat(rows, ignore_index=True)
    off = ~feed.source_name.isin(bk["sources"])
    feed.loc[off, "received_at"], feed.loc[off, "rows"] = pd.NaT, 0
    return tx, bal, files, fac, ints, feed


def _accounts(seed, k, cid, p, tx):
    """C8: 1 to 6 accounts by size; each flow is booked on the account a bank would use."""
    r = _rng(seed, k, 18)
    kinds = ["CASA"] + (["PAYROLL"] if p["has_pay"] else []) + (["WCF"] if p["has_wcf"] else []) + \
        (["SETTLEMENT"] if p["has_pos"] or p["has_ecom"] else [])
    extra = int(np.clip(1 + p["seg"] + r.integers(0, 3), 1, 6)) - len(kinds)
    kinds += ["CASA"] * max(extra, 0)
    ids = [f"AC{x:010x}" for x in r.integers(0, 2 ** 40, len(kinds))]
    acc = pd.DataFrame(dict(account_id=ids, customer_id=cid, product=kinds))
    casa = np.array([i for i, kd in zip(ids, kinds) if kd == "CASA"], dtype=object)
    by = {kd: i for i, kd in zip(ids, kinds)}
    pick = casa[r.integers(0, len(casa), len(tx))]
    flow = tx.flow.to_numpy()
    acct = np.where(flow == "payroll", by.get("PAYROLL", casa[0]),
                    np.where(np.isin(flow, ["loan_draw", "loan_repay"]), by.get("WCF", casa[0]),
                             np.where(np.isin(flow, ["pos", "ecom"]), by.get("SETTLEMENT", casa[0]), pick)))
    return acc, tx.assign(account_id=acct)


def _observable(cid, role, comps, loss, p, cal):
    """C11 (hidden): first day the latent loss in a component exceeds 2 x that customer's simulated noise in it."""
    if role != "decline":
        return pd.DataFrame(columns=["customer_id", "component", "first_observable_at"])
    out = []
    for c in sorted(comps):
        noise = p["sigma"] if c in ("collections", "pos") else OBS_NOISE[c]
        hit = np.nonzero(loss >= 2 * noise)[0]
        if hit.size:
            out.append(dict(customer_id=cid, component=c, first_observable_at=cal.days[int(hit[0])]))
    return pd.DataFrame(out, columns=["customer_id", "component", "first_observable_at"])


# ============================================================================================ population
def simulate(seed: int, cfg: V4Config = V4Config(), truth_only: bool = False) -> dict:
    import dataclasses
    if cfg.decline_share is None:
        cfg = dataclasses.replace(cfg, decline_share=BANKS[cfg.bank]["decline_share"])
    start = cfg.start or SPLIT_STARTS[cfg.split][seed % len(SPLIT_STARTS[cfg.split])]
    cal = _Cal(start, cfg.months)
    eff = seed + 3_000_000 * BANKS[cfg.bank]["index"]                            # C12: one population per bank, same calendar
    o_r = _rng(eff, 0, 21)                                                       # C7: one bank-wide outage a year, 1-3 days
    cal.release = np.arange(cal.D)
    for y in range(int(np.ceil(cfg.months / 12))):
        a_ = int(o_r.integers(y * 365, min((y + 1) * 365, cal.D - 4)))
        n_ = int(o_r.integers(1, 4))
        cal.release[a_:a_ + n_] = min(a_ + n_, cal.D - 1)
    alloc = _allocation(eff, cfg)
    base_id = (seed % 90) * 1000 + 1000
    parts = [_customer(eff, k, f"C{cfg.bank.upper()}-{base_id + k + 1:05d}", role, scen, cfg, cal, truth_only)
             for k, (role, scen) in enumerate(alloc)]
    truth = pd.DataFrame([x["truth"] for x in parts])
    if truth_only:
        return dict(truth=truth, start=cal.days[0], end=cal.days[-1], loss={x["truth"]["customer_id"]: x["loss"] for x in parts})
    cu = pd.DataFrame([x["customer"] for x in parts])
    pr = pd.DataFrame([q for x in parts for q in x["products"]])
    pr.insert(0, "product_id", [f"PR-{i + 1:06d}" for i in range(len(pr))])
    mo = pd.concat([x["monthly"] for x in parts], ignore_index=True)
    it = _typed(pd.concat([x["interactions"] for x in parts], ignore_index=True), INTERACTION_TYPES).sort_values(["available_at", "customer_id"], kind="stable").reset_index(drop=True)
    labels = pd.concat([x["labels"] for x in parts], ignore_index=True)
    cov = pd.concat([x["coverage"] for x in parts], ignore_index=True)
    tx = pd.concat([x["transactions"] for x in parts], ignore_index=True)
    mf = tx.assign(month=tx.date.dt.to_period("M").dt.to_timestamp()).groupby(["customer_id", "month", "flow"], as_index=False)[["amount", "count"]].sum()
    fb = pd.concat([x["feed"] for x in parts], ignore_index=True)
    mf = mf.merge(fb[fb.source_name == "monthly_flows"][["customer_id", "period", "received_at"]].rename(columns={"period": "month", "received_at": "available_at"}),
                  on=["customer_id", "month"], how="left")
    return dict(bank=cfg.bank, accounts=pd.concat([x["accounts"] for x in parts], ignore_index=True),
        observable=pd.concat([x["observable"] for x in parts], ignore_index=True), feed_batches=fb, monthly_flows=mf,
        truth=truth, customers=cu.rename(columns={"client_id": "customer_id"}), products=pr, interactions=it, labels=labels, coverage=cov.rename(columns={"client_id": "customer_id"}),
        monthly=mo.rename(columns={"client_id": "customer_id", "snapshot_month": "month"}), transactions=tx,
        balances=pd.concat([x["balances"] for x in parts], ignore_index=True),
        payroll_files=_typed(pd.concat([x["files"] for x in parts if len(x["files"])], ignore_index=True), PAYROLL_TYPES),
        facility_events=_typed(pd.concat([x["facility"] for x in parts], ignore_index=True), FACILITY_TYPES),
        start=cal.days[0], end=cal.days[-1], raw=dict(customers=cu, monthly=mo, coverage=cov))


def generate_v4(name: str, seed: int, cfg: V4Config = V4Config(), out_dir: Path | None = None, delivery: bool = False) -> dict:
    """Write the team workbook and build it with the standard loader (so its checks run), then add the event tables the bank
    DELIVERS (others are not written), the feed log, hidden truth and metadata. `delivery`: also the bank-format files."""
    from washeej.team.load import build
    expected = SPLIT_OF_SEEDS.get(seed // 1000, "dev")
    if cfg.split != expected:                                   # a validation or test seed can never produce another split
        raise ValueError(f"seed {seed} belongs to the {expected!r} split, not {cfg.split!r}")
    if cfg.bank == "e" and cfg.split != "test":
        raise ValueError("bank E (unseen schema) exists only in the sealed test")
    sim = simulate(seed, cfg)
    out = Path(out_dir or config.SYNTH / name)
    work = out / "_work"
    work.mkdir(parents=True, exist_ok=True)
    src = BANKS[cfg.bank]["sources"]
    it = sim["interactions"] if "interactions" in src else sim["interactions"].iloc[0:0]
    ev = pd.DataFrame(dict(event_id=[f"EV-{i + 1:06d}" for i in range(len(it))], client_id=it.customer_id, event_date=it.available_at,
                           channel=it.channel, event_type=it.event_type, text=it.text, ai_sentiment=it.ai_sentiment, status=it.status,
                           resolution_days=it.resolution_days))
    xlsx = work / f"{name}.xlsx"
    TG._write_xlsx(xlsx, sim["raw"]["customers"], sim["products"], sim["raw"]["monthly"], ev, sim["labels"], sim["raw"]["coverage"], seed)
    manifest = build(name, xlsx, out_dir=out)
    xlsx.unlink()                                               # the workbook is an intermediate; public/ holds its content
    events = out / "events"
    events.mkdir(exist_ok=True)
    for tbl in ("transactions", "balances", "payroll_files", "facility_events", "interactions", "accounts", "monthly_flows"):
        if tbl in src:
            df = sim[tbl].drop(columns=["kind"]) if tbl == "interactions" else sim[tbl]
            df.assign(data_origin="SYNTHETIC").to_parquet(events / f"{tbl}.parquet", index=False)
    sim["coverage"].assign(data_origin="SYNTHETIC").to_parquet(events / "coverage.parquet", index=False)
    sim["feed_batches"].assign(data_origin="SYNTHETIC").to_parquet(events / "feed_batches.parquet", index=False)
    hid = out / "hidden"
    sim["truth"].to_parquet(hid / "v3_truth_hidden.parquet", index=False)            # v3 schema name, read by existing evaluation code
    sim["interactions"][["customer_id", "kind", "occurred_at", "available_at"]].to_parquet(hid / "v3_note_kinds_hidden.parquet", index=False)
    sim["observable"].to_parquet(hid / "v4_observable_hidden.parquet", index=False)
    meta = dict({k_: (sorted(v) if isinstance(v, set) else v) for k_, v in cfg.__dict__.items()}, generator="simgen.generator_v4",
                seed=seed, start=str(sim["start"].date()), decline_share_used=BANKS[cfg.bank]["decline_share"] if cfg.decline_share is None else cfg.decline_share)
    (out / "meta" / "v3_config.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")       # read by eval/dq_v3.py
    (out / "meta" / "bank_profile.json").write_text(json.dumps(dict(bank=cfg.bank, **{k_: (sorted(v) if isinstance(v, set) else v)
                                                                      for k_, v in BANKS[cfg.bank].items()}), indent=1), encoding="utf-8")
    (out / "meta" / "assumptions.json").write_text(json.dumps(ASSUMPTIONS, indent=1, ensure_ascii=False), encoding="utf-8")
    if delivery:
        from simgen import delivery as DL
        DL.render(sim, cfg.bank, out)
    return manifest


ASSUMPTIONS = {   # the register of 15 section 5, as used by this code (written into every dataset)
    "regimes": {r: REGIMES[r] for r in REGIMES_V4}, "onset": "15% loss of latent relationship share",
    "payer_redirect": "whole with p=0.35, else share U(0.2, 0.9); thresholds cumulative by payer", "payer_drift": "log-normal sd 0.25 per payer-year",
    "payer_churn": "about 14% a year (v3.1)", "payroll_move": "branch share: whole with p=0.35, else U(0.2, 1.0)",
    "branch_closure": "3% of branches a year; closed (p=0.5) or cut to U(0.3, 0.8)",
    "late_payroll": "customer propensity Beta(1.5, 48.5) (mean 3%); bad month 5% a year at 30%; a move multiplies by up to U(1, 2), gradually",
    "renewal": "yearly for every facility; decliners after the driver renew with p=0.7 until outcome", "early_repayment_any_role": "2% a year",
    "month_end_sweep_habit": "15% of customers, every role; 30-70% of surplus", "feed_late": "per source-month, bank late_p, 1-10 days",
    "feed_revision": "1% of months, 10% of rows, restated 5-30 days later", "partial_days": "1% of days, half the rows 1-2 days late",
    "outage": "one per bank-year, 1-3 days, all sources", "backfill_of_gaps": "90-180 days", "accounts": "1-6 by size",
    "banks": {b_: dict(decline_share=v["decline_share"], late_p=v["late_p"], sources=sorted(v["sources"])) for b_, v in BANKS.items()},
    "vol_scale": VOL_SCALE, "first_observable": "latent loss >= 2 x noise (collections, POS: customer sigma; payroll 0.03; sweep 0.4; engagement 0.15; facility 0.04)",
    "T_liquidity": "4% of customers; one payment of 20-50% of the buffer; utilisation +0.2 for 1-3 months",
}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--bank", choices=sorted(BANKS), default="a")
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--months", type=int, default=48)
    ap.add_argument("--regime", choices=REGIMES_V4, default="central")
    ap.add_argument("--delivery", action="store_true")
    a = ap.parse_args()
    man = generate_v4(a.name, a.seed, V4Config(n_customers=a.n, months=a.months, regime=a.regime, bank=a.bank,
                                               split=SPLIT_OF_SEEDS.get(a.seed // 1000, "dev")), delivery=a.delivery)
    print(json.dumps(man["rows"], ensure_ascii=False), man["status"])

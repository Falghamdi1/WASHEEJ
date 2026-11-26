"""Synthetic generator v3: EVENT LEVEL (counterparty x day flows, daily balances, payroll files, interactions with recording
lag), from which the team's monthly schema is derived. SYNTHETIC DATA; every company is fictional.

  python -m washeej.sim.team_generator_v3 team_v4_central_dev1 --seed 71001 --regime central

Design: deliverables/data_intelligence/02_Improved_Data_Architecture.md (D1-D6 approved 26 Nov 2026). G0, G1 and G2 are
untouched; this module only writes new dataset names. Every distribution here is a GENERATOR ASSUMPTION, not a fact
about any bank, unless a calibration source is named.

Ground truth (hidden/v3_truth_hidden.parquet; detection never reads it)
  role      decline (the bank's share of the customer's business falls by 15% or more), healthy, distress, recovery (warning
            signs that stop below 15% and reverse), apart (payroll split by policy: ambiguous).
  onset_at  the first day the affected products' share has fallen 15% (a LATENT quantity, independent of noisy
            observations). legacy_onset_month = the month the move is essentially complete (the G2 definition).
  regime    sets only whether a decliner has a precursor before onset and how long it is (section 4.3 of the design).
Same seed, same population: every random component has its own stream, so the regime changes decliners only.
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

REGIMES = {"pessimistic": dict(p_none=0.45, lead=(10, 60)),      # lead in days when a precursor exists
           "central": dict(p_none=0.30, lead=(10, 120)),
           "optimistic": dict(p_none=0.15, lead=(30, 180)),
           # added 26 Nov 2026 (user decision, before any detector run on v3): the only regime where enough decliners have a
           # precursor 60 days ahead for 75% early recall to be possible in timing; it does not make the precursor visible
           "favourable": dict(p_none=0.10, lead=(60, 240))}
STARTS = ("2022-11-01", "2023-02-01", "2023-05-01")             # development calendars
# each split has its own calendar, chosen so that the periods in which declines START do not overlap (out-of-time evaluation)
SPLIT_STARTS = {"dev": STARTS, "val": ("2025-04-01", "2025-05-01", "2025-06-01"), "test": ("2027-05-01", "2027-06-01", "2027-07-01")}
SPLIT_OF_SEEDS = {72: "val", 73: "test"}                         # seed // 1000; every other seed block is development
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
TWINS = {"H00": 0.46, "T_churn": 0.07, "T_treasury": 0.05, "T_restructure": 0.05, "T_renewal": 0.05, "T_service": 0.05,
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


@dataclass(frozen=True)
class V3Config:
    n_customers: int = 300
    months: int = 48
    regime: str = "central"
    decline_share: float = 0.08
    distress_share: float = 0.02
    recovery_share: float = 0.01
    apart_share: float = 0.02
    p_concurrent: float = 0.25
    external_credit: bool = True          # D4: other-lender inquiries are generated; evaluation also runs without them
    start: str | None = None
    split: str = "dev"                    # dev | val | test; only `test` switches on the unseen variants
    cash_model: str = "v31"               # surplus cash: "v31" steady payments to others; "v30" the flawed month-end sweep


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
def _allocation(seed: int, cfg: V3Config) -> list[tuple[str, str]]:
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


def _variant(seed: int, k: int, role: str, scen: str, cfg: V3Config) -> dict:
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


def _profile(seed: int, k: int, role: str, scen: str, shift: pd.Timedelta = pd.Timedelta(0)) -> dict:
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
        amp=float(r.lognormal(0, 0.35)), sigma=float(min(0.17 * r.lognormal(0, 0.45) * G2.SECTOR_VOL.get(sector, 1.0), 0.6)),
        onboard=pd.Timestamp("2015-01-01") + pd.Timedelta(days=int(r.integers(0, 2700))), rm=int(r.integers(1, 9)),
        group=bool(r.random() < 0.15), other_banks=int(r.integers(2, 5)) if multibank else int(r.integers(0, 2)),
        service_rm=bool(seg >= 2 or r.random() < 0.3), name=f"{TG.NAME_A[r.integers(3)]} {TG.NAME_B[r.integers(len(TG.NAME_B))]} {TG.NAME_C[sector]}")


def _timeline(seed: int, k: int, role: str, scen: str, cfg: V3Config, cal: _Cal) -> dict:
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
def _customer(seed: int, k: int, cid: str, role: str, scen: str, cfg: V3Config, cal: _Cal, truth_only: bool) -> dict:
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
                 recovery_at=day(tl["recovery"]), variant=",".join(names_v))
    shift = cal.months[0] - pd.Timestamp(STARTS[seed % len(STARTS)])               # zero for development: ages stay comparable
    if cfg.split == "dev":
        shift = pd.Timedelta(0)
    p = _profile(seed, k, role, scen, shift)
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
    cum_mid = np.empty(n)
    cum_mid[order] = np.cumsum(w[order]) - w[order] / 2
    elsewhere = b.random(n) < (1 - p["wallet"])                                  # always paid into another bank: never visible
    freq = b.choice([1, 2, 4], size=n, p=[0.55, 0.25, 0.20])
    pay = np.repeat(np.arange(n), freq * T)
    month = np.concatenate([np.repeat(np.arange(T), f) for f in freq])
    when = cal.first[month] + (b.random(pay.size) * (cal.last[month] - cal.first[month] + 1)).astype(int)
    coll_month = np.bincount(mi, weights=activity * (1 - pos_share - eco_share))
    amount = w[pay] * coll_month[month] / freq[pay] * b.lognormal(-0.03, 0.25, pay.size) / max(p["wallet"], 0.4)
    new = when >= leave[pay] + gap[pay]                                          # the replacement payer
    gone = (when >= leave[pay]) & ~(new & replaced[pay])
    moved = cum_mid[pay] < L["collections"][when]
    keep = ~gone & ~moved & ~elsewhere[pay]
    names = np.array([f"{cid}-PY{i:03d}" for i in range(n)], dtype=object)
    names2 = np.array([f"{cid}-PY{i:03d}b" for i in range(n)], dtype=object)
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
    if p["has_pay"]:
        cdf = np.cumsum(br_w[br_order]) - br_w[br_order]
        for i in range(T):
            due = int(min(cal.first[i] + p["payday"] - 1, cal.last[i]))
            lost = float(L["payroll"][due])
            for j, br in enumerate(br_order):
                kept = 1 - np.clip((lost - cdf[j]) / br_w[br], 0, 1)             # branches move one after another
                ben = int(round(head[i] * br_w[br] * kept))
                if ben <= 0:
                    continue
                late = late_u[i, br] < (0.03 + (0.3 if 0 < lost < 0.9 else 0.0))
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
                add([z_], "other_payment", "out", "OTHER-PAYEES", [surplus])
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
    balances = pd.DataFrame(dict(customer_id=cid, date=cal.days, opening_balance=opening, eod_balance=eod))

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
                                    ("T_shock", "disruption", 0.8, 1), ("T_channel", "ecom", 0.8, 1)):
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
    tm = tx.assign(m=mi[np.searchsorted(cal.days.values, tx.date.values)])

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

    return dict(truth=truth, customer=customer, monthly=mo, products=prods, interactions=ints, files=files, transactions=tx,
                balances=balances, labels=pd.DataFrame(labels),
                coverage=pd.DataFrame(dict(client_id=cid, month=cal.months, status=status)),
                facility=[dict(customer_id=cid, event=e_, date=cal.days[int(d_)], available_at=cal.days[int(d_)])
                          for e_, d_ in facility_events if d_ is not None])


# ============================================================================================ population
def simulate(seed: int, cfg: V3Config = V3Config(), truth_only: bool = False) -> dict:
    start = cfg.start or SPLIT_STARTS[cfg.split][seed % len(SPLIT_STARTS[cfg.split])]
    cal = _Cal(start, cfg.months)
    alloc = _allocation(seed, cfg)
    base_id = (seed % 90) * 1000 + 1000
    parts = [_customer(seed, k, f"CL-{base_id + k + 1:05d}", role, scen, cfg, cal, truth_only) for k, (role, scen) in enumerate(alloc)]
    truth = pd.DataFrame([x["truth"] for x in parts])
    if truth_only:
        return dict(truth=truth, start=cal.days[0], end=cal.days[-1], loss={x["truth"]["customer_id"]: x["loss"] for x in parts})
    cu = pd.DataFrame([x["customer"] for x in parts])
    pr = pd.DataFrame([q for x in parts for q in x["products"]])
    pr.insert(0, "product_id", [f"PR-{i + 1:06d}" for i in range(len(pr))])
    mo = pd.concat([x["monthly"] for x in parts], ignore_index=True)
    it = pd.DataFrame([q for x in parts for q in x["interactions"]]).sort_values(["available_at", "customer_id"], kind="stable").reset_index(drop=True)
    labels = pd.concat([x["labels"] for x in parts], ignore_index=True)
    cov = pd.concat([x["coverage"] for x in parts], ignore_index=True)
    tx = pd.concat([x["transactions"] for x in parts], ignore_index=True)
    fac_cols = ["customer_id", "event", "date", "available_at"]
    return dict(
        truth=truth, customers=cu.rename(columns={"client_id": "customer_id"}), products=pr, interactions=it, labels=labels, coverage=cov.rename(columns={"client_id": "customer_id"}),
        monthly=mo.rename(columns={"client_id": "customer_id", "snapshot_month": "month"}), transactions=tx,
        balances=pd.concat([x["balances"] for x in parts], ignore_index=True),
        payroll_files=pd.DataFrame([q for x in parts for q in x["files"]]),
        facility_events=pd.DataFrame([q for x in parts for q in x["facility"]], columns=fac_cols),
        start=cal.days[0], end=cal.days[-1], raw=dict(customers=cu, monthly=mo, coverage=cov))


def generate_v3(name: str, seed: int, cfg: V3Config = V3Config(), out_dir: Path | None = None) -> dict:
    """Write the team workbook, build it with the standard loader (so the 34 checks run), then add the event tables."""
    from washeej.team.load import build
    expected = SPLIT_OF_SEEDS.get(seed // 1000, "dev")
    if cfg.split != expected:                                   # a validation or test seed can never produce another split
        raise ValueError(f"seed {seed} belongs to the {expected!r} split, not {cfg.split!r}")
    sim = simulate(seed, cfg)
    out = Path(out_dir or config.SYNTH / name)
    work = out / "_work"
    work.mkdir(parents=True, exist_ok=True)
    it = sim["interactions"]
    ev = pd.DataFrame(dict(event_id=[f"EV-{i + 1:06d}" for i in range(len(it))], client_id=it.customer_id, event_date=it.available_at,
                           channel=it.channel, event_type=it.event_type, text=it.text, ai_sentiment=it.ai_sentiment, status=it.status,
                           resolution_days=it.resolution_days))
    xlsx = work / f"{name}.xlsx"
    TG._write_xlsx(xlsx, sim["raw"]["customers"], sim["products"], sim["raw"]["monthly"], ev, sim["labels"], sim["raw"]["coverage"], seed)
    manifest = build(name, xlsx, out_dir=out)
    events = out / "events"
    events.mkdir(exist_ok=True)
    for tbl in ("transactions", "balances", "payroll_files", "facility_events", "coverage"):
        sim[tbl].assign(data_origin="SYNTHETIC").to_parquet(events / f"{tbl}.parquet", index=False)
    it.drop(columns=["kind"]).assign(data_origin="SYNTHETIC").to_parquet(events / "interactions.parquet", index=False)
    sim["truth"].to_parquet(out / "hidden" / "v3_truth_hidden.parquet", index=False)
    it[["customer_id", "kind", "occurred_at", "available_at"]].to_parquet(out / "hidden" / "v3_note_kinds_hidden.parquet", index=False)
    (out / "meta" / "v3_config.json").write_text(json.dumps(dict(cfg.__dict__, generator="team_generator_v3", seed=seed,
                                                                 start=str(sim["start"].date())), indent=1), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--months", type=int, default=48)
    ap.add_argument("--regime", choices=sorted(REGIMES), default="central")
    ap.add_argument("--decline-share", type=float, default=0.08)
    ap.add_argument("--no-external-credit", action="store_true")
    a = ap.parse_args()
    man = generate_v3(a.name, a.seed, V3Config(n_customers=a.n, months=a.months, regime=a.regime, decline_share=a.decline_share,
                                               external_credit=not a.no_external_credit,
                                               split=SPLIT_OF_SEEDS.get(a.seed // 1000, "dev")))
    print(json.dumps(man["rows"], ensure_ascii=False), man["status"])

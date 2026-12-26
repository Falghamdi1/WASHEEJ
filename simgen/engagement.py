"""Digital engagement experiment: synthetic session records (docs/platform/07_Engagement_Experiment_Protocol.md section 4).
SYNTHETIC DATA ONLY. Every value below is an assumption approved in that protocol; none comes from a bank or a cited study.

A separate module: the frozen generators are imported for their calendar and never edited, and no existing dataset file is
written. It is simulator code, so it may read the hidden role and onset; the columns a model sees are built by
eval/eng_features.py from the records alone.

Random draws use [seed, bank, 9000 + stream]; the frozen generator only uses streams below 100. Every world makes the same
draws and compares them with its own rates, so worlds differ only by their assumptions.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import ndtri

from simgen.generator_v4 import BANKS as V4_BANKS
from simgen.generator_v4 import _Cal
from washeej import config

USERS = {"micro": 2, "small": 4, "medium": 8, "large": 18}                # as washeej.sim.team_generator.SEG
RETAIL = ("تجزئة", "أغذية ومطاعم")
BUILDERS = ("مقاولات", "عقار")
LOW_USE, WEEK_SD, WEEKDAY_SHARE = 0.15, 0.3, 0.9                          # weekday = Sunday to Thursday
PORTAL, MINUTES_MEDIAN, MINUTES_SD = 0.6, 6.0, 0.6
MAX_SETUP, MAX_FEED, RISE = 0.16, 0.06, 0.03                              # events a year; harmless ones are thinned from the maximum
DAYS_PER_MONTH = 365.25 / 12
_BASE = dict(p=0.21, start=(-60, 60), elasticity=0.3, setup=0.08, feed=0.03, missing=0.03, late=0.05)
WORLDS = {
    "null": _BASE | dict(p=0.0, elasticity=0.0),
    "weak": _BASE | dict(p=0.10, start=(0, 90)),
    "central": _BASE,
    "strong": _BASE | dict(p=0.40, start=(-120, 0)),
    "more_harmless": _BASE | dict(setup=0.16, feed=0.06),
    "poor_feed": _BASE | dict(missing=0.10, late=0.15),
    "few_central": _BASE | dict(setup=0.02 * 8 / 11, feed=0.02 * 3 / 11),
    "few_strong": _BASE | dict(p=0.40, start=(-120, 0), setup=0.02 * 8 / 11, feed=0.02 * 3 / 11),
}


@dataclass
class Records:
    """Session records of one bank dataset, held as user x day matrices (`session_rows` writes them out one row per session)."""
    customers: np.ndarray          # customer_id per customer index
    user_customer: np.ndarray      # customer index per user
    days: pd.DatetimeIndex
    counts: np.ndarray             # user x day: sessions
    minutes: np.ndarray            # user x day: total minutes
    feed: np.ndarray               # customer x day: records written by an integrated feed
    lag: np.ndarray                # customer x day: arrival delay in days; -1 = never received
    events: pd.DataFrame           # simulator side only (what happened to each customer); never a model input
    key: int


def _rng(seed: int, bank: str, stream: int) -> np.random.Generator:
    return np.random.default_rng([seed, V4_BANKS[bank]["index"], 9000 + stream])


def _hash(key: int, user, day, j, salt: int) -> np.ndarray:
    """One uniform per session in (0, 1), the same in every world for the same user, day and position."""
    m = np.uint64
    with np.errstate(over="ignore"):
        x = (m(key) + m(salt) * m(0xA24BAED4963EE407) + np.asarray(user, m) * m(0x9E3779B97F4A7C15) + np.asarray(day, m) * m(0xC2B2AE3D27D4EB4F)
             + np.asarray(j, m) * m(0x165667B19E3779F9))
        x = (x ^ (x >> m(30))) * m(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> m(27))) * m(0x94D049BB133111EB)
        x ^= x >> m(31)
    return ((x >> m(11)).astype(np.float64) + 0.5) / 2.0 ** 53


def _shape_draws(r: np.random.Generator, n: int) -> dict:
    """The one definition of a fall's shape, used for harmless falls and for real disengagement alike."""
    return dict(depth=r.uniform(0.3, 0.8, n), ramp=r.uniform(30, 90, n), leaving=r.random(n) < 0.5, order=r.random((n, max(USERS.values()))))


def _fall_factor(start: float, s: dict, i: int, n_users: int, D: int) -> np.ndarray:
    """users x days multiplier: all users fade together, or users leave one by one. Lasts to the end of the data."""
    t = np.arange(D)
    if not s["leaving"][i]:
        return np.broadcast_to(1 - s["depth"][i] * np.clip((t - start) / s["ramp"][i], 0, 1), (n_users, D))
    k = int(np.clip(round(s["depth"][i] * n_users), 1, n_users - 1))
    out = np.ones((n_users, D))
    for j, u in enumerate(np.argsort(s["order"][i][:n_users])[:k]):
        out[u, t >= start + s["ramp"][i] * (j + 1) / k] = 0.0
    return out


def _poisson(u: np.ndarray, lam: np.ndarray) -> np.ndarray:
    """Inverse-CDF Poisson, so the same uniform gives matching counts across worlds."""
    out = np.zeros(u.shape, np.int16)
    p = np.exp(-lam)
    idx = np.flatnonzero(u.ravel() > p.ravel())
    uu, ll, pp = u.ravel()[idx], lam.ravel()[idx], p.ravel()[idx]
    cc, k, flat = pp.copy(), 0, out.ravel()
    while len(idx) and k < 400:
        k += 1
        pp = pp * ll / k
        cc = cc + pp
        flat[idx] = k
        go = uu > cc
        idx, uu, ll, pp, cc = idx[go], uu[go], ll[go], pp[go], cc[go]
    return out


def _poisson_events(r: np.random.Generator, n: int, max_rate: float, D: int) -> dict:
    cust = np.repeat(np.arange(n), r.poisson(max_rate * D / 365.25, n))
    m = len(cust)
    return dict(cust=cust, start=r.uniform(0, D, m), u=r.random(m), v=r.random(m)) | dict(shape=_shape_draws(r, m))


def _season(cal: _Cal, sector: str) -> np.ndarray:
    """The frozen generator's sector pattern (generator_v4, `season`), at half its strength and for an average customer."""
    s = ((0.22 if sector in RETAIL else -0.10) * cal.ramadan - 0.08 * cal.hajj - (0.12 if sector in BUILDERS else 0.04) * cal.summer
         + (0.0 if sector in RETAIL else 0.07) * cal.qend)
    return 1 + 0.5 * s


def simulate(customers: pd.DataFrame, truth: pd.DataFrame, monthly: pd.DataFrame, *, start: str, months: int, seed: int, bank: str, world: str) -> Records:
    """customers: customer_id, size_band, sector_ar. truth: customer_id, role, onset_at. monthly: customer_id, month, txn_count (NaN = not received)."""
    w = WORLDS[world]
    cal = _Cal(start, months)
    n, D, ids = len(customers), cal.D, customers.customer_id.to_numpy()
    tr = truth.set_index("customer_id").reindex(ids)
    U = customers.size_band.map(USERS).to_numpy(int)
    uc = np.repeat(np.arange(n), U)
    first = np.r_[0, np.cumsum(U)]

    # normal use
    r = _rng(seed, bank, 1)
    rate = r.uniform(10, 20, len(uc))
    low = r.random(n) < LOW_USE
    total = np.bincount(uc, rate, n)
    rate = np.where(low[uc], rate / total[uc] * (365.25 / 7 / 12), rate) / DAYS_PER_MONTH
    dow = cal.days.day_of_week.to_numpy()
    working = np.isin(dow, [6, 0, 1, 2, 3])
    weekday = np.where(working, WEEKDAY_SHARE / 5, (1 - WEEKDAY_SHARE) / 2) * 7
    week = np.arange(D) // 7
    noise = np.exp(WEEK_SD * _rng(seed, bank, 2).standard_normal((n, week[-1] + 1)) - WEEK_SD ** 2 / 2)[:, week]
    seas = {s: _season(cal, s)[cal.mi] for s in customers.sector_ar.unique()}
    season = np.stack([seas[s] for s in customers.sector_ar])
    act = np.ones((n, D))
    if w["elasticity"]:
        c = monthly.pivot(index="customer_id", columns="month", values="txn_count").reindex(index=ids, columns=cal.months)
        rel = c.div(c.iloc[:, :12].median(axis=1).replace(0, np.nan), axis=0)          # own first year, before any onset, so a later fall never shifts it
        rel = rel.clip(0.05, 20).fillna(1.0).to_numpy()
        act = (rel ** w["elasticity"])[:, cal.mi]
    cust_day = (noise * season * act * weekday).astype(np.float32)
    lam = rate[:, None].astype(np.float32) * cust_day[uc]
    del noise, season, act, cust_day

    # what happens to each customer
    feed = np.zeros((n, D), np.int8)
    ev = {k: np.zeros(n, int) for k in ("n_setup", "n_feed", "n_rise")}
    harmless: list[list[int]] = [[] for _ in range(n)]

    def fall(ci: int, st: float, s: dict, i: int) -> None:
        a, b = first[ci], first[ci + 1]
        lam[a:b] *= _fall_factor(st, s, i, b - a, D).astype(np.float32)

    for name, stream, mx, rt in (("n_setup", 3, MAX_SETUP, w["setup"]), ("n_feed", 4, MAX_FEED, w["feed"])):
        e = _poisson_events(_rng(seed, bank, stream), n, mx, D)
        for i in np.flatnonzero(e["u"] < rt / mx):
            ci = int(e["cust"][i])
            fall(ci, e["start"][i], e["shape"], i)
            ev[name][ci] += 1
            harmless[ci].append(int(e["start"][i]))
            if name == "n_feed" and e["v"][i] < 0.5:                      # half of the switches are visible in the channel field
                feed[ci, (np.arange(D) >= e["start"][i]) & working] = 1
    e = _poisson_events(_rng(seed, bank, 5), n, RISE, D)
    for i, ci in enumerate(e["cust"]):                                    # size 1.2 to 1.8, reached over 30 to 90 days
        up = 1 + (0.2 + 0.6 * e["v"][i]) * np.clip((np.arange(D) - e["start"][i]) / e["shape"]["ramp"][i], 0, 1)
        lam[first[ci]:first[ci + 1]] *= up.astype(np.float32)
        ev["n_rise"][ci] += 1
    r = _rng(seed, bank, 6)
    u_dis, u_start, shape = r.random(n), r.random(n), _shape_draws(r, n)
    leaves = (tr.role.to_numpy() == "decline") & (u_dis < w["p"])
    onset = (pd.to_datetime(tr.onset_at) - cal.days[0]).dt.days.to_numpy()
    start_day = np.full(n, np.nan)
    for ci in np.flatnonzero(leaves):
        start_day[ci] = onset[ci] + w["start"][0] + u_start[ci] * (w["start"][1] - w["start"][0])
        fall(ci, start_day[ci], shape, ci)

    # records
    counts = _poisson(_rng(seed, bank, 7).random(lam.shape), lam.astype(np.float64))
    del lam
    key = int(_rng(seed, bank, 8).integers(1, 2 ** 62))
    minutes = np.zeros(counts.shape)
    u, d, j = _positions(counts)
    np.add.at(minutes.ravel(), u * D + d, _minutes(key, u, d, j))
    r = _rng(seed, bank, 9)
    lag = np.where(r.random((n, D)) < w["late"], r.integers(1, 11, (n, D)), 0).astype(np.int8)
    lag[(r.random((n, months)) < w["missing"])[:, cal.mi]] = -1
    for y in range(int(np.ceil(D / 365.25))):                             # one outage a year, 1 to 3 days, every customer
        a, k = int(r.integers(int(y * 365.25), min(int((y + 1) * 365.25), D))), int(r.integers(1, 4))
        lag[:, a:a + k] = -1
    events = pd.DataFrame(dict(customer_id=ids, low_use=low, disengages=leaves, disengage_day=start_day, harmless_days=harmless, **ev))
    return Records(ids, uc, cal.days, counts, minutes, feed, lag, events, key)


def _positions(counts: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """user, day and position within the day of every session."""
    uu, dd = np.nonzero(counts)
    c = counts[uu, dd].astype(int)
    j = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)
    return np.repeat(uu, c), np.repeat(dd, c), j


def _minutes(key: int, u, d, j) -> np.ndarray:
    return MINUTES_MEDIAN * np.exp(MINUTES_SD * ndtri(_hash(key, u, d, j, 1)))


def session_rows(r: Records) -> pd.DataFrame:
    """One row per record that arrived: customer, pseudonymous user, start, minutes, channel, available_at."""
    u, d, j = _positions(r.counts)
    c = r.user_customer[u]
    slot = np.arange(len(r.user_customer)) - np.searchsorted(r.user_customer, r.user_customer)
    at = lambda day, frac: r.days.values[day] + ((8 + 9 * frac) * 3600).astype("timedelta64[s]")
    x = pd.DataFrame(dict(customer_id=r.customers[c], user_ref=np.char.add("U", slot[u].astype(str)), started_at=at(d, _hash(r.key, u, d, j, 2)),
                          minutes=np.round(_minutes(r.key, u, d, j), 1), channel=np.where(_hash(r.key, u, d, j, 3) < PORTAL, "portal", "app"), _c=c, _d=d))
    fc, fd = np.nonzero(r.feed)
    f = pd.DataFrame(dict(customer_id=r.customers[fc], user_ref="FEED", started_at=at(fd, np.zeros(len(fd))), minutes=0.0, channel="feed", _c=fc, _d=fd))
    x = pd.concat([x, f], ignore_index=True)
    lag = r.lag[x._c, x._d]
    x["available_at"] = r.days.values[x._d] + lag.astype("timedelta64[D]") + np.timedelta64(86399, "s")          # end of the arrival day
    return x[lag >= 0].drop(columns=["_c", "_d"]).assign(data_origin="SYNTHETIC").sort_values(["customer_id", "started_at"], ignore_index=True)


def coverage_rows(r: Records) -> pd.DataFrame:
    n, D = r.lag.shape
    lag = r.lag.ravel()
    day = np.tile(r.days.values, n)
    return pd.DataFrame(dict(customer_id=np.repeat(r.customers, D), date=day, status=np.where(lag < 0, "missing", "received"),
                             available_at=np.where(lag < 0, np.datetime64("NaT"), day + np.maximum(lag, 0).astype("timedelta64[D]")), data_origin="SYNTHETIC"))


def from_dataset(name: str, world: str) -> Records:
    """Session records for an existing v4 dataset. Reads only; writes nothing."""
    d = config.SYNTH / name
    meta = json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8"))
    cust = pd.read_parquet(d / "public" / "customers.parquet", columns=["customer_id", "size_band", "sector_ar"])
    truth = pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet", columns=["customer_id", "role", "onset_at"])
    mo = pd.read_parquet(d / "public" / "monthly.parquet", columns=["customer_id", "month", "inflow_count", "outflow_count"])
    mo = mo.merge(pd.read_parquet(d / "public" / "data_coverage.parquet", columns=["customer_id", "month", "status"]), on=["customer_id", "month"], how="left")
    mo["txn_count"] = (mo.inflow_count + mo.outflow_count).where(mo.status == "received").astype(float)
    return simulate(cust, truth, mo, start=meta["start"], months=meta["months"], seed=meta["seed"], bank=meta["bank"], world=world)

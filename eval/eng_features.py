"""Digital engagement experiment: the session columns (docs/platform/07_Engagement_Experiment_Protocol.md section 5). SYNTHETIC DATA ONLY.
Built from the session records and their coverage alone. A customer-day counts only if it arrived before the assessment date.
A day that did not arrive is missing, never zero: totals are per received day, `ses_days_since_last` counts received days, and fewer than 14 received days in the last 28
leaves every column empty except `ses_weeks_received_12`.
"Normal" is the median of the 28-day windows, stepped weekly, that lie inside the 26 weeks before the last 28 days.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from eval.event_features import _ratio

SESSION = ("ses_logins_ratio", "ses_users_ratio", "ses_days_ratio", "ses_minutes_ratio", "ses_days_since_last", "ses_slope_12w", "ses_weeks_below",
           "ses_users_lost_n", "ses_top_user_share_chg", "ses_feed_share", "ses_weeks_received_12")
MONTHLY = ("mon_logins_ratio", "mon_users_ratio")                  # run B-monthly: totals only
LAST, NORMAL, MIN_DAYS, MIN_WEEK_DAYS, MIN_WINDOWS, MIN_WEEKS = 28, 182, 14, 4, 8, 8
SPAN = LAST + NORMAL
CAP = 20.0


def _by_customer(x: np.ndarray, first: np.ndarray) -> np.ndarray:
    return np.add.reduceat(x, first, axis=0)


def _div(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(b > 0, a / b, np.nan)


def _nanmedian(x: np.ndarray, least: int) -> np.ndarray:
    ok = np.isfinite(x).sum(axis=1) >= least
    out = np.full(len(x), np.nan)
    if ok.any():
        out[ok] = np.nanmedian(x[ok], axis=1)
    return out


def _one(r, first: np.ndarray, a: int) -> dict[str, np.ndarray]:
    """a: index of the assessment day. Only days before it that had arrived before it are used."""
    lo = a - SPAN
    lag = r.lag[:, lo:a]
    rec = (lag >= 0) & (np.arange(lo, a)[None, :] + lag < a)                      # customer x day: arrived in time
    ru = rec[r.user_customer]
    cnt = np.where(ru, r.counts[:, lo:a], 0).astype(np.float64)                   # user x day
    logins = _by_customer(cnt, first)
    minutes = _by_customer(np.where(ru, r.minutes[:, lo:a], 0.0), first)
    active_day = (logins > 0).astype(float)
    cum = lambda x: np.concatenate([np.zeros((len(x), 1)), np.cumsum(x, axis=1)], axis=1)
    c_rec, c_log, c_min, c_day, c_user = cum(rec), cum(logins), cum(minutes), cum(active_day), cum(cnt)
    win = lambda c, e, n=LAST: c[:, e] - c[:, e - n]                               # total over the n days ending before column e

    def users_active(e):
        return _by_customer((win(c_user, e) > 0).astype(float), first)

    def stats(e):                                                                 # per received day, scaled to 28 days
        n = win(c_rec, e)
        ok = n >= MIN_DAYS
        s = lambda v: np.where(ok, _div(v, n) * LAST, np.nan)
        return s(win(c_log, e)), np.where(ok, users_active(e), np.nan), s(win(c_day, e)), s(win(c_min, e))

    now = stats(SPAN)
    ends = [SPAN - LAST - 7 * k for k in range((NORMAL - LAST) // 7 + 1)]
    past = [stats(e) for e in ends]
    normal = [_nanmedian(np.stack([p[q] for p in past], axis=1), MIN_WINDOWS) for q in range(4)]
    ratio = [np.minimum(_div(x, y), CAP) for x, y in zip(now, normal)]

    weeks = [SPAN - 7 * k for k in range(12)]                                     # most recent first
    wn = np.stack([win(c_rec, e, 7) for e in weeks], axis=1)
    wl = np.where(wn >= MIN_WEEK_DAYS, _div(np.stack([win(c_log, e, 7) for e in weeks], axis=1), wn) * 7, np.nan)
    y, t = np.log1p(wl), -np.arange(12.0)
    ok = np.isfinite(y)
    k = ok.sum(axis=1)
    tm, ym = _div((ok * t).sum(1), k), _div(np.where(ok, y, 0).sum(1), k)
    td = np.where(ok, t - tm[:, None], 0)
    slope = np.where(k >= MIN_WEEKS, _div((td * np.where(ok, y - ym[:, None], 0)).sum(1), (td ** 2).sum(1)), np.nan)
    below = wl < 0.75 * normal[0][:, None] / 4
    run, alive = np.zeros(len(wl)), np.ones(len(wl), bool)
    for q in range(12):                                                           # a week not received is skipped, not counted
        seen = ok[:, q]
        alive &= ~seen | below[:, q]
        run += alive & seen
    run = np.where(np.isfinite(normal[0]), run, np.nan)

    had = active_day[:, ::-1] > 0                                                 # received days only: a gap is not inactivity
    seen_after = np.cumsum(rec[:, ::-1], axis=1)[np.arange(len(had)), had.argmax(1)]
    since = np.where(had.any(1), np.minimum(seen_after, 90), 90).astype(float)
    u_now, u_before = win(c_user, SPAN), win(c_user, SPAN - LAST, NORMAL)
    lost = _by_customer(((u_now == 0) & (u_before > 0)).astype(float), first)
    top = lambda u: _div(np.maximum.reduceat(u, first), np.add.reduceat(u, first))
    fd = (r.feed[:, lo:a] * rec)[:, -LAST:].sum(1).astype(float)
    out = dict(zip(SESSION, (*ratio, since, slope, run, lost, top(u_now) - top(u_before), _div(fd, fd + win(c_log, SPAN)))))
    enough = win(c_rec, SPAN) >= MIN_DAYS
    out = {c: np.where(enough, v, np.nan) for c, v in out.items()}
    out["ses_weeks_received_12"] = (wn >= MIN_WEEK_DAYS).sum(1).astype(float)
    out["usual_users"] = normal[1]                                                # reporting only, not a model column
    return out


def columns(r, dates) -> pd.DataFrame:
    """One row per customer and assessment date A. A date with less than 30 weeks of history gives empty columns."""
    first = np.flatnonzero(np.r_[True, np.diff(r.user_customer) > 0])
    out = []
    for A in dates:
        a = (pd.Timestamp(A) - r.days[0]).days
        x = _one(r, first, a) if SPAN <= a <= len(r.days) else {c: np.full(len(r.customers), np.nan) for c in (*SESSION, "usual_users")}
        out.append(pd.DataFrame(dict(customer_id=r.customers, A=pd.Timestamp(A), **x)))
    return pd.concat(out, ignore_index=True)


def monthly_columns(r) -> pd.DataFrame:
    """Run B-monthly: monthly logins and active users counted from the same records, as the bank's monthly table would give
    them, turned into the ratios the banking table already uses for logins and users (eval/event_features._ratio)."""
    first = np.flatnonzero(np.r_[True, np.diff(r.user_customer) > 0])
    months = pd.date_range(r.days[0], r.days[-1], freq="MS", name="month")
    log, use = {}, {}
    for m in months:
        s, a = (m - r.days[0]).days, (m + pd.offsets.MonthBegin(1) - r.days[0]).days
        lag = r.lag[:, s:a]
        rec = (lag >= 0) & (np.arange(s, a)[None, :] + lag < a)
        cnt = np.where(rec[r.user_customer], r.counts[:, s:a], 0).sum(1).astype(float)
        n = rec.sum(1)
        log[m] = np.where(n >= MIN_DAYS, _div(_by_customer(cnt, first), n) * (a - s), np.nan)
        use[m] = np.where(n >= MIN_DAYS, _by_customer((cnt > 0).astype(float), first), np.nan)
    w = [pd.DataFrame(x, index=pd.Index(r.customers, name="customer_id")).rename_axis(columns="month") for x in (log, use)]
    q = [_ratio(x).stack(future_stack=True).rename(c) for x, c in zip(w, MONTHLY)]
    return pd.concat(q, axis=1).reset_index()

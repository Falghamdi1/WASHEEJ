"""Saudi calendar features (Umm al-Qura Hijri via `hijridate`, plus Gregorian).

Definitions are copied from code/analysis/hijri_test.py so results stay comparable:
  ram     share of the week's 7 days in Ramadan (Hijri month 9)
  last10  share of days in Ramadan with Hijri day >= 20
  fitr    share of days in Shawwal 1-5
  adha    share of days in Dhu al-Hijjah 8-13
  sal     1 if any day of the week is the 27th of the Gregorian month  [ASSUMPTION: salary day = 27th]
  sal_next  `sal` of the previous week (computed from the date, so it does not depend on row order)
  s1..s3, c1..c3  annual Fourier terms on day-of-year + 3 (mid-week)
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from hijridate import Gregorian

GREG_FEATURES = ["s1", "c1", "s2", "c2", "s3", "c3", "sal", "sal_next"]
HIJRI_FEATURES = ["ram", "last10", "fitr", "adha"]
EVENT_NAMES = {"ram": "ramadan", "last10": "ramadan_last10", "fitr": "eid_al_fitr", "adha": "eid_al_adha_hajj"}


@lru_cache(maxsize=None)
def _hijri(y: int, m: int, d: int) -> tuple[int, int]:
    h = Gregorian(y, m, d).to_hijri()
    return h.month, h.day


def _week_hijri(start: pd.Timestamp) -> tuple[float, float, float, float, int]:
    ram = last10 = fitr = adha = 0
    sal = 0
    for i in range(7):
        dt = start + pd.Timedelta(days=i)
        hm, hd = _hijri(dt.year, dt.month, dt.day)
        if hm == 9:
            ram += 1
            if hd >= 20:
                last10 += 1
        if hm == 10 and hd <= 5:
            fitr += 1
        if hm == 12 and 8 <= hd <= 13:
            adha += 1
        if dt.day == 27:
            sal = 1
    return ram / 7, last10 / 7, fitr / 7, adha / 7, sal


@lru_cache(maxsize=4096)
def _week_row(start: pd.Timestamp) -> tuple:
    ram, last10, fitr, adha, sal = _week_hijri(start)
    sal_next = _week_hijri(start - pd.Timedelta(days=7))[4]
    doy = start.day_of_year + 3
    four = []
    for k in (1, 2, 3):
        four += [np.sin(2 * np.pi * k * doy / 365.25), np.cos(2 * np.pi * k * doy / 365.25)]
    return (ram, last10, fitr, adha, sal, sal_next, *four)


def weekly_features(week_starts) -> pd.DataFrame:
    """Calendar features for each week start (index = week start)."""
    ws = pd.DatetimeIndex(pd.to_datetime(week_starts))
    rows = [_week_row(pd.Timestamp(w)) for w in ws]
    cols = ["ram", "last10", "fitr", "adha", "sal", "sal_next", "s1", "c1", "s2", "c2", "s3", "c3"]
    df = pd.DataFrame(rows, index=ws, columns=cols)
    df["event"] = ((df.ram > 0) | (df.fitr > 0) | (df.adha > 0)).astype(int)
    return df


def events_in_window(start, end) -> list[str]:
    """Names of Hijri events overlapping [start, end] (inclusive)."""
    found = set()
    for d in pd.date_range(start, end, freq="D"):
        hm, hd = _hijri(d.year, d.month, d.day)
        if hm == 9:
            found.add("ramadan")
        if hm == 10 and hd <= 5:
            found.add("eid_al_fitr")
        if hm == 12 and 8 <= hd <= 13:
            found.add("eid_al_adha_hajj")
    return sorted(found)

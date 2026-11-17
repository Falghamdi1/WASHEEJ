"""Empirical sector seasonal indices for the simulator, derived from REAL SAMA weekly POS data.

Why empirical (not a parametric calendar model): the detector uses a parametric Hijri/Gregorian
regression. If the simulator used the same functional form, the benchmark would only prove the
detector can recover its own assumptions. Here each simulated week takes the *observed* detrended
ratio of the matching real week (including real Ramadan/Eid timing, idiosyncratic weeks, and
noise), so the detector meets seasonal shapes it did not generate.

Index for real week t: value_t / centred 53-week rolling median of value.
Sectors without real data use the national total index damped toward 1 (an explicit assumption).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from washeej import config

# sector -> (source column in pos_selected_sectors_weekly.csv, damping factor applied to (idx - 1))
SECTOR_SOURCES: dict[str, tuple[str, float]] = {
    "restaurants_cafes": ("Restaurants & Café", 1.0),       # real sector series
    "hotels": ("Hotels", 1.0),                              # real sector series
    "clothing_retail": ("Clothing and Footwear", 1.0),      # real sector series
    "fuel_stations": ("Gas Stations", 1.0),                 # real sector series
    "building_materials": ("Total", 0.5),                   # ASSUMPTION: national shape, half amplitude
    "logistics": ("Total", 0.4),                            # ASSUMPTION: national shape, 0.4 amplitude
    "healthcare_clinics": ("Total", 0.25),                  # ASSUMPTION: national shape, 0.25 amplitude
}
REAL_SECTORS = {"restaurants_cafes", "hotels", "clothing_retail", "fuel_stations"}

# Day-of-week multipliers (Python weekday: Mon=0 ... Sun=6; Saudi weekend Fri-Sat). ASSUMPTIONS.
_DOW_RETAIL = np.array([0.95, 0.95, 1.0, 1.15, 1.10, 1.05, 0.90])
_DOW_B2B = np.array([1.30, 1.30, 1.30, 1.30, 0.15, 0.35, 1.30])
DOW = {s: (_DOW_RETAIL if s in REAL_SECTORS else _DOW_B2B) / (_DOW_RETAIL if s in REAL_SECTORS else _DOW_B2B).mean()
       for s in SECTOR_SOURCES}


def weekly_indices() -> pd.DataFrame:
    """Return a frame indexed by real week start with one detrended index column per sector."""
    raw = pd.read_csv(config.POS_SECTORS_CSV, parse_dates=["d"], encoding="utf-8")
    raw = raw.sort_values("d").set_index("d")
    out = {}
    for sector, (col, damp) in SECTOR_SOURCES.items():
        v = raw[col].astype(float)
        trend = v.rolling(53, center=True, min_periods=27).median()
        idx = v / trend
        out[sector] = 1.0 + damp * (idx - 1.0)
    return pd.DataFrame(out)


def daily_index(dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Map each calendar day to the index of the real week containing it (week start <= day)."""
    w = weekly_indices().reset_index().rename(columns={"d": "week_start"})
    days = pd.DataFrame({"date": dates})
    m = pd.merge_asof(days.sort_values("date"), w.sort_values("week_start"),
                      left_on="date", right_on="week_start", direction="backward")
    return m.set_index("date").drop(columns=["week_start"])

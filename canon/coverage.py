"""Coverage states per source and period (Program Phase 6 prototype; Architecture Review section 2.3). SYNTHETIC DATA ONLY.

  received      delivered, with rows
  genuine_zero  delivered, explicitly empty (no activity)
  late          expected, not yet arrived, still within tolerance
  missing       expected, not arrived, past tolerance
  unavailable   this bank does not provide the source
  not_due       the period's delivery is not due yet
Absence of rows is never read as zero activity unless the bank delivered an explicit empty batch.
"""
from __future__ import annotations

import pandas as pd


def states(schedule: pd.DataFrame, received: pd.DataFrame, available: set[str], as_of: pd.Timestamp,
           tolerance_days: int = 5) -> pd.DataFrame:
    """schedule: source, period, due_at.  received: source, period, rows."""
    got = received.set_index(["source", "period"]).rows
    out = []
    for r in schedule.itertuples():
        if r.source not in available:
            s = "unavailable"
        elif (r.source, r.period) in got.index:
            s = "received" if got[(r.source, r.period)] > 0 else "genuine_zero"
        elif as_of < r.due_at:
            s = "not_due"
        elif as_of <= r.due_at + pd.Timedelta(days=tolerance_days):
            s = "late"
        else:
            s = "missing"
        out.append(dict(source=r.source, period=r.period, state=s))
    return pd.DataFrame(out)

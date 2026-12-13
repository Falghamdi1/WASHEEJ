"""The processing timeline, day by day (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends

from washeej.api.core import SIM, ok
from washeej.ops.access import Viewer, viewer

router = APIRouter()


@router.get("/api/timeline/days")
def timeline_days(view: Viewer = Depends(viewer)):
    e = SIM.engine
    df = pd.DataFrame([dict(d=ev.sim_date, t=ev.type) for ev in e.events if view.event(ev)])
    if df.empty:
        return ok(dict(days=[]))
    g = df.groupby("d").t.agg(lambda s: dict(events=len(s), interactions=int((s == "record.interaction").sum()),
                                             snapshot=bool((s == "record.snapshot").any()),
                                             cases=int(s.isin(["case.created"]).sum()), suppressed=int((s == "case.suppressed").sum())))
    return ok(dict(days=[dict(date=k, **v) for k, v in g.items()]))


@router.get("/api/timeline/{day}")
def timeline_day(day: str, view: Viewer = Depends(viewer)):
    e = SIM.engine
    evs = [ev.to_json() for ev in e.events if ev.sim_date == day and view.event(ev)]
    d = pd.Timestamp(day)
    snap = None
    if d.day == e.snapshot_day and e.ctx is not None:
        m = d.to_period("M").to_timestamp() - pd.DateOffset(months=1)
        if d <= e.today and m >= e.source["monthly"].month.min():
            visible = e.ctx.monthly[e.ctx.monthly.customer_id.map(view.customer).astype(bool)]
            cur = visible[visible.month == m]
            prev = visible[visible.month == m - pd.DateOffset(months=1)]
            cols = ["inflow_amount", "payroll_amount", "pos_volume", "ecom_volume", "avg_balance", "own_transfer_out_other_banks"]
            tot = lambda f: {c: float(f[c].sum()) for c in cols}
            snap = dict(month=str(m.date()), rows=int(len(cur)), totals=tot(cur), previous_totals=tot(prev) if len(prev) else None,
                        note="Monthly aggregates for the month before this processing day. The dataset holds no daily financial records.")
    return ok(dict(day=day, processed=d < e.today, events=evs, snapshot=snap))

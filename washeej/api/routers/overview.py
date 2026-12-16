"""The portfolio overview (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends

from washeej.api.core import LEVEL_RANK, SIM, _decided, _snapshot, _visible_rows, ok
from washeej.context import PRIMARY
from washeej.live.engine import SIM_LABEL
from washeej.ops.access import Viewer, viewer

router = APIRouter()


@router.get("/api/overview")
def overview(view: Viewer = Depends(viewer)):
    e = SIM.engine
    rows = _visible_rows(view)
    df = pd.DataFrame(rows)
    ctx = e.ctx
    out = dict(today=str(e.today.date()), label=SIM_LABEL, stats=_snapshot(view)["stats"], customers=0, cases=len(rows))
    if ctx is None:
        return ok(out)
    mine = ctx.customers.customer_id[ctx.customers.customer_id.map(view.customer)]
    out["customers"] = int(len(mine))
    if len(df):
        df["month"] = pd.to_datetime(df.data_month).dt.to_period("M").astype(str)
        out["by_concern"] = df.concern.value_counts().to_dict()
        out["trend"] = df.groupby(["month", "concern"]).size().unstack(fill_value=0).reset_index().to_dict("records")
        # latest concern per customer -> current portfolio distribution
        latest = df.sort_values("data_month").groupby("customer_id").tail(1)
        out["customer_concern"] = latest.concern.value_counts().to_dict()
        sec = latest.pivot_table(index="sector", columns="concern", values="case_id", aggfunc="count", fill_value=0)
        out["sector_concern"] = sec.reset_index().to_dict("records")
        decided = _decided()
        attn = df[df.concern.isin(["high_priority", "early_warning"]) & ~df.case_id.isin(decided)]
        out["attention_total"] = int(len(attn))    # the footer counts from this list (Stage 5 slice a: was "Top 5 of 4")
        attn = attn.assign(rank=attn.concern.map(LEVEL_RANK)).sort_values(["rank", "priority_sar"], ascending=False).head(8)
        out["attention"] = attn.drop(columns=["rank"]).to_dict("records")
        out["explanations"] = df.primary_explanation.value_counts().to_dict()
    # portfolio activity: money in through the bank, all customers, by delivered month (with expected)
    p = ctx.preds[PRIMARY]
    p = p[p.customer_id.isin(set(mine))]
    inf = p[p.measure == "inflow_amount"].groupby("week_start")[["value_sar", "expected_sar"]].sum(min_count=1).reset_index()
    out["activity"] = [dict(month=str(r.week_start.date()), actual=r.value_sar, expected=r.expected_sar) for r in inf.itertuples()]
    out["unmonitored_customers"] = int(len(set(mine) - set(ctx.monthly.customer_id)))
    out["recent_events"] = [ev.to_json() for ev in [x for x in e.events if view.event(x)][-12:]][::-1]
    return ok(out)

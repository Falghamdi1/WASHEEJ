"""Customer list and customer profile (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, Request
from washeej.api.refusal import refuse

from washeej.api.core import LEVEL_RANK, SIM, _series, _visible_rows, ok
from washeej.api.paging import Limit, Offset, page
from washeej.context import PRIMARY
from washeej.live.engine import SIM_LABEL
from washeej.ops.access import Viewer, customer_or_404, viewer

CORE = ["inflow_amount", "payroll_amount", "card_sales", "avg_balance", "digital_logins"]

router = APIRouter()


@router.get("/api/customers")
def customers(q: str | None = None, sector: str | None = None, rm: str | None = None, limit: int | None = Limit,
              offset: int | None = Offset, view: Viewer = Depends(viewer)):
    e = SIM.engine
    ctx = e.ctx
    if ctx is None:
        return ok(page(dict(customers=[]), "customers", limit, offset))
    rows = pd.DataFrame(_visible_rows(view))
    latest = rows.sort_values("data_month").groupby("customer_id").tail(1).set_index("customer_id") if len(rows) else pd.DataFrame()
    n_open = rows[rows.status == "open"].groupby("customer_id").size() if len(rows) else pd.Series(dtype=int)
    out = []
    for r in ctx.customers.itertuples():
        if not view.customer(r.customer_id) or sector and r.sector != sector or rm and r.rm_id != rm:
            continue
        if q and q.lower() not in r.customer_id.lower() and q not in str(r.company_name):
            continue
        lt = latest.loc[r.customer_id] if len(latest) and r.customer_id in latest.index else None
        out.append(dict(customer_id=r.customer_id, company_name=r.company_name, sector=r.sector, size_band=r.size_band, rm_id=r.rm_id,
                        products=sorted(e.ctx.products_asof(r.customer_id, e.today)) if e.ctx is not None else [],
                        latest_concern=None if lt is None else lt.concern, latest_case=None if lt is None else lt.case_id,
                        open_cases=int(n_open.get(r.customer_id, 0))))
    out.sort(key=lambda r: (-LEVEL_RANK.get(r["latest_concern"] or "normal", 0), r["customer_id"]))
    return ok(page(dict(customers=out), "customers", limit, offset))


@router.get("/api/customers/{cid}")
def customer_detail(cid: str, request: Request, view: Viewer = Depends(viewer)):
    customer_or_404(request, view, cid)
    e = SIM.engine
    ctx = e.ctx
    if ctx is None or cid not in set(ctx.customers.customer_id):
        raise refuse(404, "customer_not_delivered")
    last = e._last_delivered_month()
    cust = ctx.customer(cid)
    held = ctx.products_asof(cid, e.today)
    prod = ctx.products[ctx.products.customer_id == cid]
    rows = [r for r in _visible_rows(view) if r["customer_id"] == cid]
    m = ctx.upto(cid, last).copy()
    m["card_sales"] = m.pos_volume + m.ecom_volume
    raw_cols = ["inflow_amount", "outflow_amount", "own_transfer_out_other_banks", "payroll_employees", "card_sales", "avg_balance",
                "loan_outstanding", "dpd_days", "digital_logins", "active_users", "failed_txn_count"]
    ints = ctx.events_upto(cid, e.today, days=10_000)
    return ok(dict(
        label=SIM_LABEL, today=str(e.today.date()), last_delivered_month=None if last is None else str(last.date()),
        customer=dict(customer_id=cid, company_name=cust.company_name, sector=cust.sector, size_band=cust.size_band, rm_id=cust.rm_id,
                      employees=cust.employees_count, revenue_band=cust.revenue_band, service_model=cust.service_model,
                      onboard_date=str(cust.onboard_date), stc_group_customer=bool(cust.stc_group_customer),
                      other_banks_count=cust.other_banks_count),
        products=[dict(product_code=r.product_code, product_ar=r.product_code_ar, open_date=str(r.open_date.date()),
                       closed=None if pd.isna(r.close_date) or r.close_date > e.today else str(r.close_date.date()),
                       active=r.product_code in held) for r in prod.itertuples()],
        series={msr: _series(ctx, cid, msr, last) for msr in CORE if not ctx.preds[PRIMARY][(ctx.preds[PRIMARY].customer_id == cid)
                                                                                           & (ctx.preds[PRIMARY].measure == msr)].empty},
        monthly=[{**{"month": str(r["month"].date())}, **{c: r[c] for c in raw_cols}} for r in m.to_dict("records")],
        cases=rows,
        interactions=[dict(event_id=r.event_id, date=str(r.event_date.date()), type=r.event_type, channel=r.channel, text_ar=r.text_ar,
                           intent=r.intent, sentiment=r.sentiment, other_bank_reference=bool(r.other_bank_reference), status=r.status)
                      for r in ints.sort_values("event_date", ascending=False).itertuples()]))

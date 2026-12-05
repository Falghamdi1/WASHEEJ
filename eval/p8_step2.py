"""Program Phase 8a step 2: evidence items and public measures of every development unit case. SYNTHETIC DATA ONLY.

  python -m eval.p8_step2 dump      # development only; hidden labels pick the alerts, features come from public data

Needs the switch-off case table (python -m eval.p8_agent cases --split dev). Changes nothing under washeej/.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

from eval import p8_agent as P

OUT = P.OUT
EVENT_TYPES = ("inquiry", "meeting", "complaint", "price_negotiation", "long_statement_request", "contract_award",
               "credit_inquiry_other_bank", "service_outage", "competitor_offer_mentioned", "management_change",
               "user_removed", "clearance_letter_request", "signatory_change")
INTENTS = ("exit_signal", "external_offer", "price_negotiation", "service_failure", "complaint", "distress",
           "seasonal_explanation", "expansion_positive", "management_change")


def features(ctx, alert) -> dict:
    """Public measures as of the alert's month. W = last 3 months, BASE = the 6 before, as in the team tools."""
    from washeej.team.tools import _avg, _chg, _months
    cid = alert.customer_id
    end, w, base, ly = _months(alert)
    m = ctx.upto(cid, end).assign(operating_out=lambda d: (d.outflow_amount - d.own_transfer_out_other_banks).clip(lower=0))
    last6 = pd.date_range(end - pd.DateOffset(months=5), end, freq="MS")
    last12 = pd.date_range(end - pd.DateOffset(months=11), end, freq="MS")
    long_base = pd.date_range(end - pd.DateOffset(months=14), end - pd.DateOffset(months=3), freq="MS")
    f: dict = {}
    for col in ("inflow_amount", "inflow_count", "outflow_amount", "operating_out", "outflow_count", "avg_balance", "eom_balance",
                "payroll_amount", "payroll_employees", "pos_volume", "ecom_volume", "active_pos_terminals", "loan_outstanding",
                "utilization", "digital_logins", "active_users", "failed_txn_count", "bank_revenue", "active_products"):
        a = _avg(m, col, w)
        f[f"chg_{col}"] = _chg(a, _avg(m, col, base))
        f[f"chg12_{col}"] = _chg(a, _avg(m, col, long_base))
        f[f"yoy_{col}"] = _chg(a, _avg(m, col, ly))
        f[f"last_{col}"] = _chg(_avg(m, col, w[-1:]), _avg(m, col, base))
    for name, months in (("w", w), ("6", last6), ("12", last12)):
        s = m[m.month.isin(months)]
        f[f"dpd_max_{name}"] = float(s.dpd_days.max()) if len(s) else np.nan
        f[f"dpd_months_{name}"] = int((s.dpd_days > 0).sum())
        f[f"util_max_{name}"] = float(s.utilization.max()) if len(s) else np.nan
    u_w, u_b = _avg(m, "utilization", w), _avg(m, "utilization", base)
    f["util_now"], f["util_rise"] = u_w, None if u_w is None or u_b is None else u_w - u_b
    u_l = _avg(m, "utilization", long_base)
    f["util_rise12"] = None if u_w is None or u_l is None else u_w - u_l
    own_w, own_b, in_b = _avg(m, "own_transfer_out_other_banks", w), _avg(m, "own_transfer_out_other_banks", long_base), _avg(m, "inflow_amount", long_base)
    f["own_ratio"] = None if own_w is None or not own_b else own_w / own_b
    f["own_share"] = None if own_w is None or not in_b else own_w / in_b
    f["own_increase_share"] = None if own_w is None or own_b is None or not in_b else (own_w - own_b) / in_b
    in_w, out_w, bal_w = _avg(m, "inflow_amount", w), _avg(m, "outflow_amount", w), _avg(m, "avg_balance", w)
    f["out_over_in"] = None if not in_w or out_w is None else out_w / in_w
    f["balance_over_in"] = None if not in_w or bal_w is None else bal_w / in_w
    op = _avg(m, "operating_out", w)
    f["opout_over_in"] = None if not in_w or op is None else op / in_w
    pa, pe = _avg(m, "payroll_amount", w), _avg(m, "payroll_employees", w)
    pab, peb = _avg(m, "payroll_amount", base), _avg(m, "payroll_employees", base)
    f["chg_pay_per_head"] = _chg(None if not pe else pa / pe, None if not peb else pab / peb)
    emp = ctx.customer(cid).employees_count
    f["pay_cover"] = None if not emp or pe is None else pe / emp
    f["payroll_stopped"] = int(bool(pab) and not pa)
    lo_w, lo_b = _avg(m, "loan_outstanding", w[-1:]), _avg(m, "loan_outstanding", long_base)
    f["loan_left"] = None if not lo_b or lo_w is None else lo_w / lo_b
    pr = ctx.products[ctx.products.customer_id == cid]
    stop = end + pd.offsets.MonthEnd(0)
    for months in (6, 12):
        lo = end - pd.DateOffset(months=months)
        closed = pr[pr.close_date.notna() & (pr.close_date <= stop) & (pr.close_date > lo)]
        opened = pr[(pr.open_date <= stop) & (pr.open_date > lo)]
        f[f"closed_{months}"], f[f"opened_{months}"] = len(closed), len(opened)
        for code in ("PAYROLL", "POS", "ECOM", "WCF", "ASSET_FIN", "BULK_PAY", "CARD"):
            f[f"closed_{months}_{code}"] = int((closed.product_code == code).sum())
            f[f"opened_{months}_{code}"] = int((opened.product_code == code).sum())
    for days in (120, 365):
        e = ctx.events_upto(cid, alert.as_of, days=days)
        f[f"events_{days}"] = len(e)
        for t in EVENT_TYPES:
            f[f"type_{t}_{days}"] = int((e.event_type == t).sum()) if len(e) else 0
        for i in INTENTS:
            f[f"intent_{i}_{days}"] = int((e.intent == i).sum()) if len(e) else 0
        f[f"renewal_ref_{days}"] = int(e.renewal_reference.fillna(False).astype(bool).sum()) if len(e) else 0
        f[f"other_bank_ref_{days}"] = int(e.other_bank_reference.fillna(False).astype(bool).sum()) if len(e) else 0
    return f


def dump_one(name: str, wanted: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    from washeej.diagnose import diagnose
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(name)
    ids = set(wanted.alert_id)
    alerts, items = [], []
    for a in ctx.alerts:
        if a.alert_id not in ids:
            continue
        ev = run_all(ctx, a)
        dx = diagnose(a, ev)
        row = dict(dataset=name, alert_id=a.alert_id, trigger=a.trigger_measure, verdict_again=dx.verdict.value, scope_again=dx.scope,
                   margin=dx.margin, **{f"score_{h.name}": h.score for h in dx.hypotheses}, **features(ctx, a))
        alerts.append(row)
        items += [dict(dataset=name, alert_id=a.alert_id, tool=e.tool, hypothesis=e.hypothesis, direction=e.direction,
                       strength=e.strength, available=e.available, values=json.dumps(e.values, default=str)) for e in ev]
    return alerts, items


def main() -> None:
    assert os.environ.get("WASHEEJ_AGENT_P8") is None
    names = P.NAMES["dev"]
    units = P.units(pd.read_parquet(P.cases_path("dev", "off")), names)
    units["dataset"] = units.customer_id.str.split(":").str[0]
    alerts, items = [], []
    for n in names:                                   # one dataset in memory at a time
        a, i = dump_one(n, units[units.dataset == n])
        alerts += a
        items += i
        print(n, len(a), "alerts", flush=True)
    al = pd.DataFrame(alerts)
    joined = units.merge(al, on=["dataset", "alert_id"], validate="m:1")
    assert len(joined) == len(units) and (joined.verdict == joined.verdict_again).all() and (joined.scope == joined.scope_again).all()
    joined.to_parquet(OUT / "p8_step2_units.parquet")
    pd.DataFrame(items).to_parquet(OUT / "p8_step2_items.parquet")
    print("units", len(joined), "items", len(items))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

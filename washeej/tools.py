"""Deterministic evidence tools. Each takes (context, alert) and returns EvidenceItems.

Every number an investigation report may state comes from an item's `values`; the item's `text`
is built from those same values. Strength (0-1) is how strongly the item supports or contradicts a
hypothesis. The mappings from magnitude to strength are documented WASHEEJ assumptions, set on the
SYNTHETIC dev set; they are not learnt from bank outcomes.

Windows: W = the alert window (8 weeks). LY = the same dates 52 weeks earlier. Growth-adjusted
expectations scale LY by the customer's trailing 52-week growth for that flow.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from washeej.context import PRIMARY, SECONDARY, DataContext
from washeej.schemas import Alert, EvidenceItem
from washeej.taxonomy import OUR_BANK

OPERATING_OUT = ("supplier_payment", "government_payment")
COLLECTIONS = ("pos_settlement", "ecom_settlement", "transfer_collection")


def _clip(x, lo=0.0, hi=1.0):
    return float(min(max(x, lo), hi))


def _r(x, nd=1):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


class _Ev:
    def __init__(self, tool: str, alert: Alert):
        self.tool, self.alert, self.items = tool, alert, []

    def add(self, hypothesis, direction, strength, values, text, available=True):
        if direction != "neutral" and strength < 0.05 and available:
            return
        self.items.append(EvidenceItem(evidence_id=f"{self.tool[:3].upper()}-{len(self.items) + 1}", tool=self.tool,
                                       hypothesis=hypothesis, direction=direction, strength=round(_clip(strength), 2),
                                       values=values, text=text, available=available))


def _windows(alert: Alert):
    ws, we = pd.Timestamp(alert.window.start), pd.Timestamp(alert.window.end)
    return ws, we, ws - pd.Timedelta(weeks=52), we - pd.Timedelta(weeks=52)


def _sum(tx, flows, a, b, extra=None):
    m = tx.flow_type.isin(flows) & (tx.value_date >= a) & (tx.value_date <= b)
    if extra is not None:
        m &= extra
    return float(tx.loc[m, "amount_sar"].sum())


def _yoy_expected(tx, flows, ws, we, extra=None):
    """Expected SAR in [ws, we] = same window last year x trailing 52-week growth. None if <2y history."""
    ly = _sum(tx, flows, ws - pd.Timedelta(weeks=52), we - pd.Timedelta(weeks=52), extra)
    a = _sum(tx, flows, ws - pd.Timedelta(weeks=52), ws - pd.Timedelta(days=1), extra)
    b = _sum(tx, flows, ws - pd.Timedelta(weeks=104), ws - pd.Timedelta(weeks=52) - pd.Timedelta(days=1), extra)
    if ly <= 0 or b <= 0:
        return None
    return ly * _clip(a / b, 0.5, 2.0)


def _measure(alert: Alert) -> str:
    """Panel measure the alert is about (dormancy alerts fall back to total collections)."""
    m = alert.trigger_measure
    return m if m in ("collections_total", "pos_collections", "transfer_collections") else "collections_total"


_MNAME = {"collections_total": "Collections", "pos_collections": "POS settlements", "transfer_collections": "Transfer collections"}


def _hist_logratio_sd(tx, flows, ws, n_weeks=8) -> float:
    """Typical log error of the growth-adjusted same-window-last-year expectation for these flows,
    from past 8-week windows (robust SD). Fallback 0.3 when history is short."""
    r = []
    for k in range(n_weeks, 52, 4):
        a = ws - pd.Timedelta(weeks=k + n_weeks)
        b = a + pd.Timedelta(weeks=n_weeks) - pd.Timedelta(days=1)
        exp = _yoy_expected(tx, flows, a, b)
        act = _sum(tx, flows, a, b)
        if exp and act > 0:
            r.append(np.log(act / exp))
    if len(r) < 6:
        return 0.3
    r = np.array(r)
    return float(max(1.4826 * np.median(np.abs(r - np.median(r))), 0.05))


def _window_change(pred: pd.DataFrame, cid: str, measure: str, ws, we):
    s = pred[(pred.customer_id == cid) & (pred.measure == measure) & (pred.week_start >= ws) & (pred.week_start <= we)]
    if s.empty or s.expected_sar.sum() <= 0:
        return None, None, None
    act, exp = float(s.value_sar.sum()), float(s.expected_sar.sum())
    return act, exp, (act / exp - 1) * 100


# ---------------------------------------------------------------------------------------------
def baseline_calendar_check(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("baseline_calendar_check", alert)
    ws, we, *_ = _windows(alert)
    cid = alert.customer_id
    meas = _measure(alert)
    name = _MNAME[meas]
    act, exp, ch = _window_change(ctx.preds[PRIMARY], cid, meas, ws, we)
    _, exp52, ch52 = _window_change(ctx.preds[SECONDARY], cid, meas, ws, we)
    events = ", ".join(alert.calendar_overlap) or "none"
    if ch is None:
        ev.add("seasonal", "neutral", 0, {"history_weeks": alert.history_weeks},
               "No calendar-aware expected range is available for collections (insufficient history).", available=False)
        return ev.items
    v = {"measure": meas, "actual_sar": _r(act, 0), "expected_sar": _r(exp, 0), "change_vs_calendar_expected_pct": _r(ch),
         "change_vs_same_week_last_year_pct": _r(ch52), "hijri_events_in_window": events}
    if ch > -10 and alert.trigger_measure.startswith("product_dormancy"):
        ev.add("none", "neutral", 0, v, f"{name} are {_r(ch)}% against the calendar-aware expected range: no drop to explain.")
        return ev.items
    if ch > -10:
        s = 0.8 if alert.calendar_overlap else 0.6
        ev.add("seasonal", "for", s, v, f"{name} are {_r(ch)}% against the calendar-aware expected range "
               f"(Hijri events in window: {events}); the calendar explains the movement.")
    else:
        ev.add("seasonal", "against", _clip((-ch - 10) / 30) * 0.9, v,
               f"{name} are {_r(ch)}% against the calendar-aware expectation, which already allows for "
               f"Hijri events in the window ({events}).")
    if ch52 is not None and ch52 <= -15 and ch > -10 and alert.calendar_overlap:
        ev.add("seasonal", "for", 0.3, {"change_vs_same_week_last_year_pct": _r(ch52), "change_vs_calendar_expected_pct": _r(ch)},
               f"Against the same weeks last year {name.lower()} are {_r(ch52)}%, but the Hijri calendar moved; "
               f"after calendar adjustment the change is {_r(ch)}%.")
    return ev.items


def inflow_outflow_compare(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("inflow_outflow_compare", alert)
    ws, we, *_ = _windows(alert)
    tx = ctx.cust_txns(alert.customer_id)
    _, _, ch_in = _window_change(ctx.preds[PRIMARY], alert.customer_id, "collections_total", ws, we)
    out_act = _sum(tx, OPERATING_OUT, ws, we)
    out_exp = _yoy_expected(tx, OPERATING_OUT, ws, we)
    if ch_in is None or out_exp is None or out_exp <= 0:
        ev.add("contraction", "neutral", 0, {}, "Money-out comparison unavailable (needs two years of history).", available=False)
        return ev.items
    ch_out = (out_act / out_exp - 1) * 100
    sd = _hist_logratio_sd(tx, OPERATING_OUT, ws)
    li, lo = np.log1p(ch_in / 100), np.log(max(out_act, 1.0) / out_exp)
    # Gaussian log-likelihood ratio: does money out look like "fell with money in" (contraction) or
    # "unchanged" (activity moving away)? Customer-specific noise `sd` keeps lumpy outflows from
    # counting as strong evidence.
    llr = ((lo - 0.0) ** 2 - (lo - li) ** 2) / (2 * sd ** 2)
    v = {"money_in_change_pct": _r(ch_in), "money_out_change_pct": _r(ch_out),
         "money_out_actual_sar": _r(out_act, 0), "money_out_expected_sar": _r(out_exp, 0),
         "money_out_typical_variation_pct": _r((np.exp(sd) - 1) * 100), "log_likelihood_ratio": _r(llr, 2)}
    if ch_in < -5:
        sup = _clip(abs(llr) / 4) * 0.8
        if llr > 0:
            ev.add("contraction", "for", sup, v, f"Money in changed {_r(ch_in)}% and operating payments changed {_r(ch_out)}% "
                   f"(typical variation {_r((np.exp(sd) - 1) * 100)}%): payments follow collections down, as when the business shrinks.")
            ev.add("deterioration", "against", sup * 0.6, v, f"Operating payments fell too ({_r(ch_out)}%), which does not "
                   "fit activity moving away from this bank while the business continues.")
        else:
            ev.add("deterioration", "for", sup, v, f"Money in changed {_r(ch_in)}% while operating payments changed {_r(ch_out)}% "
                   f"(typical variation {_r((np.exp(sd) - 1) * 100)}%): the business keeps paying through this bank while collections fall.")
            ev.add("contraction", "against", sup * 0.6, v, f"Operating payments held up ({_r(ch_out)}%), which does not fit "
                   "a shrinking business.")
    # payroll runs: amount change while runs continue
    pay_act = _sum(tx, ("payroll_run",), ws, we)
    pay_exp = _yoy_expected(tx, ("payroll_run",), ws, we)
    if pay_exp and pay_act > 0:
        pch = (pay_act / pay_exp - 1) * 100
        pv = {"payroll_change_pct": _r(pch), "payroll_actual_sar": _r(pay_act, 0)}
        if pch <= -10:
            ev.add("contraction", "for", _clip(-pch / 30) * 0.5, pv, f"Payroll continues through this bank but is {_r(pch)}% "
                   "below its expected level (fewer or lower-paid staff).")
        elif pch > -5:
            ev.add("contraction", "against", 0.1, pv, f"Payroll through this bank is steady ({_r(pch)}%).")
    return ev.items


def transfer_destination_check(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("transfer_destination_check", alert)
    ws, we, *_ = _windows(alert)
    tx = ctx.cust_txns(alert.customer_id)
    other = (tx.counterparty_bank != OUR_BANK) & tx.is_own_account
    weeks_w = ((we - ws).days + 1) / 7
    out_w = _sum(tx, ("own_account_out",), ws, we, other)
    coll_w = _sum(tx, COLLECTIONS, ws, we)
    b0 = ws - pd.Timedelta(weeks=52)
    out_b = _sum(tx, ("own_account_out",), b0, ws - pd.Timedelta(days=1), other)
    coll_b = _sum(tx, COLLECTIONS, b0, ws - pd.Timedelta(days=1))
    if coll_b <= 0:
        ev.add("deterioration", "neutral", 0, {}, "No baseline year to compare transfers to other banks.", available=False)
        return ev.items
    wk_w, wk_b = out_w / weeks_w, out_b / 52
    ratio = wk_w / wk_b if wk_b > 0 else (np.inf if wk_w > 0 else 1.0)
    material = wk_w >= 0.02 * coll_b / 52          # at least 2% of a normal week's collections
    v = {"own_transfers_other_banks_sar": _r(out_w, 0), "window_weekly_avg_sar": _r(wk_w, 0),
         "baseline_weekly_avg_sar": _r(wk_b, 0), "ratio_to_baseline": _r(min(ratio, 99.0), 2)}
    if ratio >= 1.5 and material:
        ev.add("deterioration", "for", _clip((min(ratio, 5) - 1) / 2.5) * 0.9, v,
               f"Transfers to the customer's own accounts at other banks average SAR {_r(wk_w, 0):,.0f} a week, "
               f"{_r(min(ratio, 99.0), 2)} times the prior-year average of SAR {_r(wk_b, 0):,.0f}.")
    elif ratio <= 1.1:
        ev.add("deterioration", "against", 0.15, v, f"No rise in transfers to own accounts at other banks "
               f"(SAR {_r(wk_w, 0):,.0f} a week vs SAR {_r(wk_b, 0):,.0f} in the prior year).")
    return ev.items


def counterparty_check(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("counterparty_check", alert)
    ws, we, *_ = _windows(alert)
    tx = ctx.cust_txns(alert.customer_id)
    t = tx[tx.flow_type == "transfer_collection"]
    base = t[(t.value_date >= ws - pd.Timedelta(weeks=52)) & (t.value_date < ws)]
    months = base.groupby("counterparty_id").value_date.apply(lambda s: s.dt.to_period("M").nunique())
    recurring = months[months >= 6].index
    if len(recurring) < 3:
        ev.add("deterioration", "neutral", 0, {"recurring_payers": int(len(recurring))},
               "Too few recurring payers to assess payer loss.", available=False)
        return ev.items
    recent_start = we - pd.Timedelta(weeks=4) + pd.Timedelta(days=1)   # presence judged on the last 4 weeks
    win = t[(t.value_date >= recent_start) & (t.value_date <= we)]
    present = set(win.counterparty_id)
    bval = base[base.counterparty_id.isin(recurring)].groupby("counterparty_id").amount_sar.sum()
    lost = [p for p in recurring if p not in present]
    lost_share = bval.reindex(lost).sum() / bval.sum() * 100
    kept = [p for p in recurring if p in present]
    weeks_w = 4
    kept_exp = bval.reindex(kept).sum() * weeks_w / 52
    kept_act = win[win.counterparty_id.isin(kept)].amount_sar.sum()
    kept_ch = (kept_act / kept_exp - 1) * 100 if kept_exp > 0 else np.nan
    v = {"recurring_payers": int(len(recurring)), "payers_absent_last_4_weeks": int(len(lost)),
         "absent_payers_value_share_pct": _r(lost_share), "remaining_payers_change_pct": _r(kept_ch)}
    if lost_share >= 20 and (not np.isfinite(kept_ch) or kept_ch > -15):
        ev.add("deterioration", "for", _clip(lost_share / 50) * 0.8, v, f"{len(lost)} of {len(recurring)} recurring payers "
               f"({_r(lost_share)}% of their past value) stopped paying into this bank; payments from the remaining payers "
               f"changed {_r(kept_ch)}% against their usual level.")
    if np.isfinite(kept_ch) and kept_ch <= -20:
        ev.add("contraction", "for", _clip(-kept_ch / 40) * 0.6, v, f"Payers who still pay into this bank are at "
               f"{_r(kept_ch)}% against their usual level: the customer's own sales appear to be falling.")
    if lost_share < 10:
        ev.add("deterioration", "against", 0.3, v, f"Recurring payers are still paying into this bank "
               f"({len(lost)} of {len(recurring)} absent, {_r(lost_share)}% of past value).")
    return ev.items


def product_usage_check(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("product_usage_check", alert)
    ws, we, *_ = _windows(alert)
    cid = alert.customer_id
    tx = ctx.cust_txns(cid)
    hold = ctx.holdings[(ctx.holdings.customer_id == cid) & ctx.holdings.adopted_date.notna()]
    adopted = set(hold.product_code)
    # payroll
    if "PAYROLL" in adopted:
        runs = tx[tx.flow_type == "payroll_run"].value_date
        prior = runs[(runs >= ws - pd.Timedelta(weeks=52)) & (runs < ws - pd.Timedelta(weeks=8))]
        last = runs.max() if len(runs) else None
        gap = (we - last).days if last is not None else None
        if len(prior) >= 8 and gap is not None and gap > 50:
            ev.add("deterioration", "for", 0.6, {"days_since_last_payroll": int(gap), "payroll_runs_prior_year": int(len(prior))},
                   f"Payroll was processed here regularly ({len(prior)} runs in the prior year) but no run for {gap} days.")
            ev.add("contraction", "against", 0.25, {"days_since_last_payroll": int(gap)},
                   "A shrinking business usually still pays its staff; payroll stopping entirely points elsewhere.")
    # POS vs transfer collections (product-specific decline)
    pp = ctx.preds[PRIMARY]
    _, _, ch_pos = _window_change(pp, cid, "pos_collections", ws, we)
    _, _, ch_tr = _window_change(pp, cid, "transfer_collections", ws, we)
    if ch_pos is not None and ch_tr is not None:
        v = {"pos_change_pct": _r(ch_pos), "transfer_collections_change_pct": _r(ch_tr)}
        if ch_pos <= -25 and ch_tr > -10:
            ev.add("deterioration", "for", _clip(-ch_pos / 60) * 0.6, v, f"POS settlements are {_r(ch_pos)}% against expected while "
                   f"transfer collections are {_r(ch_tr)}%: the decline is concentrated in card acquiring.")
    # financing facility
    fac = ctx.facilities[(ctx.facilities.customer_id == cid) & (ctx.facilities.product_code == "WCF")]
    if len(fac):
        f = fac.iloc[0]
        end = pd.Timestamp(f.end_date) if pd.notna(f.end_date) else None
        if end is not None and ws - pd.Timedelta(weeks=12) <= end <= we:
            rep = tx[(tx.flow_type == "wcf_repayment") & (tx.value_date == end)].amount_sar.sum()
            ev.add("deterioration", "for", 0.5, {"facility_closed_date": str(end.date()), "final_repayment_sar": _r(rep, 0),
                                                  "facility_limit_sar": _r(float(f.limit_sar), 0)},
                   f"The working-capital facility was repaid in full and closed on {end.date()} "
                   f"(final repayment SAR {_r(rep, 0):,.0f}); this can mean refinancing elsewhere.")
        draw = _sum(tx, ("wcf_drawdown",), ws - pd.Timedelta(weeks=8), we)
        if draw >= 0.2 * float(f.limit_sar):
            ev.add("contraction", "for", 0.3, {"recent_drawdown_sar": _r(draw, 0), "facility_limit_sar": _r(float(f.limit_sar), 0)},
                   f"The customer drew SAR {_r(draw, 0):,.0f} on its working-capital line recently (limit SAR "
                   f"{_r(float(f.limit_sar), 0):,.0f}), consistent with a liquidity need.")
    # trade finance
    for prod, flow in (("LG", "lg_issuance_fee"), ("LC", "lc_issuance_fee")):
        if prod in adopted:
            d = tx[tx.flow_type == flow].value_date
            before = d[(d >= ws - pd.Timedelta(weeks=78)) & (d < ws - pd.Timedelta(weeks=17))]
            recent = d[d >= we - pd.Timedelta(days=120)]
            if len(before) >= 3 and len(recent) == 0:
                ev.add("deterioration", "for", 0.15, {f"{prod.lower()}_issuances_prior": int(len(before)), "lookback_days": 120},
                       f"{prod} issuance was regular before ({len(before)} in the prior period) but none in the last 120 days.")
    if not ev.items:
        ev.add("none", "neutral", 0, {"products_adopted": len(adopted)}, f"No product drop-off detected across {len(adopted)} adopted products.")
    return ev.items


def sector_compare(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("sector_compare", alert)
    ws, we, *_ = _windows(alert)
    cid = alert.customer_id
    sector = ctx.customer(cid).sector
    pp = ctx.preds[PRIMARY]
    peers = ctx.customers[(ctx.customers.sector == sector) & (ctx.customers.customer_id != cid)].customer_id
    meas = _measure(alert)
    s = pp[pp.customer_id.isin(peers) & (pp.measure == meas) & (pp.week_start >= ws) & (pp.week_start <= we)]
    g = s.groupby("customer_id")[["value_sar", "expected_sar"]].sum()
    g = g[g.expected_sar > 0]
    _, _, ch = _window_change(pp, cid, meas, ws, we)
    if len(g) < 5 or ch is None:
        ev.add("seasonal", "neutral", 0, {"peers": int(len(g))}, "Too few sector peers to compare.", available=False)
        return ev.items
    peer = float(((g.value_sar / g.expected_sar - 1) * 100).median())
    div = ch - peer
    v = {"customer_change_pct": _r(ch), "sector_median_change_pct": _r(peer), "divergence_pts": _r(div), "peers": int(len(g))}
    if ch > -10:
        ev.add("none", "neutral", 0, v, f"The customer ({_r(ch)}%) and its sector (median {_r(peer)}%) show no material drop.")
    elif abs(div) < 8:
        ev.add("seasonal", "for", 0.5, v, f"The customer ({_r(ch)}%) moves with its sector (median {_r(peer)}% across {len(g)} peers).")
    elif div <= -15:
        ev.add("seasonal", "against", _clip(-div / 40) * 0.8, v, f"The customer is {_r(ch)}% against expected while its sector "
               f"median is {_r(peer)}% ({len(g)} peers): a customer-specific change.")
    return ev.items


def persistence_check(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("persistence_check", alert)
    ws, we, *_ = _windows(alert)
    pp = ctx.preds[PRIMARY]
    s = pp[(pp.customer_id == alert.customer_id) & (pp.measure == "collections_total") & (pp.week_start <= we)].sort_values("week_start")
    if len(s) < 4:
        ev.add("none", "neutral", 0, {}, "Not enough weeks to assess persistence.", available=False)
        return ev.items
    last2 = s.tail(2).z.mean()
    below = int((s[s.week_start >= ws].z < -1).sum())
    v = {"weeks_below_band": below, "weeks_in_window": int((s.week_start >= ws).sum()), "last_two_weeks_z": _r(last2, 2)}
    if last2 > -0.5:
        ev.add("contraction", "against", 0.3, v, f"Collections were below range for {below} weeks but have returned to the "
               "expected range in the last two weeks: possibly a temporary disruption.")
        ev.add("deterioration", "against", 0.3, v, "The most recent two weeks are back within the expected range.")
    else:
        ev.add("none", "neutral", 0, v, f"Collections were below the expected range in {below} of the last "
               f"{v['weeks_in_window']} weeks and remain below it.")
    return ev.items


TOOLS: dict[str, Callable[[DataContext, Alert], list[EvidenceItem]]] = {
    "baseline_calendar_check": baseline_calendar_check,
    "inflow_outflow_compare": inflow_outflow_compare,
    "transfer_destination_check": transfer_destination_check,
    "counterparty_check": counterparty_check,
    "product_usage_check": product_usage_check,
    "sector_compare": sector_compare,
    "persistence_check": persistence_check,
}


def run_all(ctx: DataContext, alert: Alert) -> list[EvidenceItem]:
    """Run every evidence tool of the context. A context may bring its own registry (`ctx.tools`), e.g. the
    monthly team-schema tools in washeej/team/tools.py; the weekly ledger uses TOOLS."""
    items = []
    for name, fn in getattr(ctx, "tools", TOOLS).items():
        try:
            items += fn(ctx, alert)
        except Exception as e:  # a failing tool must not sink the investigation; it becomes missing evidence
            items.append(EvidenceItem(evidence_id=f"{name[:3].upper()}-ERR", tool=name, hypothesis="none", direction="neutral",
                                      strength=0, values={"error": type(e).__name__}, text=f"Tool {name} failed.", available=False))
    return items

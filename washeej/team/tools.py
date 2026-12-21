"""Deterministic evidence tools for the monthly team-schema data. SYNTHETIC DATA.

Same contract as washeej/tools.py: each tool takes (context, alert) and returns EvidenceItems whose text is
built only from numbers in `values`, so the evidence gate can trace every figure. Every tool reads data
up to the alert's month only (`ctx.upto`). Strength mappings are documented WASHEEJ assumptions,
written before evaluation, not learnt from outcomes.

Windows: W = the alert's 3 months. BASE = the 6 months ending 3 months before W's last month (the same
months the level baseline uses). LY = the same 3 months a year earlier (when available).
"""
from __future__ import annotations

import os
from typing import Callable

import numpy as np
import pandas as pd

from washeej import missing_v2, s4
from washeej.schemas import Alert, EvidenceItem
from washeej.tools import _Ev, _clip, _r

MEAS_NAME = {"inflow_amount": "Money in", "payroll_amount": "Payroll through the bank", "card_sales": "Card sales (POS + e-commerce)",
             "pos_volume": "POS sales",
             "ecom_volume": "E-commerce sales", "avg_balance": "Average balance", "digital_logins": "Digital logins"}


def _months(alert: Alert):
    end = pd.Timestamp(alert.as_of).to_period("M").to_timestamp()
    w = pd.date_range(end - pd.DateOffset(months=2), end, freq="MS")
    base = pd.date_range(end - pd.DateOffset(months=8), end - pd.DateOffset(months=3), freq="MS")
    ly = w - pd.DateOffset(months=12)
    return end, w, base, ly


def _avg(m: pd.DataFrame, col: str, months) -> float | None:
    s = m[m.month.isin(months)][col].dropna()
    return float(s.mean()) if len(s) else None


def _chg(a, b):
    return None if a is None or b is None or b <= 0 else (a / b - 1) * 100


def _trigger(alert: Alert) -> str:
    t = alert.trigger_measure
    if t.startswith("transfer_surge:"):
        return "avg_balance"
    if t.startswith("product_dormancy:"):
        return {"PAYROLL": "payroll_amount", "POS": "card_sales", "WCF": "inflow_amount"}.get(t.split(":", 1)[1], "inflow_amount")
    return t if t in MEAS_NAME else "inflow_amount"


def _relationship_wide_trigger(alert: Alert) -> bool:
    """Money in, balance or digital use: a whole-relationship question. A payroll, POS or e-commerce trigger
    is a product question, where steady money in or no transfer rise is not evidence against a move of
    that one product."""
    return _trigger(alert) in ("inflow_amount", "avg_balance", "digital_logins") and not alert.trigger_measure.startswith("product_")


def _pred_change(ctx, cid, meas, months, method):
    p = ctx.preds[method]
    s = p[(p.customer_id == cid) & (p.measure == meas) & p.week_start.isin(months)].dropna(subset=["expected_sar"])
    if s.empty or s.expected_sar.sum() <= 0:
        return None, None, None
    act, exp = float(s.value_sar.sum()), float(s.expected_sar.sum())
    return act, exp, (act / exp - 1) * 100


# ------------------------------------------------------------------------------------------ missing sources
# Program Phase 8b (deliverables/data_intelligence/30_Phase8b_Build.md), off by default. A NaN in a received month means
# the source did not arrive (complete data has none); it is marked, never read as zero.
def _gaps_on() -> bool:
    return os.environ.get("WASHEEJ_AGENT_P8") == "D" or _marks_on()   # read on every call; Stage 4 Part M = F2 to F6


def _marks_on() -> bool:
    """Stage 4 Part M, or missing source v2 (same marks and gates; v2 replaces rule C with C2 in diagnose)."""
    return s4.on("M") or missing_v2.on()


def _f1_on() -> bool:
    return os.environ.get("WASHEEJ_AGENT_P8") == "D"          # F1 stays with the Phase 8 switch (not in Part M)


def _lost_m(m: pd.DataFrame, cols, months) -> bool:
    """Stage 4 Part M only: a feed column with a month not received (NaN) among the months the tool reads."""
    return _marks_on() and bool(m[m.month.isin(months)][list(cols)].isna().any().any())


def _lost(m: pd.DataFrame, col: str, months) -> bool:
    return _gaps_on() and bool(m[m.month.isin(months)][col].isna().any())


def _window_gap(p: pd.DataFrame, cid: str, meas: str, months) -> bool:
    return _gaps_on() and bool(p[(p.customer_id == cid) & (p.measure == meas) & p.week_start.isin(months)].value_sar.isna().any())


def _no_interaction_feed(ctx, as_of) -> bool:
    """No interaction from ANY customer in the 120 days a tool reads: the feed is missing, not a quiet customer."""
    if not _gaps_on():
        return False
    d, a = pd.to_datetime(ctx.events.event_date), pd.Timestamp(as_of)
    return not bool(((d <= a) & (d > a - pd.Timedelta(days=120))).any())


NO_REGISTER = "The product register was not received, so the expected level of this measure cannot be computed."


def _no_register(ctx) -> bool:
    """Stage 4 Part M only: no product register at all, so the expected levels (built from it) cannot exist."""
    return _marks_on() and len(ctx.products) == 0


def _missing(ev, hypothesis: str, text: str, kind: str | None = None) -> None:
    """`kind`: the check whose feed did not arrive, marked only under Stage 4 Part M (washeej/missing_source.py)."""
    ev.add(hypothesis, "neutral", 0, {"missing_source": kind} if kind and _marks_on() else {}, text, available=False)


def _gap_text(name: str) -> str:
    return f"{name} was not received for part or all of the period behind this alert, so no change is stated."


# ------------------------------------------------------------------------------------------ tools
def baseline_calendar_check(ctx, alert: Alert) -> list[EvidenceItem]:
    """Is the drop explained by the calendar? Compare with the sector-adjusted expectation (peers in the same
    month), the naive level, and the same months last year."""
    from washeej.context import PRIMARY, SECONDARY
    ev = _Ev("baseline_calendar_check", alert)
    cid, meas = alert.customer_id, _trigger(alert)
    end, w, base, ly = _months(alert)
    name = MEAS_NAME[meas]
    _, _, ch_sec = _pred_change(ctx, cid, meas, w, PRIMARY)
    _, _, ch_lvl = _pred_change(ctx, cid, meas, w, SECONDARY)
    events = ", ".join(alert.calendar_overlap) or "none"
    if _window_gap(ctx.preds[PRIMARY], cid, meas, w):
        _missing(ev, "seasonal", _gap_text(name), "baseline_calendar_check")
        return ev.items
    if (ch_sec is None or ch_lvl is None) and _no_register(ctx):
        _missing(ev, "seasonal", NO_REGISTER, "baseline_calendar_check")
        return ev.items
    if ch_sec is None or ch_lvl is None:
        ev.add("seasonal", "neutral", 0, {"history_months": alert.history_weeks},
               f"No expected range for {name.lower()} yet (short history).", available=False)
        return ev.items
    m = ctx.upto(cid, end)
    if meas == "card_sales" and _f1_on():             # F1: not a column of the monthly table; built as long_panel builds it
        m = m.assign(card_sales=m.pos_volume + m.ecom_volume)
    a_w, a_ly = _avg(m, meas, w), _avg(m, meas, ly)
    yoy = _chg(a_w, a_ly)
    v = {"measure": meas, "change_vs_own_level_pct": _r(ch_lvl), "change_vs_sector_adjusted_pct": _r(ch_sec),
         "change_vs_same_months_last_year_pct": _r(yoy), "hijri_events_in_window": events}
    if ch_lvl <= -10 and ch_sec > -10:
        ev.add("seasonal", "for", 0.7 if alert.calendar_overlap else 0.55, v,
               f"{name} is {_r(ch_lvl)}% against its own recent level but {_r(ch_sec)}% after allowing for how sector peers "
               f"moved in the same months (Hijri events in window: {events}): the sector moved the same way.")
    elif ch_sec <= -10:
        ev.add("seasonal", "against", _clip((-ch_sec - 10) / 30) * 0.9, v,
               f"{name} is {_r(ch_sec)}% against the expectation that already allows for sector peers in the same months "
               f"(Hijri events in window: {events}).")
    else:
        ev.add("none", "neutral", 0, v, f"{name} is {_r(ch_lvl)}% against its own level: no material drop.")
    if yoy is not None and ch_lvl <= -10:
        if yoy > -10:
            ev.add("seasonal", "for", 0.45, {"change_vs_same_months_last_year_pct": _r(yoy), "change_vs_own_level_pct": _r(ch_lvl)},
                   f"Against the same months last year {name.lower()} is {_r(yoy)}%: last year showed the same dip.")
        elif yoy <= -20:
            ev.add("seasonal", "against", 0.35, {"change_vs_same_months_last_year_pct": _r(yoy)},
                   f"{name} is also {_r(yoy)}% against the same months last year: last year had no such dip.")
    elif yoy is None and ch_lvl <= -10:
        ev.add("seasonal", "neutral", 0, {"history_months": alert.history_weeks},
               "No same-months-last-year comparison yet (short history).", available=False)
    return ev.items


def sector_compare(ctx, alert: Alert) -> list[EvidenceItem]:
    from washeej.context import SECONDARY
    ev = _Ev("sector_compare", alert)
    cid, meas = alert.customer_id, _trigger(alert)
    end, w, *_ = _months(alert)
    sector = ctx.customer(cid).sector
    peers = ctx.customers[(ctx.customers.sector == sector) & (ctx.customers.customer_id != cid)].customer_id
    p = ctx.preds[SECONDARY]
    if _window_gap(p, cid, meas, w):
        _missing(ev, "seasonal", _gap_text(MEAS_NAME[meas]), "sector_compare")
        return ev.items
    s = p[p.customer_id.isin(peers) & (p.measure == meas) & p.week_start.isin(w)]
    if _gaps_on():                                    # a peer with a month not received leaves the median
        s = s[~s.customer_id.isin(s[s.value_sar.isna()].customer_id)]
    s = s.dropna(subset=["expected_sar"])
    g = s.groupby("customer_id")[["value_sar", "expected_sar"]].sum()
    g = g[g.expected_sar > 0]
    _, _, ch = _pred_change(ctx, cid, meas, w, SECONDARY)
    if ch is None and _no_register(ctx):
        _missing(ev, "seasonal", NO_REGISTER, "sector_compare")
        return ev.items
    if len(g) < 4 or ch is None:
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
        ev.add("seasonal", "against", _clip(-div / 40) * 0.8, v, f"The customer is {_r(ch)}% against its own level while its "
               f"sector median is {_r(peer)}% ({len(g)} peers): a customer-specific change.")
    return ev.items


def inflow_outflow_compare(ctx, alert: Alert) -> list[EvidenceItem]:
    """Shrinking business (money in and operating payments fall together) or activity moving away (money in
    falls while the business keeps paying suppliers through this bank)?"""
    ev = _Ev("inflow_outflow_compare", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end).assign(operating_out=lambda d: (d.outflow_amount - d.own_transfer_out_other_banks).clip(lower=0))
    if _lost_m(m, ("inflow_amount", "outflow_amount", "own_transfer_out_other_banks"), list(w) + list(base)):
        _missing(ev, "contraction", "Money out was not received for part or all of the period behind this alert, so money in "
                                    "cannot be compared with payments.", "inflow_outflow_compare")
        return ev.items
    ch_in, ch_out = _chg(_avg(m, "inflow_amount", w), _avg(m, "inflow_amount", base)), _chg(_avg(m, "operating_out", w), _avg(m, "operating_out", base))
    if ch_in is None or ch_out is None:
        ev.add("contraction", "neutral", 0, {}, "Money-in versus money-out comparison unavailable (short history).", available=False)
        return ev.items
    v = {"money_in_change_pct": _r(ch_in), "operating_payments_change_pct": _r(ch_out)}
    if ch_in <= -10:
        if ch_out <= ch_in * 0.6:          # payments fell at least 60% as much as money in
            # In monthly totals this pattern fits BOTH a shrinking business and a whole relationship moving
            # (payments leave with collections). It leans to contraction only weakly; arrears and credit use
            # (distress_check) decide between the two.
            s = _clip(-ch_out / 40) * 0.35
            ev.add("contraction", "for", s, v, f"Money in changed {_r(ch_in)}% and operating payments changed {_r(ch_out)}%: "
                   "payments follow collections down. This fits a shrinking business, and also the whole relationship moving.")
        elif ch_out > -5:
            s = _clip(-ch_in / 40) * 0.7
            ev.add("deterioration", "for", s, v, f"Money in changed {_r(ch_in)}% while operating payments changed {_r(ch_out)}%: "
                   "the business keeps paying through this bank while its money in falls.")
            ev.add("contraction", "against", s * 0.6, v, f"Operating payments held up ({_r(ch_out)}%), which does not fit a shrinking business.")
    elif ch_in > -5:
        if _relationship_wide_trigger(alert):
            ev.add("deterioration", "against", 0.2, v, f"Money in is steady ({_r(ch_in)}%) against its recent level.")
        else:
            ev.add("none", "neutral", 0, v, f"Money in is steady ({_r(ch_in)}%): the change is confined to one product.")
    return ev.items


def transfer_destination_check(ctx, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("transfer_destination_check", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end)
    long_base = pd.date_range(end - pd.DateOffset(months=14), end - pd.DateOffset(months=3), freq="MS")
    if _lost_m(m, ("own_transfer_out_other_banks",), list(w) + list(long_base)):
        _missing(ev, "deterioration", "Transfers to the customer's own accounts at other banks were not received, so a move of "
                                      "money cannot be checked.", "transfer_destination_check")
        return ev.items
    a_w, a_b, inflow_b = _avg(m, "own_transfer_out_other_banks", w), _avg(m, "own_transfer_out_other_banks", long_base), _avg(m, "inflow_amount", long_base)
    if a_w is None or a_b is None or not inflow_b:
        ev.add("deterioration", "neutral", 0, {}, "No baseline to compare transfers to the customer's own accounts at other banks.", available=False)
        return ev.items
    ratio = a_w / a_b if a_b > 0 else (99.0 if a_w > 0 else 1.0)
    material = (a_w - a_b) >= 0.02 * inflow_b      # the INCREASE must be material (detection loop, iteration 3); it was the level
    v = {"own_transfers_other_banks_monthly_avg_sar": _r(a_w, 0), "baseline_monthly_avg_sar": _r(a_b, 0),
         "ratio_to_baseline": _r(min(ratio, 99.0), 2), "share_of_usual_money_in_pct": _r(a_w / inflow_b * 100)}
    if ratio >= 1.5 and material:
        ev.add("deterioration", "for", _clip((min(ratio, 5) - 1) / 2.5) * 0.9, v,
               f"Transfers to the customer's own accounts at other banks average SAR {_r(a_w, 0):,.0f} a month, "
               f"{_r(min(ratio, 99.0), 2)} times the usual SAR {_r(a_b, 0):,.0f} ({_r(a_w / inflow_b * 100)}% of usual monthly money in).")
        ev.add("deterioration", "neutral", 0, {}, "Verification that the receiving accounts belong to the customer "
               "(the source data asserts ownership but records no verification)", available=False)
    elif ratio <= 1.1 and _relationship_wide_trigger(alert):
        ev.add("deterioration", "against", 0.15, v, f"No rise in transfers to own accounts at other banks "
               f"(SAR {_r(a_w, 0):,.0f} a month against a usual SAR {_r(a_b, 0):,.0f}).")
    return ev.items


def product_usage_check(ctx, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("product_usage_check", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end)
    held = ctx.products_asof(cid, end)
    cust = ctx.customer(cid)
    no_arrears_feed = _lost(m, "dpd_days", w)
    if no_arrears_feed:
        _missing(ev, "deterioration", "Days past due were not received, so a payroll fall or an early repayment cannot be told "
                                      "apart from arrears.", "usage:arrears")
    # payroll headcount
    pe_w, pe_b = _avg(m, "payroll_employees", w[-1:]), _avg(m, "payroll_employees", base)
    if _lost(m, "payroll_employees", w[-1:]) or (pe_b is None and _lost(m, "payroll_employees", base)):
        _missing(ev, "deterioration", "Payroll headcount through this bank was not received.", "usage:payroll")
    if pe_b and pe_b >= 3 and pe_w is not None:
        ch = _chg(pe_w, pe_b)
        v = {"payroll_employees_now": int(round(pe_w)), "payroll_employees_usual": int(round(pe_b)),
             "payroll_headcount_change_pct": _r(ch)}
        no_headcount = _gaps_on() and pd.isna(cust.employees_count)
        if not no_headcount:
            v["recorded_employees"] = int(cust.employees_count)
        dpd = _avg(m, "dpd_days", w) or 0
        if ch is not None and ch <= -25 and (pe_b - pe_w) >= 2:      # at least 2 employees: one person leaving is turnover (iteration 3)
            if dpd < 30 and no_arrears_feed:
                pass                                  # arrears decide how a payroll fall reads: no claim either way
            elif dpd < 30:
                recorded = "." if no_headcount else f", while the company's recorded headcount is {int(cust.employees_count)}."
                ev.add("deterioration", "for", _clip(-ch / 60) * 0.7, v,
                       f"Payroll through this bank now covers {int(round(pe_w))} employees against a usual {int(round(pe_b))} "
                       f"({_r(ch)}%){recorded}")
                if no_headcount:
                    _missing(ev, "deterioration", "The company's recorded headcount was not received.", "usage:other")
                ev.add("contraction", "against", 0.25, v, "A shrinking business usually still pays its remaining staff here; "
                       "payroll leaving faster than the business points elsewhere.")
            else:
                v["max_days_past_due"] = int(dpd)
                ev.add("contraction", "for", _clip(-ch / 60) * 0.5, v, f"Payroll headcount through this bank fell {_r(ch)}% "
                       f"({int(round(pe_b))} to {int(round(pe_w))}) while repayments are in arrears ({int(dpd)} days past due).")
    # POS vs e-commerce: channel shift inside this bank, or collections leaving?
    if "POS" in held or "POS" in ctx.products_ever(cid):
        pos_c = _chg(_avg(m, "pos_volume", w), _avg(m, "pos_volume", base))
        eco_w, eco_b = _avg(m, "ecom_volume", w), _avg(m, "ecom_volume", base)
        card_c = _chg((_avg(m, "pos_volume", w) or 0) + (eco_w or 0), (_avg(m, "pos_volume", base) or 0) + (eco_b or 0))
        term_w, term_b = _avg(m, "active_pos_terminals", w[-1:]), _avg(m, "active_pos_terminals", base)
        if pos_c is None and _lost(m, "pos_volume", w):
            _missing(ev, "deterioration", "POS sales were not received.", "usage:pos")
        if pos_c is not None and pos_c <= -25 and _lost(m, "ecom_volume", w):
            _missing(ev, "deterioration", "E-commerce sales were not received, so a move of sales between channels cannot be ruled out.", "usage:pos")
        elif pos_c is not None and pos_c <= -25:
            v = {"pos_change_pct": _r(pos_c), "ecom_change_pct": _r(_chg(eco_w, eco_b)), "card_sales_total_change_pct": _r(card_c),
                 "active_terminals_now": None if term_w is None else int(round(term_w)),
                 "active_terminals_usual": None if term_b is None else int(round(term_b))}
            if card_c is not None and card_c > -10 and (eco_w or 0) > (eco_b or 0):
                ev.add("deterioration", "against", 0.55, v, f"POS sales changed {_r(pos_c)}% while e-commerce sales through this bank "
                       f"changed {_r(_chg(eco_w, eco_b))}%; total card sales changed {_r(card_c)}%: sales are shifting channel within this bank.")
                ev.add("contraction", "against", 0.3, v, f"Total card sales held up ({_r(card_c)}%), which does not fit a shrinking business.")
            else:
                s = _clip(-pos_c / 60) * 0.6 + (0.15 if term_w is not None and term_b and term_w < term_b * 0.75 else 0)
                eco_c = _chg(eco_w, eco_b)
                eco_txt = f"e-commerce {_r(eco_c)}%" if eco_c is not None else "no e-commerce channel"
                ev.add("deterioration", "for", s, v, f"POS sales changed {_r(pos_c)}% with {eco_txt} "
                       f"(total card sales {_r(card_c)}%); active terminals {v['active_terminals_now']} against a usual {v['active_terminals_usual']}.")
    # a recent RM note that records a facility renewal or extension (detection loop, iteration 2): the repayment and the closure of
    # that facility are then a renewal, not a move. The notes are cited so the RM can read them.
    en = ctx.events_upto(cid, alert.as_of, days=120)
    ren = en[en.renewal_reference.fillna(False).astype(bool)] if "renewal_reference" in en.columns and len(en) else en.iloc[0:0]
    renewed = len(ren) > 0
    no_notes = _no_interaction_feed(ctx, alert.as_of)
    if no_notes:
        _missing(ev, "deterioration", "Customer interactions were not received, so a facility renewal cannot be ruled out.", "usage:renewal_notes")
    if renewed:
        ev.add("deterioration", "against", 0.5, {"renewal_notes": int(len(ren)), "note_ids": ", ".join(ren.event_id.head(3))},
               f"{len(ren)} recent note(s) record that a facility was renewed or extended ({', '.join(ren.event_id.head(3))}): "
               "a closed or repaid facility is then a renewal, not a sign of moving.")
    # financing: full early repayment with no arrears
    lo_w, lo_b = _avg(m, "loan_outstanding", w[-1:]), _avg(m, "loan_outstanding", base)
    if _lost(m, "loan_outstanding", w[-1:]):
        _missing(ev, "deterioration", "Loan balances were not received, so an early repayment cannot be checked.", "usage:other")
    if (not renewed and not no_notes and not no_arrears_feed and lo_b and lo_b > 0 and lo_w is not None and lo_w <= 0.2 * lo_b
            and (_avg(m, "dpd_days", w) or 0) == 0):
        ev.add("deterioration", "for", 0.5, {"financing_outstanding_now_sar": _r(lo_w, 0), "financing_outstanding_usual_sar": _r(lo_b, 0)},
               f"Financing outstanding fell to SAR {_r(lo_w, 0):,.0f} from a usual SAR {_r(lo_b, 0):,.0f} with no arrears: "
               "an early full repayment, which can mean refinancing elsewhere.")
    # product closures in the last 6 months (reason is not visible to WASHEEJ)
    if _gaps_on() and len(ctx.products) == 0:
        _missing(ev, "deterioration", "The product register was not received, so product closures cannot be checked.", "usage:other")
    pr = ctx.products[(ctx.products.customer_id == cid) & ctx.products.close_date.notna()]
    rec = pr[(pr.close_date <= end + pd.offsets.MonthEnd(0)) & (pr.close_date > end - pd.DateOffset(months=6))]
    rec = rec[rec.product_code.isin(["PAYROLL", "POS", "ECOM", "WCF", "CARD", "BULK_PAY", "ASSET_FIN"])]
    if renewed or no_notes:                       # a renewal note excuses a closed FACILITY only, never another product
        rec = rec[~rec.product_code.isin(["WCF", "ASSET_FIN"])]
    if len(rec):
        ev.add("deterioration", "for", _clip(0.25 * len(rec), 0, 0.5),
               {"products_closed_last_6_months": int(len(rec)), "lookback_months": 6, "closed_products": ", ".join(sorted(rec.product_code))},
               f"{len(rec)} operating product(s) closed in the last 6 months ({', '.join(sorted(rec.product_code))}); "
               "the closure reason is not used by WASHEEJ.")
    if not ev.items:
        ev.add("none", "neutral", 0, {"products_held": len(held)}, f"No product drop-off detected across {len(held)} products held.")
    return ev.items


def distress_check(ctx, alert: Alert) -> list[EvidenceItem]:
    """Financial distress signs (arrears, rising use of the credit limit) favour contraction, not a move."""
    ev = _Ev("distress_check", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end)
    dpd = m[m.month.isin(w)].dpd_days.max()
    u_w, u_b = _avg(m, "utilization", w), _avg(m, "utilization", base)
    if _lost(m, "dpd_days", w) and not dpd >= 30:     # arrears already seen are still reported
        _missing(ev, "contraction", "Days past due were not received, so financial strain cannot be judged.", "distress:arrears")
        return ev.items
    if pd.isna(dpd):
        return ev.items
    v = {"max_days_past_due": int(dpd), "credit_limit_use_now_pct": _r((u_w or 0) * 100), "credit_limit_use_usual_pct": _r((u_b or 0) * 100)}
    no_use = _lost(m, "utilization", w)
    if no_use:
        v = {"max_days_past_due": int(dpd)}
        _missing(ev, "contraction", "Credit limit use was not received.", "distress:credit_use")
    if dpd >= 30:
        s = _clip(0.3 + dpd / 180, 0, 0.8)
        strain = (f"Repayments are up to {int(dpd)} days past due: signs of financial strain." if no_use else
                  f"Repayments are up to {int(dpd)} days past due and the credit limit is "
                  f"{_r((u_w or 0) * 100)}% used (usually {_r((u_b or 0) * 100)}%): signs of financial strain.")
        ev.add("contraction", "for", s, v, strain)
        ev.add("deterioration", "against", s * 0.5, v, "Arrears point to the customer's own finances rather than a move of activity.")
    elif not no_use and u_b and u_w is not None and u_w - u_b >= 0.15:
        ev.add("contraction", "for", 0.2, v, f"Credit limit use rose to {_r(u_w * 100)}% from {_r(u_b * 100)}%.")
    else:
        ch_in = _chg(_avg(m, "inflow_amount", w), _avg(m, "inflow_amount", base))
        if ch_in is not None and ch_in <= -20:
            v2 = {"max_days_past_due": int(dpd), "money_in_change_pct": _r(ch_in)}
            rest = ": no sign of arrears." if no_use else " and credit use is not rising: no sign of financial strain."
            ev.add("contraction", "against", 0.2, v2, f"Money in changed {_r(ch_in)}% but repayments are on time "
                   f"(maximum {int(dpd)} days past due){rest}")
    return ev.items


def engagement_check(ctx, alert: Alert) -> list[EvidenceItem]:
    ev = _Ev("engagement_check", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end)
    lg, us = _chg(_avg(m, "digital_logins", w), _avg(m, "digital_logins", base)), _chg(_avg(m, "active_users", w[-1:]), _avg(m, "active_users", base))
    if lg is None:
        if _lost(m, "digital_logins", w):
            _missing(ev, "deterioration", "Digital activity was not received, so engagement cannot be judged.", "engagement_check")
        return ev.items
    v = {"digital_logins_change_pct": _r(lg), "active_users_change_pct": _r(us)}
    users_b = _avg(m, "active_users", base)
    if users_b is not None and users_b < 3:     # fewer than 3 usual users: one person leaving is not a pattern (iteration 3)
        return ev.items
    if lg <= -30 and (us is not None and us <= -20):
        ev.add("deterioration", "for", _clip(-lg / 80) * 0.6, v, f"Digital logins changed {_r(lg)}% and active portal users {_r(us)}% "
               "with no matching complaint: quiet disengagement from the bank's channels.")
    elif lg <= -30:
        ev.add("deterioration", "for", _clip(-lg / 80) * 0.35, v, f"Digital logins changed {_r(lg)}% against their usual level.")
    elif lg > -10 and _relationship_wide_trigger(alert):
        ev.add("deterioration", "against", 0.1, v, f"Digital use is steady ({_r(lg)}%).")
    return ev.items


def interactions_check(ctx, alert: Alert) -> list[EvidenceItem]:
    """Recorded interactions in the last 120 days, read by WASHEEJ's Arabic classifier. Event IDs are
    cited so the RM can open the original Arabic text."""
    ev = _Ev("interactions_check", alert)
    cid = alert.customer_id
    end = pd.Timestamp(alert.as_of)
    e = ctx.events_upto(cid, end, days=120)
    if _no_interaction_feed(ctx, end):
        _missing(ev, "none", "No customer interactions were received for this period, so complaints, requests and offers cannot be checked.", "interactions_check")
        return ev.items
    if e.empty:
        ev.add("none", "neutral", 0, {"interactions_last_120_days": 0, "window_days": 120}, "No recorded interactions in the last 120 days.")
        return ev.items
    def ids(mask):
        return ", ".join(e[mask].event_id.head(4))
    n = len(e)
    exitish = e.intent.isin(["exit_signal", "external_offer"])
    price = e.intent == "price_negotiation"
    svc = e.intent.isin(["service_failure", "complaint"])
    dis = e.intent == "distress"
    sea = e.intent == "seasonal_explanation"
    pos = e.intent == "expansion_positive"
    mgmt = e.intent.isin(["management_change"])
    if exitish.any():
        ev.add("deterioration", "for", _clip(0.3 + 0.1 * exitish.sum(), 0, 0.5),
               {"messages_external_offer_or_exit": int(exitish.sum()), "interactions_last_120_days": n, "window_days": 120, "event_ids": ids(exitish)},
               f"{int(exitish.sum())} of {n} interactions in the last 120 days mention an external offer or moving business ({ids(exitish)}).")
    if price.any():
        ev.add("deterioration", "for", 0.25, {"pricing_requests": int(price.sum()), "window_days": 120, "event_ids": ids(price)},
               f"{int(price.sum())} pricing or fee negotiation(s) in the last 120 days ({ids(price)}).")
    if svc.sum() >= 2:
        unres = int(((e.status == "open") & svc).sum())
        ev.add("deterioration", "for", _clip(0.15 + 0.05 * svc.sum(), 0, 0.4),
               {"service_complaints": int(svc.sum()), "unresolved": unres, "window_days": 120, "event_ids": ids(svc)},
               f"{int(svc.sum())} service complaints or failures in the last 120 days, {unres} unresolved ({ids(svc)}).")
    if mgmt.any():
        ev.add("deterioration", "for", 0.15, {"management_changes": int(mgmt.sum()), "event_ids": ids(mgmt)},
               f"Management or signatory change recorded ({ids(mgmt)}); new decision-makers may review banking relationships.")
    if dis.any():
        ev.add("contraction", "for", 0.35, {"distress_messages": int(dis.sum()), "event_ids": ids(dis)},
               f"{int(dis.sum())} interaction(s) describe pressure on the customer's own business ({ids(dis)}).")
    if sea.any():
        ev.add("seasonal", "for", 0.4, {"seasonal_explanations": int(sea.sum()), "event_ids": ids(sea)},
               f"The customer described the dip as seasonal or temporary ({ids(sea)}).")
    if pos.any() and not (exitish.any() or price.any()):
        ev.add("deterioration", "against", 0.15, {"positive_interactions": int(pos.sum()), "window_days": 120, "event_ids": ids(pos)},
               f"{int(pos.sum())} positive interaction(s) in the last 120 days ({ids(pos)}).")
    if not ev.items:
        ev.add("none", "neutral", 0, {"interactions_last_120_days": n, "window_days": 120}, f"{n} routine interaction(s) in the last 120 days; none negative.")
    return ev.items


def service_quality_check(ctx, alert: Alert) -> list[EvidenceItem]:
    """Operational problems (Phase 3): failed transactions against the customer's own usual level, and
    recorded complaints that stay unresolved. In the approved data failed transactions run 2.5 to 4.4 times
    their usual level for the 4 months before a service-driven exit (S05), so this is a LEADING signal.
    Failed transactions are small counts, so a rise must be at least 2.5x AND at least 3 a month."""
    ev = _Ev("service_quality_check", alert)
    cid = alert.customer_id
    end, w, base, _ = _months(alert)
    m = ctx.upto(cid, end)
    long_base = pd.date_range(end - pd.DateOffset(months=14), end - pd.DateOffset(months=3), freq="MS")
    if _lost_m(m, ("failed_txn_count",), list(w) + list(long_base)):
        _missing(ev, "deterioration", "Failed transactions were not received, so service problems cannot be judged.",
                 "service:failed_txns")
        return ev.items
    f_w, f_b = _avg(m, "failed_txn_count", w), _avg(m, "failed_txn_count", long_base)
    e = ctx.events_upto(cid, end + pd.offsets.MonthEnd(0), days=120)
    svc = e[e.intent.isin(["service_failure", "complaint"])] if len(e) else e
    unresolved = int((svc.status == "open").sum()) if len(svc) else 0
    res = svc.resolution_days.dropna() if len(svc) else pd.Series(dtype=float)
    if f_w is None or f_b is None:
        ev.add("deterioration", "neutral", 0, {}, "Failed-transaction history too short to compare.", available=False)
        return ev.items
    ratio = f_w / max(f_b, 0.5)
    v = {"failed_txn_monthly_avg": _r(f_w), "failed_txn_usual_monthly_avg": _r(f_b), "failed_txn_ratio": _r(min(ratio, 99.0), 2),
         "service_complaints_120d": int(len(svc)), "unresolved_complaints": unresolved,
         "median_resolution_days": None if res.empty else _r(float(res.median())), "window_days": 120}
    complaints = f"; {len(svc)} service complaint(s) in the last 120 days, {unresolved} unresolved"
    if _no_interaction_feed(ctx, end + pd.offsets.MonthEnd(0)):
        v = {k: v[k] for k in ("failed_txn_monthly_avg", "failed_txn_usual_monthly_avg", "failed_txn_ratio")}
        complaints = ""
        _missing(ev, "deterioration", "Service complaints were not received.", "service:complaints")
    if ratio >= 2.5 and f_w >= 3:
        s_ = _clip((min(ratio, 6) - 1.5) / 4) * 0.6 + (0.1 if unresolved else 0)
        ev.add("deterioration", "for", s_, v, f"Failed transactions average {_r(f_w)} a month, {_r(min(ratio, 99.0), 2)} times the usual "
               f"{_r(f_b)}{complaints}. Repeated service problems "
               "often come before a customer moves activity.")
    elif ratio <= 1.5 and _relationship_wide_trigger(alert):
        ev.add("deterioration", "against", 0.1, v, f"Failed transactions are at their usual level ({_r(f_w)} a month against {_r(f_b)}).")
    return ev.items


def persistence_check(ctx, alert: Alert) -> list[EvidenceItem]:
    from washeej.context import PRIMARY
    ev = _Ev("persistence_check", alert)
    meas = _trigger(alert)
    end, w, *_ = _months(alert)
    p = ctx.preds[PRIMARY]
    if _window_gap(p, alert.customer_id, meas, [end]):
        _missing(ev, "none", f"{MEAS_NAME[meas]} was not received for the latest month, so persistence cannot be judged.", "persistence_check")
        return ev.items
    s = p[(p.customer_id == alert.customer_id) & (p.measure == meas) & (p.week_start <= end)].dropna(subset=["z"]).sort_values("week_start")
    if len(s) < 3 and _no_register(ctx):
        _missing(ev, "none", NO_REGISTER, "persistence_check")
        return ev.items
    if len(s) < 3:
        ev.add("none", "neutral", 0, {}, "Not enough months to assess persistence.", available=False)
        return ev.items
    last = float(s.z.iloc[-1])
    below = int((s[s.week_start.isin(w)].z < -1).sum())
    v = {"months_below_range": below, "months_in_window": int(s.week_start.isin(w).sum()), "last_month_z": _r(last, 2)}
    if last > -0.5:
        ev.add("contraction", "against", 0.3, v, f"{MEAS_NAME[meas]} was below range for {below} months but the latest month is "
               "back within the expected range: possibly a temporary disruption.")
        ev.add("deterioration", "against", 0.3, v, "The latest month is back within the expected range.")
    else:
        ev.add("none", "neutral", 0, v, f"{MEAS_NAME[meas]} was below the expected range in {below} of the last "
               f"{v['months_in_window']} months and remains below it.")
    return ev.items


def data_coverage_check(ctx, alert: Alert) -> list[EvidenceItem]:
    """Missing or late feeds are not customer behaviour. If any alert month was not received, every
    hypothesis is weakened so the diagnosis falls to INCONCLUSIVE rather than reading a gap as a decline."""
    ev = _Ev("data_coverage_check", alert)
    end, w, base, _ = _months(alert)
    if ctx.coverage is None:
        ev.add("none", "neutral", 0, {}, "Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros",
               available=False)
        return ev.items
    c = ctx.coverage[(ctx.coverage.customer_id == alert.customer_id) & ctx.coverage.month.isin(w.union(base))]
    bad = c[c.status != "received"]
    ly_bad = {}
    if s4.on("E"):          # Stage 4 Part E: the calendar check's last-year figure reads months 12 back
        _, _, _, ly = _months(alert)
        n = int(((ctx.coverage.customer_id == alert.customer_id) & ctx.coverage.month.isin(ly)
                 & (ctx.coverage.status != "received")).sum())
        ly_bad = {"last_year_months_not_received": n} if n else {}
    if len(bad) == 0:
        ev.add("none", "neutral", 0, {"months_checked": int(len(c)), "months_not_received": 0, **ly_bad},
               f"All {len(c)} months used for this alert were received in full.")
        return ev.items
    months = ", ".join(sorted(bad.month.dt.strftime("%Y-%m")))
    v = {"months_not_received": int(len(bad)), "months_checked": int(len(c)), "affected_months": months, **ly_bad}
    for h in ("seasonal", "contraction", "deterioration"):
        ev.add(h, "against", 0.5, v, f"{len(bad)} of {len(c)} months behind this alert were not received in full ({months}): "
               "the change may be a data gap, not customer behaviour.")
    return ev.items


TEAM_TOOLS: dict[str, Callable] = {
    "data_coverage_check": data_coverage_check,
    "baseline_calendar_check": baseline_calendar_check,
    "sector_compare": sector_compare,
    "inflow_outflow_compare": inflow_outflow_compare,
    "transfer_destination_check": transfer_destination_check,
    "product_usage_check": product_usage_check,
    "distress_check": distress_check,
    "engagement_check": engagement_check,
    "interactions_check": interactions_check,
    "persistence_check": persistence_check,
    "service_quality_check": service_quality_check,
}
TEAM_TOOL_DESCRIPTIONS = {
    "service_quality_check": "Failed transactions vs the customer's usual level, and unresolved service complaints (operational problems).",
    "data_coverage_check": "Whether every month behind the alert was received; a feed gap is not customer behaviour.",
    "baseline_calendar_check": "Change vs own level, vs sector peers in the same months, and vs the same months last year; Hijri events.",
    "sector_compare": "Customer change vs the median of sector peers in the same months.",
    "inflow_outflow_compare": "Money in vs operating payments: shrinking business or activity moving away.",
    "transfer_destination_check": "Transfers to the customer's own accounts at other banks vs its usual level.",
    "product_usage_check": "Payroll headcount, POS vs e-commerce channel mix, terminals, early financing repayment, product closures.",
    "distress_check": "Days past due and credit-limit use (financial strain).",
    "engagement_check": "Digital logins and active portal users.",
    "interactions_check": "Complaints, pricing requests, external offers and other intents in recent Arabic interactions.",
    "persistence_check": "Months below the expected range and whether the latest month recovered.",
}

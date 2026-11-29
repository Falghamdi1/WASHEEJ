"""What the case screen shows as the story of a case, and the demonstration scenarios. SYNTHETIC DATA.

Presentation only: nothing here detects, scores or judges. Every figure is the detector's or the evidence tools' own
(the same helpers and windows as washeej/team/tools.py), so the chart, the headline figures and the evidence agree.
"""
from __future__ import annotations

import pandas as pd

from washeej.context import PRIMARY
from washeej.team.tools import _avg, _chg, _months, _trigger

SUMMED = ("inflow_amount", "payroll_amount", "card_sales", "pos_volume", "ecom_volume")      # others read as a monthly average


def _num(v):
    return None if v is None or v != v else float(v)


def story_block(ctx, alert, evidence) -> dict:
    measure = _trigger(alert)
    end, window, base, _ = _months(alert)
    p = ctx.preds[PRIMARY]
    s = p[(p.customer_id == alert.customer_id) & (p.measure == measure) & (p.week_start <= end)].sort_values("week_start")
    points = [dict(month=str(r.week_start.date()), actual=_num(r.value_sar), expected=_num(r.expected_sar), lower=_num(r.lower_sar),
                   in_window=bool(r.week_start in window)) for r in s.itertuples()]
    m = next((x for x in alert.measures if x.measure == measure), None)
    win = None if m is None else dict(actual_total=m.actual_sar, expected_total=m.expected_sar, change_pct=m.change_pct,
                                      months=int(sum(1 for x in points if x["in_window"])))
    # The expected values the chart holds are today's estimate, which can differ from what was expected when the case was
    # raised. In the case months the chart must show the alert's own figure: then it is drawn as that monthly average.
    flat = False
    case_months = [x for x in points if x["in_window"]]
    if win and case_months:
        if any(x["expected"] is None for x in case_months) or abs(sum(x["expected"] for x in case_months) - win["expected_total"]) >= 1:
            flat = True
            for x in case_months:
                x["expected"] = win["expected_total"] / len(case_months)
                x["lower"] = None
    out = dict(expected_flat=flat, measure=measure, unit="count" if measure == "digital_logins" else "SAR", summed=measure in SUMMED, points=points,
               window=win, window_from=str(window[0].date()), window_to=str(window[-1].date()), employees=None)
    rows = ctx.upto(alert.customer_id, end)
    now, usual = _avg(rows, "payroll_employees", window[-1:]), _avg(rows, "payroll_employees", base)
    said = next((e for e in evidence if e.available and "payroll_employees_now" in e.values), None)
    if "PAYROLL" in ctx.products_ever(alert.customer_id) and now is not None and usual:
        out["employees"] = dict(
            now=said.values["payroll_employees_now"] if said else int(round(now)),
            usual=said.values["payroll_employees_usual"] if said else int(round(usual)),
            change_pct=said.values["payroll_headcount_change_pct"] if said else round(_chg(now, usual), 1),
            recorded=said.values.get("recorded_employees") if said else None,
            now_month=str(window[-1].date()), usual_from=str(base[0].date()), usual_to=str(base[-1].date()),
            series=[dict(month=str(r.month.date()), employees=_num(r.payroll_employees)) for r in rows.itertuples()])
    return out


TIE = 0.15


def lead_state(asm) -> dict:
    """How firmly the leading explanation leads: supported, possible, tie (with a rival about as strong) or none."""
    if asm is None:
        return dict(state="none", rival=None)
    live = {x.name: x for x in asm.explanations if x.status in ("supported", "possible")}
    top = live.get(asm.primary_explanation)
    if top is None:
        return dict(state="none", rival=None)
    if top.status == "supported":
        return dict(state="supported", rival=None)
    rivals = sorted((x for x in live.values() if x.name != top.name and top.score - x.score <= TIE), key=lambda x: -x.score)
    return dict(state="tie", rival=rivals[0].name) if rivals else dict(state="possible", rival=None)


# ------------------------------------------------------------------------------------------------ demonstration scenarios
# Chosen at run time from the cases the engine holds now, by what the engine itself concluded. No case is named here.
def _facts(engine, cid: str) -> dict:
    c, a, asm = engine.cases[cid], engine.alerts[cid], engine.assessments[cid]
    drops = {m.measure: m.change_pct for m in a.measures if m.change_pct <= -10}
    ex = sorted((x for x in asm.explanations if x.status in ("supported", "possible")), key=lambda x: -x.score)
    return dict(cid=cid, case=c, alert=a, asm=asm, drops=drops, live=ex, month=str(a.as_of))


RULES = [  # key, matches(facts), rank(facts) - highest first
    ("payroll_decline", lambda f: "payroll_amount" in f["drops"] and f["asm"].concern in ("high_priority", "early_warning")
        and f["asm"].primary_explanation == "migration_to_other_provider",
        lambda f: (f["asm"].concern == "high_priority", f["asm"].breadth, -f["drops"]["payroll_amount"])),
    ("financing", lambda f: f["asm"].primary_explanation == "financial_distress" and f["asm"].concern in ("high_priority", "early_warning"),
        lambda f: (len(f["drops"]), f["month"])),
    ("benign", lambda f: f["case"].status == "suppressed" and f["asm"].primary_explanation in ("seasonal", "channel_migration", "temporary_disruption"),
        lambda f: (len(f["live"]), f["month"])),
    ("conflicting", lambda f: len(f["live"]) >= 2 and f["live"][0].score - f["live"][1].score <= TIE,
        lambda f: (sum(len(x.evidence_against) for x in f["live"]), f["month"])),
    ("insufficient", lambda f: f["asm"].concern == "inconclusive", lambda f: (f["asm"].primary_explanation == "insufficient_evidence", f["month"])),
    ("multi_product", lambda f: len(f["drops"]) >= 2, lambda f: (f["asm"].concern in ("high_priority", "early_warning"), len(f["drops"]), f["month"])),
]


def scenarios(engine, visible) -> list[dict]:
    """One case per story, only from what the viewer may see: visible(case_id, customer_ref)."""
    if engine.ctx is None:
        return []
    facts = [_facts(engine, cid) for cid, c in engine.cases.items() if cid in engine.assessments and visible(cid, c.customer_id)]
    names = engine.ctx.customers.set_index("customer_id").company_name
    used, out = set(), []
    for key, matches, rank in RULES:
        pool = sorted((f for f in facts if f["cid"] not in used and matches(f)), key=rank, reverse=True)
        if not pool:
            continue
        f = pool[0]
        used.add(f["cid"])
        c = f["case"]
        out.append(dict(key=key, case_id=f["cid"], customer_id=c.customer_id, company_name=str(names.get(c.customer_id, c.customer_id)),
                        concern=c.concern, primary=f["asm"].primary_explanation, data_month=c.data_month,
                        drops=[dict(measure=k, change_pct=v) for k, v in sorted(f["drops"].items(), key=lambda kv: kv[1])[:3]]))
    return out

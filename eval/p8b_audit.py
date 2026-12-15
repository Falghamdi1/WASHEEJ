"""Program Phase 8b: what each evidence tool says when a data source is missing. SYNTHETIC DATA ONLY.

  python -m eval.p8b_audit [--limit-variants N]      # WASHEEJ_AGENT_P8=D audits the Phase 8b fixes

Method and acceptance: deliverables/data_intelligence/29_Phase8b_Audit.md (committed first). Sources are removed from a
copy in memory; no file changes, no hidden label is read. Alerts raised on the full data are kept so runs pair.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

from eval import p8_agent as P
from washeej import config
from washeej.diagnose import diagnose
from washeej.gate import apply_gate
from washeej.context import PRIMARY, SECONDARY
from washeej.report import template_report
from washeej.team.concern import assess
from washeej.team.context import LAG, TeamContext
from washeej.team import monthly as M
from washeej.team.tools import _trigger
from washeej.tools import run_all

DATASET, SEED, MONTHS, PER_MONTH, STOPPED_MONTHS = "team_v41_central_dev1", 20261129, 6, 135, 4
OWN_MEASURE_TOOLS = ("baseline_calendar_check", "sector_compare", "persistence_check")

# source -> (monthly columns removed, value keys that depend on it, alert measures that read it)
SOURCES: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "payroll": (("payroll_employees", "payroll_amount"), ("payroll_employees_now", "payroll_headcount_change_pct"), ("payroll_amount",)),
    "pos": (("pos_volume", "active_pos_terminals"), ("pos_change_pct", "card_sales_total_change_pct", "active_terminals_now"),
            ("pos_volume", "card_sales")),
    "ecommerce": (("ecom_volume",), ("ecom_change_pct", "card_sales_total_change_pct"), ("ecom_volume", "card_sales")),
    "loan_balances": (("loan_outstanding",), ("financing_outstanding_now_sar",), ()),
    "credit_use": (("utilization",), ("credit_limit_use_now_pct",), ()),
    # arrears decide the payroll item's hypothesis and the "with no arrears" repayment sentence
    "arrears": (("dpd_days",), ("max_days_past_due", "financing_outstanding_now_sar", "payroll_headcount_change_pct"), ()),
    "digital": (("digital_logins", "active_users"), ("digital_logins_change_pct",), ("digital_logins",)),
    "failed_txns": (("failed_txn_count",), ("failed_txn_monthly_avg",), ()),
    "own_transfers": (("own_transfer_out_other_banks",),
                      ("own_transfers_other_banks_monthly_avg_sar", "operating_payments_change_pct"), ()),
    "outflows": (("outflow_amount",), ("operating_payments_change_pct",), ()),
    "avg_balance": (("avg_balance",), (), ("avg_balance",)),
    # interactions also carry the renewal note that excuses a repaid or closed facility
    "interactions": ((), ("interactions_last_120_days", "messages_external_offer_or_exit", "pricing_requests", "service_complaints",
                          "management_changes", "distress_messages", "seasonal_explanations", "positive_interactions", "renewal_notes",
                          "service_complaints_120d", "financing_outstanding_now_sar", "closed_products"), ()),
    "product_register": ((), ("closed_products", "products_held"), ()),
    "recorded_headcount": ((), ("recorded_employees",), ()),
    "coverage_table": ((), ("months_checked",), ()),
}
NO_STOPPED = ("product_register", "recorded_headcount", "coverage_table")


def depends(item, source: str, alert) -> bool:
    _, keys, measures = SOURCES[source]
    if item.tool in OWN_MEASURE_TOOLS:
        return _trigger(alert) in measures
    return any(k in item.values for k in keys) or item.values.get("measure") in measures


def classify(full, cut, source: str, alert) -> str | None:
    """Doc 29 section 2, for one tool on one case; None when the tool does not use the source there."""
    with_dep = [e for e in cut if e.available and depends(e, source, alert)]
    if not with_dep and not any(e.available and depends(e, source, alert) for e in full):
        return None
    if with_dep:
        return "states"
    return "unavailable" if any(not e.available for e in cut) else "silent"


def remove(base: TeamContext, source: str, month: pd.Timestamp | None) -> TeamContext:
    """A copy without the source. `month` None: never delivered; otherwise the feed stopped before that alert month."""
    cols = SOURCES[source][0]
    monthly, events, products = base.monthly.copy(), base.events, base.products
    customers, coverage = base.customers, base.coverage
    first = None if month is None else month - pd.DateOffset(months=STOPPED_MONTHS - 1)
    for c in cols:
        monthly.loc[slice(None) if first is None else monthly.month >= first, c] = np.nan
    if source == "interactions":
        events = events.iloc[0:0] if first is None else events[pd.to_datetime(events.event_date) < first]
    elif source == "product_register":
        products = products.iloc[0:0]
    elif source == "recorded_headcount":
        customers = customers.assign(employees_count=np.nan)
    elif source == "coverage_table":
        coverage = None
    return TeamContext.from_frames(base.name, dict(customers=customers, products=products, monthly=monthly, events=events,
                                                   coverage=coverage), run_detection=False, ds_dir=base.ds_dir)


def predict(ctx) -> None:
    """Baselines recomputed from the reduced data. Detection is not rerun: the alerts stay those of the full data."""
    ctx.panel = M.long_panel(ctx.monthly, ctx.products, ctx.coverage)
    pm = M.predict_monthly(ctx.panel, ctx.customers, ctx.mcfg)
    ctx.preds = {PRIMARY: pm[M.PRIMARY_METHOD], SECONDARY: pm[M.SECONDARY_METHOD], LAG: pm[M.LAG_METHOD]}


def new_product_stops(base, source: str, month: pd.Timestamp) -> int:
    """Product-stop signals at `month` that appear only because the feed stopped (the detector reads NaN > 0 as False)."""
    def stops(monthly):
        e = M.product_events(monthly, base.products)
        return set(zip(e.customer_id, e.product_code)) if len(e) else set()
    cut = remove(base, source, month)
    return len(stops(cut.monthly[cut.monthly.month <= month]) - stops(base.monthly[base.monthly.month <= month]))


def investigate(ctx, alert) -> dict:
    items = run_all(ctx, alert)
    dx = diagnose(alert, items)
    g = apply_gate(template_report(alert, dx), dx, alert)
    by_tool: dict[str, list] = {}
    for e in items:
        by_tool.setdefault(e.tool, []).append(e)
    return dict(tools=by_tool, verdict=dx.verdict.value, scope=dx.scope, concern=assess(alert, dx, g.final_report).concern,
                gate=g.passed)


def _key(items) -> list:
    return sorted((e.hypothesis, e.direction, e.strength, e.available, e.text) for e in items)


def sample_alerts(alerts) -> dict[pd.Timestamp, list]:
    by_month: dict[pd.Timestamp, list] = {}
    for a in sorted(alerts, key=lambda a: a.alert_id):
        by_month.setdefault(pd.Timestamp(a.as_of).to_period("M").to_timestamp(), []).append(a)
    full = [m for m in sorted(by_month) if len(by_month[m]) >= 40]
    picked = [full[int(i)] for i in np.linspace(0, len(full) - 1, MONTHS).round()]
    rng = np.random.default_rng(SEED)
    return {m: [by_month[m][i] for i in sorted(rng.permutation(len(by_month[m]))[:PER_MONTH])] for m in picked}


def audit_one(base, sample, full_run, source: str, mode: str) -> dict:
    classes: dict[str, Counter] = {}
    examples: dict[str, str] = {}
    moves, failures, changed_tools = Counter(), Counter(), Counter()
    cases = gate_failed = 0
    verdicts = {}
    ctx = None
    for month, alerts in sample.items():
        if mode == "stopped" or ctx is None:
            ctx = remove(base, source, None if mode == "never" else month)
            try:
                predict(ctx)
            except Exception as e:                      # recorded, never hidden
                failures[f"baselines: {type(e).__name__}: {e}"[:160]] += 1
                ctx.preds = base.preds
        for a in alerts:
            full, cut = full_run[a.alert_id], investigate(ctx, a)
            verdicts[a.alert_id] = cut["verdict"]
            cases += 1
            gate_failed += not cut["gate"]
            for k in ("verdict", "scope", "concern"):
                if full[k] != cut[k]:
                    moves[f"{k}: {full[k]} -> {cut[k]}"] += 1
            for tool in sorted(full["tools"].keys() | cut["tools"].keys()):
                f, c = full["tools"].get(tool, []), cut["tools"].get(tool, [])
                for e in c:
                    if "error" in e.values:
                        failures[f"{tool}: {e.values['error']}"] += 1
                if full["verdict"] != cut["verdict"] and _key(f) != _key(c):
                    changed_tools[tool] += 1
                kind = classify(f, c, source, a)
                if kind is None:
                    continue
                classes.setdefault(tool, Counter())[kind] += 1
                if kind != "unavailable":
                    texts = [e.text for e in c if e.available and (kind == "silent" or depends(e, source, a))]
                    examples.setdefault(f"{tool}|{kind}", texts[0] if texts else "(no item at all)")
    res = dict(source=source, mode=mode, cases=cases, tools={t: dict(c) for t, c in sorted(classes.items())}, examples=examples,
               moves=dict(moves.most_common()), tools_changed_on_cases_with_a_new_verdict=dict(changed_tools.most_common()),
               gate_failed=int(gate_failed), failures=dict(failures), verdicts=verdicts)
    if mode == "stopped" and source in ("payroll", "pos", "loan_balances", "arrears"):
        res["new_product_stop_signals_at_last_month"] = new_product_stops(base, source, max(sample))
    return res


def main() -> None:
    global DATASET
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-variants", type=int)
    ap.add_argument("--sources", nargs="+", choices=SOURCES)        # rerun part of the audit
    ap.add_argument("--dataset", default=DATASET)                    # Stage 4 step 5: validation audit (val2)
    args = ap.parse_args()
    DATASET = args.dataset
    base = TeamContext.load(DATASET)
    sample = sample_alerts(base.alerts)
    full = {a.alert_id: investigate(base, a) for alerts in sample.values() for a in alerts}
    # a control: the copy with nothing removed must reproduce the full run exactly, or no comparison below means anything
    copy = TeamContext.from_frames(base.name, dict(customers=base.customers, products=base.products, monthly=base.monthly.copy(),
                                                   events=base.events, coverage=base.coverage), run_detection=False, ds_dir=base.ds_dir)
    predict(copy)
    for alerts in sample.values():
        for a in alerts:
            r, f = investigate(copy, a), full[a.alert_id]
            assert (r["verdict"], r["scope"], r["concern"]) == (f["verdict"], f["scope"], f["concern"]), a.alert_id
            assert {t: _key(v) for t, v in r["tools"].items()} == {t: _key(v) for t, v in f["tools"].items()}, a.alert_id
    del copy
    print("control identical on", len(full), "cases", flush=True)
    variants = [(s, m) for s in SOURCES for m in ("never", "stopped") if not (m == "stopped" and s in NO_STOPPED)]
    results = []
    switch = os.environ.get("WASHEEJ_AGENT_P8")                   # run with the switch set to audit the fixes
    s4 = os.environ.get("WASHEEJ_AGENT_S4")                       # Program Stage 4 Part M
    out = P.OUT / ("p8b_audit.json" if switch is None and not s4 else
                   f"p8b_audit_{switch}.json" if not s4 else f"p8b_audit_S4{s4}{'_P8' + switch if switch else ''}.json")
    head = dict(label=config.SYNTHETIC_LABEL, switch=os.environ.get("WASHEEJ_AGENT_P8"), switch_s4=s4, dataset=DATASET, months=[str(m.date()) for m in sample],
                cases=len(full), verdicts=dict(Counter(r["verdict"] for r in full.values())), control="identical")
    if DATASET != "team_v41_central_dev1":
        out = out.with_stem(out.stem + "_" + DATASET)
    if args.sources:
        variants = [v for v in variants if v[0] in args.sources]
        out = out.with_stem(out.stem + "_part")
    for source, mode in variants[:args.limit_variants]:
        results.append(audit_one(base, sample, full, source, mode))
        out.write_text(json.dumps(dict(**head, results=results), indent=1, ensure_ascii=False), encoding="utf-8")
        r = results[-1]
        print(source, mode, json.dumps(r["tools"]), "failures", r["failures"], flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

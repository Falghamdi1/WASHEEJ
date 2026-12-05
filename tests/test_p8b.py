"""Program Phase 8b: missing data sources are marked, never read as zero. SYNTHETIC DATA ONLY.
Acceptance: deliverables/data_intelligence/30_Phase8b_Build.md. A small made-up bank of six customers."""
import json

import numpy as np
import pandas as pd
import pytest

from eval import p8_agent as P
from washeej import config, i18n
from washeej.context import PRIMARY, SECONDARY
from washeej.diagnose import diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.schemas import Alert, Report, Statement
from washeej.team import monthly as M
from washeej.team import tools as T
from washeej.team.context import LAG, TeamContext

MONTHS = pd.date_range("2024-01-01", "2025-12-01", freq="MS")
LAST3 = MONTHS[-3:]
FLAT = dict(avg_balance=100_000, inflow_amount=500_000, outflow_amount=400_000, own_transfer_out_other_banks=10_000, payroll_amount=80_000,
            payroll_employees=20, pos_volume=100_000, ecom_volume=50_000, active_pos_terminals=4, loan_outstanding=300_000,
            utilization=0.5, dpd_days=0, digital_logins=200, active_users=6, failed_txn_count=2)
FALL = dict(inflow_amount=200_000.0, payroll_amount=30_000.0, payroll_employees=8.0, pos_volume=30_000.0, ecom_volume=20_000.0,
            loan_outstanding=0.0, utilization=0.0, digital_logins=50.0, avg_balance=40_000.0)


def bank(change=None, missing=(), months=LAST3, headcount=20.0, events=True, register=True):
    """C0 is the customer under test. `change`: C0's values in the last three months. `missing`: columns lost for everyone."""
    cids = [f"C{i}" for i in range(6)]
    mo = pd.DataFrame([dict(customer_id=c, month=m, **{k: float(v) for k, v in FLAT.items()}) for c in cids for m in MONTHS])
    for col, value in (change or {}).items():
        mo.loc[(mo.customer_id == "C0") & mo.month.isin(LAST3), col] = value
    for col in missing:
        mo.loc[mo.month.isin(months), col] = np.nan
    cu = pd.DataFrame(dict(customer_id=cids, sector="retail", employees_count=[headcount] + [20.0] * 5))
    pr = pd.DataFrame([dict(customer_id=c, product_code=p, open_date=pd.Timestamp("2022-01-01"), close_date=pd.NaT)
                       for c in cids for p in ("PAYROLL", "POS", "ECOM", "WCF")])
    ev = pd.DataFrame([dict(event_id=f"E{i}", customer_id=c, event_date=m, intent="routine", status="closed", resolution_days=1.0,
                            renewal_reference=False) for i, (c, m) in enumerate((c, m) for c in cids for m in MONTHS)])
    ctx = TeamContext.from_frames("made_up", dict(customers=cu, monthly=mo, products=pr if register else pr.iloc[0:0],
                                                  events=ev if events else ev.iloc[0:0], coverage=None), run_detection=False)
    ctx.panel = M.long_panel(ctx.monthly, pr, None)
    pm = M.predict_monthly(ctx.panel, ctx.customers, ctx.mcfg)
    ctx.preds = {PRIMARY: pm[M.PRIMARY_METHOD], SECONDARY: pm[M.SECONDARY_METHOD], LAG: pm[M.LAG_METHOD]}
    return ctx


def alert(trigger="inflow_amount"):
    return Alert(alert_id="A1", customer_id="C0", as_of="2025-12-31", window=dict(start="2025-10-01", end="2025-12-31"), detector="d",
                 measures=[], trigger_measure=trigger, anomaly_score=2.0, history_weeks=24)


def run(monkeypatch, tool, ctx, on=True, trigger="inflow_amount"):
    if on:
        monkeypatch.setenv("WASHEEJ_AGENT_P8", "D")
    else:
        monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    return getattr(T, tool)(ctx, alert(trigger))


def said(items):
    return " | ".join(e.text for e in items if e.available)


def marked(items):
    return [e for e in items if not e.available]


@pytest.mark.parametrize("trigger", ["inflow_amount", "pos_volume", "payroll_amount", "digital_logins", "avg_balance"])
@pytest.mark.parametrize("change", [None, FALL, dict(FALL, dpd_days=45.0, utilization=0.9)])
def test_with_every_source_present_the_switch_changes_nothing(monkeypatch, trigger, change):
    ctx = bank(change)
    for tool in T.TEAM_TOOLS:
        off = run(monkeypatch, tool, ctx, on=False, trigger=trigger)
        assert run(monkeypatch, tool, ctx, trigger=trigger) == off, tool


# ---------------------------------------------------------------- F1
def test_calendar_check_works_on_a_card_sales_alert(monkeypatch):
    ctx = bank(FALL)
    with pytest.raises(KeyError):
        run(monkeypatch, "baseline_calendar_check", ctx, on=False, trigger="card_sales")
    assert "Card sales" in said(run(monkeypatch, "baseline_calendar_check", ctx, trigger="card_sales"))


# ---------------------------------------------------------------- F2, F6
@pytest.mark.parametrize("months", [LAST3, MONTHS[-1:], MONTHS])
def test_a_missing_month_is_not_counted_as_zero(monkeypatch, months):
    ctx = bank(missing=["inflow_amount"], months=months)
    for tool in ("baseline_calendar_check", "sector_compare"):
        items = run(monkeypatch, tool, ctx)
        assert not said(items) and marked(items), tool


@pytest.mark.parametrize("months", [LAST3, MONTHS[-1:]])
def test_persistence_does_not_read_a_gap_as_recovery(monkeypatch, months):
    items = run(monkeypatch, "persistence_check", bank(missing=["inflow_amount"], months=months))
    assert not said(items) and marked(items)


def test_a_peer_with_a_missing_month_leaves_the_sector_median(monkeypatch):
    ctx = bank(FALL)
    p = ctx.preds[SECONDARY]
    p.loc[(p.customer_id == "C1") & p.week_start.isin(LAST3[-1:]), "value_sar"] = np.nan
    (item,) = run(monkeypatch, "sector_compare", ctx)
    assert item.values["peers"] == 4 and item.values["sector_median_change_pct"] == 0


# ---------------------------------------------------------------- F3
def test_missing_arrears_are_not_read_as_no_arrears(monkeypatch):
    ctx = bank(FALL, missing=["dpd_days"])
    d = run(monkeypatch, "distress_check", ctx)
    assert not said(d) and marked(d)
    p = run(monkeypatch, "product_usage_check", ctx)
    assert "no arrears" not in said(p) and "Payroll through this bank" not in said(p) and marked(p)


def test_arrears_already_seen_are_still_reported(monkeypatch):
    ctx = bank(dict(FALL, dpd_days=45.0), missing=["dpd_days"], months=MONTHS[-1:])
    assert "45 days past due" in said(run(monkeypatch, "distress_check", ctx))


@pytest.mark.parametrize("change", [dict(dpd_days=45.0), FALL])
def test_missing_credit_use_is_not_stated_as_zero(monkeypatch, change):
    items = run(monkeypatch, "distress_check", bank(change, missing=["utilization"]))
    assert "% used" not in said(items) and "not rising" not in said(items) and marked(items)


def test_arrears_on_time_still_count_when_credit_use_is_missing(monkeypatch):
    """Revision after the audit rerun (doc 30 section 4): dropping this item moved cases to contraction."""
    (item,) = [e for e in run(monkeypatch, "distress_check", bank(FALL, missing=["utilization"])) if e.available]
    assert (item.hypothesis, item.direction, item.strength) == ("contraction", "against", 0.2)
    assert "no sign of arrears" in item.text and "credit" not in item.text and not any("credit" in k for k in item.values)
    assert i18n.has(item.text)


def test_missing_digital_activity_is_marked(monkeypatch):
    items = run(monkeypatch, "engagement_check", bank(FALL, missing=["digital_logins", "active_users"]))
    assert not said(items) and marked(items)


# ---------------------------------------------------------------- F4
@pytest.mark.parametrize("columns", [["payroll_employees", "payroll_amount"], ["pos_volume", "active_pos_terminals"], ["loan_outstanding"]])
def test_a_missing_product_feed_is_marked_and_never_no_drop_off(monkeypatch, columns):
    items = run(monkeypatch, "product_usage_check", bank(missing=columns))
    assert marked(items) and "No product drop-off" not in said(items)


def test_no_channel_claim_without_ecommerce(monkeypatch):
    items = run(monkeypatch, "product_usage_check", bank(dict(pos_volume=30_000.0), missing=["ecom_volume"]))
    assert "POS sales changed" not in said(items) and marked(items)


def test_missing_headcount_does_not_crash_the_tool(monkeypatch):
    items = run(monkeypatch, "product_usage_check", bank(FALL, headcount=np.nan))
    assert "Payroll through this bank now covers 8 employees" in said(items) and "recorded headcount" not in said(items)
    assert any("headcount" in e.text for e in marked(items))


def test_missing_register_is_not_zero_products(monkeypatch):
    items = run(monkeypatch, "product_usage_check", bank(register=False))
    assert marked(items) and "No product drop-off" not in said(items)


# ---------------------------------------------------------------- F5
def test_missing_interactions_are_not_zero_interactions(monkeypatch):
    ctx = bank(dict(loan_outstanding=0.0, failed_txn_count=12.0), events=False)
    i = run(monkeypatch, "interactions_check", ctx)
    assert not said(i) and marked(i)
    s = run(monkeypatch, "service_quality_check", ctx)
    assert "Failed transactions" in said(s) and "complaint(s)" not in said(s) and marked(s)
    assert all("service_complaints_120d" not in e.values for e in s)
    p = run(monkeypatch, "product_usage_check", ctx)
    assert "early full repayment" not in said(p) and marked(p)


def test_a_quiet_customer_is_not_a_missing_feed(monkeypatch):
    ctx = bank()
    ctx.events = ctx.events[ctx.events.customer_id != "C0"]
    assert "No recorded interactions" in said(run(monkeypatch, "interactions_check", ctx))


# ---------------------------------------------------------------- new sentences: Arabic, gate, T4
SCENARIOS = [dict(change=FALL, missing=["dpd_days"]), dict(change=dict(dpd_days=45.0), missing=["utilization"]),
             dict(change=FALL, missing=["digital_logins", "payroll_employees", "pos_volume", "loan_outstanding", "inflow_amount"]),
             dict(change=dict(pos_volume=30_000.0), missing=["ecom_volume"]), dict(change=FALL, headcount=np.nan, register=False),
             dict(change=dict(failed_txn_count=12.0), events=False), dict(change=dict(failed_txn_count=2.0), events=False)]


@pytest.mark.parametrize("kw", SCENARIOS)
def test_every_sentence_has_arabic_and_the_template_report_passes_the_gate(monkeypatch, kw):
    ctx = bank(**kw)
    items = [e for tool in T.TEAM_TOOLS for e in run(monkeypatch, tool, ctx)]
    untranslated = [e.text for e in items if not i18n.has(e.text)]
    assert not untranslated
    a = alert()
    dx = diagnose(a, items)
    assert apply_gate(template_report(a, dx), dx, a).failures == []


@pytest.mark.parametrize("claim", ["Payroll through this bank rose 60%.", "ارتفعت الرواتب بنسبة %60."])
def test_a_false_direction_on_a_changed_item_is_still_blocked(monkeypatch, claim):
    items = run(monkeypatch, "product_usage_check", bank(FALL, headcount=np.nan))
    (payroll,) = [e for e in items if e.available and "payroll_headcount_change_pct" in e.values and e.direction == "for"]
    assert payroll.values["payroll_headcount_change_pct"] == -60
    a = alert()
    dx = diagnose(a, items)
    base = template_report(a, dx)
    bad = Report(**{**base.model_dump(), "statements": [Statement(text=claim, kind="fact", evidence_ids=[payroll.evidence_id])]})
    assert any("opposite direction" in f for f in apply_gate(bad, dx, a).failures)


def test_weekly_output_is_unchanged_with_the_switch_on(monkeypatch):
    if not (config.SYNTH / "dev").exists():
        pytest.skip("dataset dev is not on this machine")
    monkeypatch.setenv("WASHEEJ_AGENT_P8", "D")
    assert P.fingerprint("dev") == json.loads(P.FINGERPRINTS.read_text(encoding="utf-8"))["dev"]


def test_the_template_says_a_repeated_finding_once_and_cites_every_source(monkeypatch):
    """Several tools can report the same data gap word for word; gate rule 8 rejects repetition, so the template
    states it once with all the evidence ids (seen on 49 of 5,652 team_v41_central_val1 alerts, 5 Dec 2026)."""
    ctx = bank(**SCENARIOS[0])
    items = [e for tool in T.TEAM_TOOLS for e in run(monkeypatch, tool, ctx, on=False)]
    a = alert()
    dx = diagnose(a, items)
    first = next(e for e in dx.evidence if e.available)
    twin = first.model_copy(update={"evidence_id": first.evidence_id + "-TWIN"})
    dx = dx.model_copy(update={"evidence": [first, twin] + [e for e in dx.evidence if e is not first]})
    r = template_report(a, dx)
    said = [s for s in r.statements if s.text == first.text]
    assert len(said) == 1 and said[0].evidence_ids == [first.evidence_id, twin.evidence_id]
    assert apply_gate(r, dx, a).failures == []

"""Phase 3 acceptance tests: diagnosis verdicts on fixtures A/B/C, INCONCLUSIVE on low margin, and the
evidence gate blocking fabricated numbers, missing evidence, verdict overrides and forbidden claims."""
from datetime import date

import pytest

from washeej.diagnose import diagnose
from washeej.gate import apply_gate, check
from washeej.report import template_report
from washeej.schemas import Alert, EvidenceItem, MeasureChange, Report, Statement, Verdict, Window


def _alert(trigger="collections_total"):
    return Alert(alert_id="AL-00001", customer_id="C-0001", as_of=date(2025, 1, 4),
                 window=Window(start=date(2024, 11, 10), end=date(2025, 1, 4)), detector="t",
                 measures=[MeasureChange(measure="collections_total", actual_sar=620000, expected_sar=1000000,
                                         lower_band_sar=850000, change_pct=-38.0, weeks_below_band=7, weeks_in_window=8)],
                 trigger_measure=trigger, anomaly_score=2.4, history_weeks=156)


def ev(i, tool, h, d, s, values, text, available=True):
    return EvidenceItem(evidence_id=i, tool=tool, hypothesis=h, direction=d, strength=s, values=values, text=text, available=available)


A_SEASONAL = [
    ev("BAS-1", "baseline_calendar_check", "seasonal", "for", 0.8, {"change_vs_calendar_expected_pct": -4.0, "hijri_events_in_window": "ramadan"},
       "Collections are -4.0% against the calendar-aware expected range (Hijri events in window: ramadan)."),
    ev("SEC-1", "sector_compare", "seasonal", "for", 0.5, {"customer_change_pct": -4.0, "sector_median_change_pct": -3.0},
       "The customer (-4.0%) moves with its sector (median -3.0%)."),
]
B_CONTRACTION = [
    ev("INF-1", "inflow_outflow_compare", "contraction", "for", 0.8, {"money_in_change_pct": -30.0, "money_out_change_pct": -27.5},
       "Money in changed -30.0% and operating payments changed -27.5%."),
    ev("INF-2", "inflow_outflow_compare", "deterioration", "against", 0.48, {"money_out_change_pct": -27.5}, "Operating payments fell too (-27.5%)."),
    ev("COU-1", "counterparty_check", "contraction", "for", 0.4, {"remaining_payers_change_pct": -28.0}, "Payers who still pay are at -28.0%."),
    ev("BAS-1", "baseline_calendar_check", "seasonal", "against", 0.6, {"change_vs_calendar_expected_pct": -30.0}, "Collections are -30.0% against expected."),
]
C_DETERIORATION = [
    ev("INF-1", "inflow_outflow_compare", "deterioration", "for", 0.8, {"money_in_change_pct": -38.0, "money_out_change_pct": -2.1},
       "Money in changed -38.0% while operating payments changed -2.1%."),
    ev("INF-2", "inflow_outflow_compare", "contraction", "against", 0.48, {"money_out_change_pct": -2.1}, "Operating payments held up (-2.1%)."),
    ev("TRA-1", "transfer_destination_check", "deterioration", "for", 0.7, {"window_weekly_avg_sar": 42000, "baseline_weekly_avg_sar": 9000},
       "Transfers to the customer's own accounts at other banks average SAR 42,000 a week vs SAR 9,000."),
    ev("BAS-1", "baseline_calendar_check", "seasonal", "against", 0.8, {"change_vs_calendar_expected_pct": -38.0}, "Collections are -38.0% against expected."),
]
MIXED = [
    ev("INF-1", "inflow_outflow_compare", "contraction", "for", 0.4, {"money_in_change_pct": -20.0}, "Money in changed -20.0%."),
    ev("TRA-1", "transfer_destination_check", "deterioration", "for", 0.45, {"ratio_to_baseline": 1.6}, "Transfers are 1.6 times the baseline."),
    ev("CNT-1", "counterparty_check", "deterioration", "neutral", 0, {}, "Too few recurring payers to assess payer loss.", available=False),
]


@pytest.mark.parametrize("evidence,expected", [(A_SEASONAL, Verdict.SEASONAL), (B_CONTRACTION, Verdict.CONTRACTION),
                                               (C_DETERIORATION, Verdict.DETERIORATION), (MIXED, Verdict.INCONCLUSIVE)])
def test_fixture_verdicts_and_template_passes_gate(evidence, expected):
    a = _alert()
    dx = diagnose(a, evidence)
    assert dx.verdict == expected
    g = apply_gate(template_report(a, dx), dx, a)
    assert g.passed, g.failures
    assert g.final_report.verdict == expected


def test_inconclusive_lists_missing_evidence():
    dx = diagnose(_alert(), MIXED)
    assert dx.verdict == Verdict.INCONCLUSIVE and dx.confidence == "n/a"
    assert any("recurring payers" in m for m in dx.missing_evidence)
    assert any("other banks" in m for m in dx.missing_evidence)


def _report(dx, statements, verdict=None, action=None, headline="Possible relationship deterioration"):
    return Report(alert_id="AL-00001", customer_id="C-0001", verdict=verdict or dx.verdict, confidence=dx.confidence,
                  headline=headline, statements=statements, missing_evidence=[], recommended_action_id=action or "PB-DET-01",
                  next_investigation="Review service quality", generated_by="llm")


@pytest.fixture
def det():
    return _alert(), diagnose(_alert(), C_DETERIORATION)


def test_gate_passes_faithful_llm_style_report(det):
    a, dx = det
    r = _report(dx, [Statement(text="Collections fell 38% while payments changed only 2.1%.", kind="fact", evidence_ids=["INF-1"]),
                     Statement(text="Weekly transfers to the customer's own accounts at other banks reached SAR 42,000.", kind="fact",
                               evidence_ids=["TRA-1"]),
                     Statement(text="The customer may be routing collections elsewhere.", kind="assumption", evidence_ids=["INF-1", "TRA-1"])])
    assert check(r, dx, a) == []


def test_gate_blocks_fabricated_number(det):
    a, dx = det
    r = _report(dx, [Statement(text="Collections fell 55% in eight weeks.", kind="fact", evidence_ids=["INF-1"])])
    g = apply_gate(r, dx, a)
    assert not g.passed and any("number 55" in f for f in g.failures)
    assert g.final_report.verdict == Verdict.INCONCLUSIVE and g.downgraded


def test_gate_blocks_number_from_uncited_evidence(det):
    a, dx = det
    r = _report(dx, [Statement(text="Transfers reached SAR 42,000 a week.", kind="fact", evidence_ids=["INF-1"])])
    assert any("42000" in f for f in check(r, dx, a))


def test_gate_blocks_fact_without_evidence_and_unknown_ids(det):
    a, dx = det
    r = _report(dx, [Statement(text="The customer is unhappy with pricing.", kind="fact", evidence_ids=[]),
                     Statement(text="Money in fell.", kind="fact", evidence_ids=["XYZ-9"])])
    f = check(r, dx, a)
    assert any("fact without evidence" in x for x in f) and any("unknown evidence" in x for x in f)


def test_gate_blocks_verdict_override_and_wrong_action():
    a = _alert()
    dx = diagnose(a, MIXED)                                                # deterministic: inconclusive
    r = _report(dx, [], verdict=Verdict.DETERIORATION, action="PB-DET-01")
    f = check(r, dx, a)
    assert any("differs from the deterministic diagnosis" in x for x in f)
    r2 = _report(dx, [], verdict=Verdict.INCONCLUSIVE, action="PB-DET-01")
    assert any("not in the playbook" in x for x in check(r2, dx, a))


@pytest.mark.parametrize("text,fragment", [
    ("The customer moved its collections to a competitor.", "competitor"),
    ("Account A-0001-01 shows lower inflows.", "raw identifier"),
    ("Payments go to SA0380000000608010167519 now.", "raw identifier"),
    ("There is a high probability the customer will leave.", "forbidden"),
])
def test_gate_blocks_forbidden_content(det, text, fragment):
    a, dx = det
    r = _report(dx, [Statement(text=text, kind="assumption", evidence_ids=["INF-1"])])
    assert any(fragment in x for x in check(r, dx, a))


def test_gate_other_bank_fact_needs_transfer_evidence(det):
    a, dx = det
    r = _report(dx, [Statement(text="Money is moving to another bank.", kind="fact", evidence_ids=["INF-1"])])
    assert any("another bank" in x for x in check(r, dx, a))


def test_gate_blocks_invented_date(det):
    a, dx = det
    r = _report(dx, [Statement(text="Payroll stopped on 2025-01-02.", kind="fact", evidence_ids=["INF-1"])])
    assert any("date 2025-01-02" in x for x in check(r, dx, a))


def test_gate_blocks_number_in_headline(det):
    a, dx = det
    r = _report(dx, [], headline="Collections down 61%")
    assert any("headline: number 61" in x for x in check(r, dx, a))


def test_gate_accepts_alert_window_dates(det):
    a, dx = det
    r = _report(dx, [Statement(text="Collections fell 38% between 2024-11-10 and 2025-01-04.", kind="fact", evidence_ids=["INF-1"])],
                headline="Possible deterioration from 2024-11-10")
    assert check(r, dx, a) == []


def test_gate_blocks_wrong_direction(det):
    a, dx = det
    up = _report(dx, [Statement(text="Collections rose 38% in the window.", kind="fact", evidence_ids=["INF-1"])])
    assert any("opposite direction" in f for f in check(up, dx, a))
    down = _report(dx, [Statement(text="Collections fell 38% in the window.", kind="fact", evidence_ids=["INF-1"])])
    assert check(down, dx, a) == []


def test_gate_other_bank_needs_transfer_evidence_in_any_text():
    a = _alert()
    dx = diagnose(a, B_CONTRACTION)                                  # no transfer-destination evidence at all
    r = Report(alert_id=a.alert_id, customer_id=a.customer_id, verdict=dx.verdict, confidence=dx.confidence,
               headline="Business moving to another bank",
               statements=[Statement(text="The customer may be moving to another bank.", kind="assumption", evidence_ids=["INF-1"])],
               missing_evidence=[], recommended_action_id="PB-CON-01", next_investigation="Check activity at the other bank",
               generated_by="llm")
    f = check(r, dx, a)
    assert any(x.startswith("headline: mentions another bank") for x in f)
    assert any(x.startswith("statement 0: mentions another bank") for x in f)
    assert any(x.startswith("next investigation: mentions another bank") for x in f)


@pytest.mark.parametrize("text", ["The customer moved to a rival bank.", "The customer is leaving.", "High churn risk."])
def test_gate_blocks_more_forbidden_claims(det, text):
    a, dx = det
    r = _report(dx, [Statement(text=text, kind="assumption", evidence_ids=["INF-1"])])
    assert any("forbidden claim" in x for x in check(r, dx, a))

"""Guards for local-model reports, written after the demo on SYNTHETIC case ALM-00044 (28 Nov 2026): the Arabic headline
said the relationship was improving on a deterioration case, one sentence appeared 7 times, and the gate passed it.
Scripted mock backend: no network, no model."""
import pytest

from tests.test_agent import GOOD_DET, _run
from tests.test_diagnosis_gate import C_DETERIORATION, _alert
from washeej.diagnose import diagnose
from washeej.gate import check
from washeej.i18n import tr
from washeej.report import template_report
from washeej.schemas import Report, Statement, Verdict

BAD_HEAD_AR = "التحسن في العلاقة مع العميل يسير ببطء"
SENTENCE_AR = "التحويلات الأسبوعية إلى حسابات العميل في البنوك الأخرى تبلغ 42,000 ريال."
REPEATED = dict(GOOD_DET, headline=BAD_HEAD_AR,
                statements=[{"text": SENTENCE_AR, "kind": "fact", "evidence_ids": ["TRA-1"]}] * 7)


def _template_head():
    a = _alert()
    return template_report(a, diagnose(a, C_DETERIORATION)).headline


def test_model_headline_is_replaced_by_the_fixed_headline():
    inv, _ = _run([["inflow_outflow_compare"], dict(GOOD_DET, headline="The relationship is improving")])
    assert inv.gate.passed, inv.first_attempt_failures
    assert inv.report.headline == _template_head()


def test_arabic_report_gets_the_arabic_fixed_headline():
    inv, _ = _run([["inflow_outflow_compare"], dict(GOOD_DET, headline=BAD_HEAD_AR)], language="ar")
    assert inv.gate.passed, inv.first_attempt_failures
    assert inv.report.headline == tr(_template_head()) != _template_head()
    assert "التحسن" not in inv.report.headline


def test_abstention_gets_the_inconclusive_headline():
    abst = dict(GOOD_DET, verdict="inconclusive", headline="All is well")
    inv, _ = _run([[], abst])
    assert inv.gate.passed, inv.first_attempt_failures
    assert inv.report.headline.startswith("Inconclusive: more evidence needed")


def test_the_observed_repeated_report_is_blocked():
    inv, be = _run([["transfer_destination_check"], REPEATED, REPEATED], language="ar")
    assert not inv.gate.passed and inv.gate.downgraded and inv.report.verdict == Verdict.INCONCLUSIVE
    assert any("repeats statement 0" in f for f in inv.first_attempt_failures)
    assert "repeats statement 0" in be.calls[2]["messages"][-1]["content"]


def test_one_retry_can_remove_the_repeats():
    inv, _ = _run([["transfer_destination_check"], REPEATED, GOOD_DET])
    assert inv.gate.passed and inv.attempts == 2


def _report(dx, texts, headline="Possible relationship deterioration", verdict=None):
    a = _alert()
    return Report(alert_id=a.alert_id, customer_id=a.customer_id, verdict=verdict or dx.verdict, confidence=dx.confidence,
                  headline=headline, statements=[Statement(text=t, kind="assumption") for t in texts], missing_evidence=[],
                  recommended_action_id="PB-DET-01", next_investigation="x", generated_by="llm")


def test_spacing_and_arabic_digits_do_not_hide_a_repeat():
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    r = _report(dx, ["انخفضت التحصيلات ٣٨٪.", "انخفضت  التحصيلات 38٪. "])
    assert any("repeats statement 0" in f for f in check(r, dx, a))


def test_different_statements_are_not_repeats():
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    assert not any("repeats" in f for f in check(_report(dx, ["The cause is not known.", "The scope is not known."]), dx, a))


@pytest.mark.parametrize("head", ["Seasonal movement, no action needed", "Likely business contraction",
                                  "Possible relationship deterioration", "Inconclusive: more evidence needed"])
def test_fixed_headlines_pass_the_gate_in_both_languages(head):
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    for h in (head + " (relationship-wide)", tr(head + " (relationship-wide)")):
        assert not [f for f in check(_report(dx, [], headline=h), dx, a) if f.startswith("headline")]

"""End-to-end on a small SYNTHETIC ledger: generate -> validate -> detect -> evidence -> diagnose ->
template report -> gate. Every report must pass the gate, and a failing tool must become missing evidence."""
import pytest

from washeej.context import DataContext
from washeej.diagnose import diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.tools import run_all


@pytest.fixture(scope="module")
def ctx(small_ctx):
    return small_ctx


def test_every_alert_produces_a_gated_report(ctx):
    assert ctx.alerts, "expected at least one alert on 60 synthetic customers"
    for a in ctx.alerts:
        ev = run_all(ctx, a)
        assert ev and len({e.evidence_id for e in ev}) == len(ev)
        dx = diagnose(a, ev)
        g = apply_gate(template_report(a, dx), dx, a)
        assert g.passed, (a.alert_id, g.failures)
        assert g.final_report.verdict == dx.verdict
        assert g.final_report.synthetic_data and g.final_report.human_review_required


def test_failing_tool_becomes_missing_evidence(ctx):
    a = ctx.alerts[0]
    saved = ctx.preds
    ctx.preds = {}                       # every tool that needs the baselines will raise
    try:
        ev = run_all(ctx, a)
    finally:
        ctx.preds = saved
    broken = [e for e in ev if e.evidence_id.endswith("-ERR")]
    assert broken and all(not e.available for e in broken)
    dx = diagnose(a, ev)
    assert any("failed" in m for m in dx.missing_evidence)
    assert apply_gate(template_report(a, dx), dx, a).passed

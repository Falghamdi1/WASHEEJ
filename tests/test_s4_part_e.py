"""Program Stage 4 Part E (evidence types), written before the build. SYNTHETIC DATA.
Protocol: docs/program/17_Stage4_Protocol.md section 4 Part E and section 6 (approved 14 Dec 2026).

Types: supporting, contradicting, neutral, missing, unreliable, "unavailable: tool error". "Delayed" is not built: the
public coverage table (generator v3.1) only says received or missing, so "not yet received" cannot be shown.
Order: tool error > missing > unreliable > direction. Part E types and limits claims; it never changes a score.
"""
import pytest

from eval import s4_agent as S
from washeej.schemas import EvidenceItem


def _e(eid="X-1", tool="inflow_outflow_compare", direction="for", available=True, hypothesis="deterioration", **values):
    return EvidenceItem(evidence_id=eid, tool=tool, hypothesis=hypothesis, direction=direction, strength=0.0 if direction == "neutral" else 0.5,
                        values=values, text="t", available=available)


COV_GAP = _e("DAT-1", "data_coverage_check", "against", months_not_received=2, months_checked=9, affected_months="2025-03, 2025-04")
COV_OK = _e("DAT-1", "data_coverage_check", "neutral", hypothesis="none", months_not_received=0, months_checked=9)


@pytest.fixture
def T():
    from washeej import evidence_types
    return evidence_types


def test_types_and_their_order(T):
    err = _e("SEA-ERR", "sector_compare", "neutral", available=False, hypothesis="none", error="KeyError")
    miss = _e("PRO-3", "product_usage_check", "neutral", available=False)
    sup, con, neu = _e(money_in_change_pct=-40.0), _e("X-2", direction="against", money_in_change_pct=-40.0), \
        _e("X-3", direction="neutral", hypothesis="none", money_in_change_pct=-2.0)
    notes = _e("PRO-9", "product_usage_check", renewal_notes=1)                   # from interactions, not the monthly table
    talk = _e("INT-1", "interactions_check", interactions_last_120_days=3)
    clean = [COV_OK, err, miss, sup, con, neu, notes, talk]
    assert T.types_for(clean) == ["neutral", "unavailable: tool error", "missing", "supporting", "contradicting", "neutral",
                                  "supporting", "supporting"]
    gap = [COV_GAP, err, miss, sup, con, neu, notes, talk]
    assert T.types_for(gap) == ["contradicting", "unavailable: tool error", "missing", "unreliable", "unreliable", "unreliable",
                                "supporting", "supporting"]
    assert set(T.TYPES) == {"supporting", "contradicting", "neutral", "missing", "unreliable", "unavailable: tool error"}


def test_last_year_figures_are_unreliable_when_a_last_year_month_is_missing(T):
    cov = _e("DAT-1", "data_coverage_check", "neutral", hypothesis="none", months_not_received=0, months_checked=9,
             last_year_months_not_received=1)
    yoy = _e("BAS-3", "baseline_calendar_check", "for", hypothesis="seasonal", change_vs_same_months_last_year_pct=-4.0)
    lvl = _e("SEC-1", "sector_compare", "for", hypothesis="seasonal", customer_change_pct=-20.0)
    assert T.types_for([cov, yoy, lvl]) == ["neutral", "unreliable", "supporting"]


def test_gate_stops_a_draft_citing_unreliable_or_tool_error_evidence(monkeypatch):
    from washeej.gate import check
    from washeej.schemas import Statement
    hs = S.hosts()
    a, dx = hs["deterioration"]
    bad = _e("INF-9", "inflow_outflow_compare", "for", money_in_change_pct=-100.0)
    dx2 = dx.model_copy(update={"evidence": list(dx.evidence) + [COV_GAP, bad]})
    from washeej.report import template_report
    rep = template_report(a, dx).model_copy(update={"statements": [
        Statement(text="Money in fell 100%.", kind="fact", evidence_ids=["INF-9"])]})
    monkeypatch.delenv(S.SWITCH, raising=False)
    assert not [f for f in check(rep, dx2, a) if "E claim" in f]
    monkeypatch.setenv(S.SWITCH, "E")
    assert [f for f in check(rep, dx2, a) if "E claim" in f]


def test_short_history_and_no_coverage_table_are_missing(T):
    short = _e("BAS-2", "baseline_calendar_check", "neutral", available=False, hypothesis="seasonal", history_months=10)
    nocov = _e("DAT-1", "data_coverage_check", "neutral", available=False, hypothesis="none")
    assert T.types_for([short, nocov]) == ["missing", "missing"]


def test_scores_never_change(monkeypatch):
    from washeej.diagnose import diagnose
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(S.NAMES["dev"][0])
    alerts = sorted(ctx.alerts, key=lambda a: a.alert_id)[:60]
    monkeypatch.delenv(S.SWITCH, raising=False)
    off = [diagnose(a, run_all(ctx, a)).hypotheses for a in alerts]
    monkeypatch.setenv(S.SWITCH, "E")
    assert [diagnose(a, run_all(ctx, a)).hypotheses for a in alerts] == off


def test_no_claim_from_unreliable_or_tool_error_items(monkeypatch, T):
    from washeej.diagnose import diagnose
    from washeej.report import template_report
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    monkeypatch.setenv(S.SWITCH, "E")
    ctx = TeamContext.load(S.NAMES["dev"][0])
    seen = 0
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        dx = diagnose(a, run_all(ctx, a))
        ty = dict(zip([e.evidence_id for e in dx.evidence], T.types_for(dx.evidence)))
        bad = {i for i, t in ty.items() if t in ("unreliable", "unavailable: tool error")}
        if not bad:
            continue
        seen += 1
        rep = template_report(a, dx)
        assert not [s.text for s in rep.statements if set(s.evidence_ids) & bad], a.alert_id
        if seen >= 25:
            break
    assert seen >= 5, "dev1 should have alerts reading a month not received"


@pytest.mark.parametrize("name", ["team_v1"])
def test_identical_when_nothing_is_flagged(name, monkeypatch, T):
    """team_v1 has no coverage table, so nothing is flagged: switch E changes nothing, except on alerts with a tool error
    (9 of 200 at the start commit: the calendar check raises KeyError), whose missing-evidence line now says "tool error"
    and nothing else changes. Those alerts are reported separately (protocol Part E)."""
    from washeej.diagnose import diagnose
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(name)
    errs = 0
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        ev = run_all(ctx, a)
        out = {}
        for sw in (None, "E"):
            if sw:
                monkeypatch.setenv(S.SWITCH, sw)
            else:
                monkeypatch.delenv(S.SWITCH, raising=False)
            dx = diagnose(a, ev)
            r = template_report(a, dx)
            s = assess(a, dx, r)
            out[sw] = (dx.model_dump(), r.model_dump(), s.concern, s.primary_explanation, s.questions_checked)
        if "unavailable: tool error" not in T.types_for(ev):
            assert out[None] == out["E"], a.alert_id
            continue
        errs += 1
        off, on = out[None], out["E"]
        assert off[2:] == on[2:] and off[0]["hypotheses"] == on[0]["hypotheses"] and off[0]["verdict"] == on[0]["verdict"]
        changed = set(off[0]["missing_evidence"]) ^ set(on[0]["missing_evidence"])
        assert changed and all(m.startswith("Tool ") for m in changed), (a.alert_id, changed)
    assert errs == 9

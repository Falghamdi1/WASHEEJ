"""Program Stage 4 Part M: missing sources never read as zero (docs/program/17_Stage4_Protocol.md section 4, Part M).

F2 to F6 of Phase 8b without F1, plus the missing-source rule the user chose under D3 (14 Dec 2026): C, worst case
(deliverables/data_intelligence/31_Phase8b_Missing_Source_Rule.md). Behind WASHEEJ_AGENT_S4=M; off changes nothing.
SYNTHETIC DATA ONLY.
"""
from __future__ import annotations

import pytest

from washeej import s4
from washeej.schemas import EvidenceItem, Verdict

DEV1 = "team_v41_central_dev1"


@pytest.fixture()
def MS():
    import washeej.missing_source as MS
    return MS


def _e(eid, tool, hyp, direction, strength, available=True, **values):
    return EvidenceItem(evidence_id=eid, tool=tool, hypothesis=hyp, direction=direction, strength=strength, values=values,
                        text=f"{tool} item {eid}.", available=available)


def _alert():
    from washeej.team.context import TeamContext
    return sorted(TeamContext.load("team_v1").alerts, key=lambda a: a.alert_id)[0]


def _seasonal_case(missing_kind=None):
    """A seasonal verdict whose calendar check is either present or not received."""
    ev = [_e("SEC-1", "sector_compare", "seasonal", "for", 0.8, customer_change_pct=-20.0)]
    ev.append(_e("PER-1", "persistence_check", "seasonal", "for", 0.6, last_month_z=-0.2))
    if missing_kind:
        ev.append(EvidenceItem(evidence_id="BAS-1", tool="baseline_calendar_check", hypothesis="seasonal", direction="neutral",
                               strength=0, values={"missing_source": missing_kind}, text="Money in was not received.", available=False))
    else:
        ev.append(EvidenceItem(evidence_id="BAS-1", tool="baseline_calendar_check", hypothesis="seasonal", direction="neutral",
                               strength=0, values={}, text="No expected range for money in yet (short history).", available=False))
    return ev


def test_rule_c_table_is_the_simulated_table(MS):
    from eval import p8b_rule_sim as R
    assert MS.AGAINST_AT_MOST == R.AGAINST_AT_MOST


def test_rule_c_withholds_a_verdict_a_lost_source_could_have_overturned(monkeypatch, MS):
    from washeej.diagnose import diagnose
    a = _alert()
    monkeypatch.delenv(s4.SWITCH, raising=False)
    off = diagnose(a, _seasonal_case("baseline_calendar_check"))
    assert off.verdict == Verdict.SEASONAL
    monkeypatch.setenv(s4.SWITCH, "M")
    on = diagnose(a, _seasonal_case("baseline_calendar_check"))
    assert on.verdict == Verdict.INCONCLUSIVE and on.confidence == "n/a" and on.scope == "n/a"
    assert [h.model_dump() for h in on.hypotheses] == [h.model_dump() for h in off.hypotheses]      # scores unchanged
    assert MS.WITHHELD_LINE in on.missing_evidence and not any(ch.isdigit() for ch in MS.WITHHELD_LINE)


def test_rule_c_ignores_short_history_and_sources_that_count_nothing(monkeypatch):
    from washeej.diagnose import diagnose
    a = _alert()
    monkeypatch.setenv(s4.SWITCH, "M")
    assert diagnose(a, _seasonal_case(None)).verdict == Verdict.SEASONAL                # short history: not a missing source
    assert diagnose(a, _seasonal_case("usage:other")).verdict == Verdict.SEASONAL       # no bound for that check


def test_f1_stays_with_the_phase8_switch_only(monkeypatch):
    """Part M is F2 to F6 without F1: with M alone the calendar check is unchanged on card-sales alerts."""
    from washeej.team import tools as TT
    monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    monkeypatch.setenv(s4.SWITCH, "M")
    assert TT._gaps_on() and not TT._f1_on()
    monkeypatch.delenv(s4.SWITCH, raising=False)
    monkeypatch.setenv("WASHEEJ_AGENT_P8", "D")
    assert TT._gaps_on() and TT._f1_on()


def test_no_missing_source_marker_without_switch_m(monkeypatch):
    """Switch P8=D keeps its own output: the marker is written only with M."""
    from eval import p8b_audit as B
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    base = TeamContext.load(DEV1)
    ctx = B.remove(base, "arrears", None)
    B.predict(ctx)
    alerts = sorted(base.alerts, key=lambda a: a.alert_id)[:40]
    monkeypatch.delenv(s4.SWITCH, raising=False)
    monkeypatch.setenv("WASHEEJ_AGENT_P8", "D")
    assert not any("missing_source" in e.values for a in alerts for e in run_all(ctx, a))
    monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    monkeypatch.setenv(s4.SWITCH, "M")
    kinds = {e.values.get("missing_source") for a in alerts for e in run_all(ctx, a) if not e.available}
    assert {"usage:arrears", "distress:arrears"} & kinds


@pytest.mark.parametrize("source,tool,kind", [("outflows", "inflow_outflow_compare", "inflow_outflow_compare"),
                                              ("own_transfers", "transfer_destination_check", "transfer_destination_check"),
                                              ("failed_txns", "service_quality_check", "service:failed_txns")])
def test_three_tools_say_not_received_for_a_missing_feed(source, tool, kind, monkeypatch):
    """Doc 31 section 1: these said "short history" or "no baseline" for a feed that did not arrive."""
    from eval import p8b_audit as B
    from washeej.i18n import tr
    from washeej.team.context import TeamContext
    from washeej.team.tools import TEAM_TOOLS
    base = TeamContext.load(DEV1)
    ctx = B.remove(base, source, None)
    monkeypatch.setenv(s4.SWITCH, "M")
    alerts = sorted(base.alerts, key=lambda a: a.alert_id)[:30]
    items = [e for a in alerts for e in TEAM_TOOLS[tool](ctx, a)]
    marked = [e for e in items if e.values.get("missing_source") == kind]
    assert marked and all(not e.available and "not received" in e.text for e in marked)
    assert not [e for e in items if e.available and e.direction != "neutral" and e.hypothesis != "none"
                and source == "failed_txns" and "failed_txn_monthly_avg" in e.values]
    assert all(tr(e.text) != e.text for e in marked)


def test_new_texts_have_arabic(MS):
    from washeej.i18n import tr
    from washeej.team.tools import NO_REGISTER
    assert tr(MS.WITHHELD_LINE) != MS.WITHHELD_LINE and tr(NO_REGISTER) != NO_REGISTER


def test_no_register_marks_the_expected_level_checks(monkeypatch):
    """Without the product register no expected level exists: the calendar, sector and persistence checks say the
    register was not received (marked), not "short history" (found by the agreement check, 14 Dec 2026)."""
    from eval import p8b_audit as B
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    base = TeamContext.load(DEV1)
    ctx = B.remove(base, "product_register", None)
    B.predict(ctx)
    monkeypatch.setenv(s4.SWITCH, "M")
    a = next(a for a in base.alerts if a.alert_id == "ALM-04518")
    kinds = {e.values.get("missing_source") for e in run_all(ctx, a) if not e.available}
    assert {"baseline_calendar_check", "sector_compare", "persistence_check"} <= kinds

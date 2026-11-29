"""The case "story" block (chart + headline figures) and the demonstration scenarios. SYNTHETIC DATA.

The figures on screen must be the same ones the evidence uses: chart months add up to the alert's totals, and the headcount
equals what the product-usage evidence reports.
"""
import pytest

from washeej import config

HAS_V1 = (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists()
pytestmark = pytest.mark.skipif(not HAS_V1, reason="team_v1 not loaded")


@pytest.fixture(scope="module")
def engine():
    from washeej.live.engine import Engine
    e = Engine("team_v1")
    e.run_until("2026-01-02")
    return e


def story(e, cid):
    from washeej.api.story import story_block
    return story_block(e.ctx, e.alerts[cid], e.investigations[cid].diagnosis.evidence)


def test_chart_months_add_up_to_the_alert_totals_for_every_case(engine):
    for cid, a in engine.alerts.items():
        s = story(engine, cid)
        m = next((x for x in a.measures if x.measure == s["measure"]), None)
        window = [p for p in s["points"] if p["in_window"]]
        assert s["points"][-1]["month"][:7] == str(a.as_of)[:7], cid          # nothing after the case month
        if m is not None:
            assert abs(sum(p["actual"] or 0 for p in window) - m.actual_sar) < 1, cid
            assert s["window"]["actual_total"] == m.actual_sar and s["window"]["expected_total"] == m.expected_sar
            assert s["window"]["change_pct"] == m.change_pct
            assert abs(sum(p["expected"] for p in window) - m.expected_sar) < 1, cid


def test_headcount_is_the_same_figure_the_evidence_uses(engine):
    seen = 0
    for cid, a in engine.alerts.items():
        pro = next((x for x in engine.investigations[cid].diagnosis.evidence if x.available and "payroll_employees_now" in x.values), None)
        if pro is None:
            continue
        seen += 1
        emp = story(engine, cid)["employees"]
        assert emp["now"] == pro.values["payroll_employees_now"] and emp["usual"] == pro.values["payroll_employees_usual"]
        assert emp["change_pct"] == pro.values["payroll_headcount_change_pct"]
        by = {p["month"][:7]: p["employees"] for p in emp["series"]}
        assert round(by[emp["now_month"][:7]]) == emp["now"]
        base = [v for k, v in by.items() if emp["usual_from"][:7] <= k <= emp["usual_to"][:7] and v is not None]
        assert round(sum(base) / len(base)) == emp["usual"]
    assert seen >= 3


def test_scenarios_are_picked_by_rule_from_current_cases(engine):
    from washeej.api.story import scenarios
    got = {s["key"]: s for s in scenarios(engine, lambda cid, cust: True)}
    assert {"payroll_decline", "financing", "benign", "conflicting", "insufficient", "multi_product"} <= set(got)
    ids = [s["case_id"] for s in got.values()]
    assert len(ids) == len(set(ids)) and set(ids) <= set(engine.cases)
    asm = engine.assessments
    assert asm[got["payroll_decline"]["case_id"]].concern in ("high_priority", "early_warning")
    assert engine.cases[got["benign"]["case_id"]].status == "suppressed"
    assert asm[got["insufficient"]["case_id"]].concern == "inconclusive"
    assert asm[got["financing"]["case_id"]].primary_explanation == "financial_distress"
    # a viewer who may see nothing gets nothing, and the pick never leaks another customer
    assert scenarios(engine, lambda cid, cust: False) == []
    one = engine.cases[got["payroll_decline"]["case_id"]].customer_id
    assert {s["customer_id"] for s in scenarios(engine, lambda cid, cust: cust == one)} <= {one}


def test_a_close_call_is_never_worded_as_a_lead(engine):
    from washeej.api.story import lead_state, scenarios
    got = {s["key"]: s["case_id"] for s in scenarios(engine, lambda cid, cust: True)}
    assert lead_state(engine.assessments[got["conflicting"]])["state"] == "tie"
    assert lead_state(engine.assessments[got["payroll_decline"]])["state"] == "supported"
    for cid, a in engine.assessments.items():
        s = lead_state(a)
        if s["state"] == "supported":
            assert any(x.name == a.primary_explanation and x.status == "supported" for x in a.explanations), cid


def test_the_story_code_reads_no_answer_key():
    src = (config.ROOT / "washeej" / "api" / "story.py").read_text(encoding="utf-8")
    assert "hidden" not in src

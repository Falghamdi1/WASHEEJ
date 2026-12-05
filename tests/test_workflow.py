"""Phase 5 tests: priority and weekly budget, recommendation context, RM decision log, outcome tracking."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from tests.test_diagnosis_gate import A_SEASONAL, B_CONTRACTION, C_DETERIORATION, MIXED, _alert
from washeej.agent import investigate
from washeej.diagnose import diagnose
from washeej.report import template_report
from washeej.schemas import Verdict
from washeej.workflow import DecisionLog, build_queue, outcome_after, priority, recommendation_context


def _a(i, rar, tier="alert"):
    a = _alert()
    return a.model_copy(update={"alert_id": f"AL-{i:05d}", "customer_id": f"C-{i:04d}", "revenue_at_risk_sar": rar, "tier": tier})


def test_priority_orders_by_value_and_verdict_and_excludes_seasonal():
    det, con, inc, sea = (diagnose(_alert(), e) for e in (C_DETERIORATION, B_CONTRACTION, MIXED, A_SEASONAL))
    items = [(_a(1, 50_000), det), (_a(2, 500_000), con), (_a(3, 500_000), det), (_a(4, 900_000), sea), (_a(5, 500_000, "watch"), det),
             (_a(6, 10_000), inc)]
    q = build_queue(items, {f"C-{i:04d}": "RM-01" for i in range(1, 7)}, budget=3)
    assert [x.alert_id for x in q] == ["AL-00003", "AL-00002", "AL-00005", "AL-00001", "AL-00006"]   # seasonal AL-00004 dropped
    assert [x.in_budget for x in q] == [True, True, True, False, False]
    assert priority(_a(3, 500_000), det) > priority(_a(3, 500_000).model_copy(update={"anomaly_score": 9.9}), con)


def test_budget_is_per_rm():
    det = diagnose(_alert(), C_DETERIORATION)
    items = [(_a(i, 10_000 * i), det) for i in range(1, 7)]
    rm = {f"C-{i:04d}": ("RM-01" if i % 2 else "RM-02") for i in range(1, 7)}
    q = build_queue(items, rm, budget=2)
    for r in ("RM-01", "RM-02"):
        mine = [x for x in q if x.rm_id == r]
        assert sum(x.in_budget for x in mine) == 2 and [x.rank_for_rm for x in mine] == [1, 2, 3]


def test_decision_log_append_only_supersede_and_validation(tmp_path):
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    rep = template_report(a, dx)
    log = DecisionLog(tmp_path / "decisions.jsonl")
    d1 = log.record(rep, "RM-01", "approve", "evidence_convincing")
    assert d1.final_action_id == "PB-DET-01" and len(d1.report_sha256) == 64
    d2 = log.record(rep, "RM-01", "dismiss", "customer_already_contacted", note="spoke last week")
    assert d2.final_action_id == "DISMISSED"
    assert len(log.all()) == 2 and len(log.latest()) == 1 and log.latest().decision.iloc[0] == "dismiss"
    s = log.summary()
    assert s["dismiss_reasons"] == {"customer_already_contacted": 1}
    with pytest.raises(ValueError):
        log.record(rep, "RM-01", "dismiss", "evidence_convincing")          # wrong reason for dismiss
    with pytest.raises(ValueError):
        log.record(rep, "RM-01", "edit", "action_adjusted", final_action_id="PB-FAKE-99")
    assert all(x["synthetic_data"] for x in log.all().to_dict("records"))


def test_recommendation_context_on_real_pipeline(small_ctx):
    for a in small_ctx.alerts[:10]:
        inv = investigate(small_ctx, a, mode="template")
        rc = recommendation_context(small_ctx, a, inv.diagnosis, inv.report)
        assert rc.action_id == inv.report.recommended_action_id
        assert not set(rc.eligible_not_adopted) & set(rc.adopted_products)
        assert set(rc.affected_products) <= set(rc.adopted_products) | {"XFER", "WCF", "PAYROLL", "POS"}
        assert any("eligibility" in n.lower() for n in rc.never) and "suitability" in rc.eligibility_note


def _ctx_with_series(small_ctx, values, expected=100.0):
    """Swap in a toy prediction series for one customer to test outcome rules deterministically."""
    weeks = pd.date_range("2024-11-03", periods=len(values), freq="7D")
    pred = pd.DataFrame(dict(customer_id="C-9999", measure="collections_total", week_start=weeks,
                             value_sar=np.asarray(values, float), expected_sar=expected))
    saved = dict(small_ctx.preds)
    small_ctx.preds = {**saved, "pooled_hijri": pred}
    return saved


@pytest.mark.parametrize("post,status", [([95] * 8, "recovered"), ([80] * 8, "stabilised"), ([55] * 8, "continued_decline"),
                                         ([95] * 2, "insufficient_follow_up")])
def test_outcome_rules(small_ctx, post, status):
    a = _alert().model_copy(update={"customer_id": "C-9999"})
    saved = _ctx_with_series(small_ctx, [70] * 9 + post)      # window 2024-11-10..2025-01-04 at -30%
    try:
        o = outcome_after(small_ctx, a, weeks=8)
    finally:
        small_ctx.preds = saved
    assert o.status == status and "Not evidence" in o.note
    if status != "insufficient_follow_up":
        assert o.pre_change_pct == pytest.approx(-30.0)


def test_tests_never_write_the_demo_decision_log():
    """P12: conftest sends any DecisionLog on the demo path to a temporary folder."""
    from washeej import config
    log = DecisionLog(config.SYNTH / "live_runs" / "team_v1_decisions.jsonl")
    assert log.path.resolve().parent != (config.SYNTH / "live_runs").resolve()

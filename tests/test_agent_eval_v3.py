"""Agent evaluation script: case selection and the expected-outcome rules as pre-registered. SYNTHETIC DATA ONLY."""
import json

import pandas as pd
import pytest

from eval import agent_eval_v3 as A
from washeej.team.tools import TEAM_TOOL_DESCRIPTIONS


def test_only_central_validation_sets():
    assert all("_central_val" in n for n in A.NAMES)
    with pytest.raises(AssertionError):
        A.case_rows("team_v41_central_test1")


def test_every_needed_tool_exists():
    assert {t for v in A.NEED.values() for t in v} <= set(TEAM_TOOL_DESCRIPTIONS)


def test_one_case_per_customer_uses_the_window_for_decliners_only():
    months = pd.to_datetime(["2025-01-01", "2026-03-01", "2026-08-01"])
    cases = pd.DataFrame(dict(customer_id=["d"] * 3 + ["h"] * 3, alert_id=list("abcdef"), month=list(months) * 2, tier="alert"))
    truth = pd.DataFrame(dict(customer_id=["d", "h"], role=["decline", "healthy"], onset_at=[pd.Timestamp("2026-06-10"), pd.NaT]))
    out = A.one_case_per_customer(cases, truth).set_index("customer_id")
    assert out.loc["d", "month"] == months[1] and out.loc["h", "month"] == months[0]


def _case(scenario, verdict, role="healthy", secondary="", scope="n/a", primary="seasonal"):
    table = {n: [i + 1, "insufficient", 0.0] for i, n in enumerate(["seasonal", "incomplete_data", "migration_to_other_provider"])}
    return pd.Series(dict(scenario_id=scenario, scenario_secondary=secondary, role=role, verdict=verdict, scope=scope, primary=primary,
                          explanations=json.dumps(table)))


@pytest.mark.parametrize("case,outcome", [
    (_case("H00", "deterioration"), "wrong"), (_case("H00", "inconclusive"), "abstained"), (_case("H00", "seasonal"), "right"),
    (_case("H00", "contraction"), "other"), (_case("H00", "inconclusive", secondary="T_feed"), "right"),
    (_case("P04", "contraction", role="decline"), "wrong"), (_case("P13", "contraction", role="distress"), "right"),
    (_case("A_split", "deterioration", role="apart"), "not scored")])
def test_outcome_rules(case, outcome):
    assert A.mark(case)["outcome"] == outcome


def test_scope_is_judged_only_on_right_deterioration():
    assert A.mark(_case("P04", "deterioration", "decline", scope="single_product"))["scope_ok"] is True
    assert A.mark(_case("P09", "deterioration", "decline", scope="single_product"))["scope_ok"] is False
    assert A.mark(_case("P09", "inconclusive", "decline"))["scope_ok"] is None

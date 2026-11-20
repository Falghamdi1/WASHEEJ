"""Phase 3 decision layer: named explanations, breadth, concern levels, logged suppression, 10 questions.
SYNTHETIC DATA."""
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def assessed(tmp_path_factory):
    from washeej.agent import investigate
    from washeej.sim.team_generator import generate
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.team.load import build
    d = tmp_path_factory.mktemp("concern")
    r = generate("team_gen_dev", d / "wb", n_per={"S01": 2, "S02": 2, "S09": 2, "S11": 10, "S12": 4, "S13": 2})
    build("team_concern", r["xlsx"], d / "team_concern")
    ctx = TeamContext.load("team_concern", d / "team_concern")
    truth = pd.read_parquet(d / "team_concern" / "hidden" / "truth_hidden.parquet").set_index("customer_id").scenario_id   # test-only
    out = []
    for a in ctx.alerts:
        inv = investigate(ctx, a, mode="template")
        out.append((truth[a.customer_id], a, inv, assess(a, inv.diagnosis, inv.report)))
    return out


def test_every_case_has_a_level_rule_and_checked_answers(assessed):
    from washeej.team.concern import LEVELS
    for _, _, _, s in assessed:
        assert s.concern in LEVELS and s.rule
        assert set(s.questions) == {"what_changed", "when_started", "products_affected", "how_unusual", "evidence_for",
                                    "evidence_against", "alternatives_considered", "missing_information", "why_this_level", "next_step"}
        assert s.questions_checked, s.question_failures


def test_suppressed_cases_keep_their_reason(assessed):
    sup = [s for *_, s in assessed if s.suppressed]
    assert sup and all(s.suppression_reason for s in sup)


def test_channel_shift_is_contextual_not_a_warning(assessed):
    s12 = [s for sc, *_, s in assessed if sc == "S12"]
    assert s12 and all(s.concern in ("contextual_change", "inconclusive", "monitor") for s in s12)
    assert any(s.primary_explanation == "channel_migration" for s in s12)


def test_distress_is_contraction_type_never_a_move(assessed):
    s9 = [(inv, s) for sc, _, inv, s in assessed if sc == "S09"]
    assert any(s.primary_explanation == "financial_distress" for _, s in s9)
    assert not any(inv.report.verdict.value == "deterioration" and s.concern in ("early_warning", "high_priority") for inv, s in s9)


def test_one_signal_family_is_never_more_than_monitor_on_a_watch(assessed):
    for _, a, inv, s in assessed:
        if a.tier == "watch" and s.breadth <= 1 and inv.report.verdict.value == "deterioration":
            assert s.concern in ("monitor", "inconclusive", "contextual_change")


def test_stable_companies_get_no_warning(assessed):
    assert not [s for sc, *_, s in assessed if sc == "S11" and s.concern in ("early_warning", "high_priority")]

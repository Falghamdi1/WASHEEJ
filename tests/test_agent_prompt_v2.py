"""Phase E4: report-writing prompt v2. SYNTHETIC. No model is called.

Why: on team data the local model's draft failed the evidence gate in 4 of 18 cases (Phase A). Two causes were visible:
digits of the pseudonymous customer ID quoted as if they were figures, and the case itself cited as evidence ("alert").
v2 removes the ID from what the model sees and states two rules. The gate is untouched. v1 stays available so the two can
be compared on the same cases (WASHEEJ_PROMPT_VERSION=1).
"""
import json

import pytest

from tests.test_diagnosis_gate import MIXED, _alert
from washeej import agent
from washeej.diagnose import diagnose


@pytest.fixture
def case():
    a = _alert()
    return a, diagnose(a, MIXED)


def test_default_version_is_2_after_the_e4_comparison(monkeypatch):
    monkeypatch.delenv("WASHEEJ_PROMPT_VERSION", raising=False)
    assert agent.prompt_version() == "2"
    monkeypatch.setenv("WASHEEJ_PROMPT_VERSION", "1")
    assert agent.prompt_version() == "1"


def test_v2_brief_does_not_show_the_customer_id(case, monkeypatch):
    a, dx = case
    monkeypatch.setenv("WASHEEJ_PROMPT_VERSION", "2")
    brief = agent.case_brief(a, dx, "logistics", "M")
    assert a.customer_id not in json.dumps(brief) and brief["alert"]["customer"] == "pseudonymised"


def test_v1_brief_is_unchanged_so_old_results_can_be_reproduced(case, monkeypatch):
    a, dx = case
    monkeypatch.setenv("WASHEEJ_PROMPT_VERSION", "1")
    assert agent.case_brief(a, dx, "logistics", "M")["alert"]["customer"] == a.customer_id
    assert "Cite only evidence_ids" not in agent.system_report("1")


def test_v2_rules_forbid_citing_the_case_and_quoting_the_brief(monkeypatch):
    s = agent.system_report("2")
    assert "Cite only evidence_ids" in s and "'alert'" in s
    assert "scores" in s and "not evidence" in s
    assert "Western digits" in s


def test_the_gate_and_the_other_rules_are_still_in_v2():
    s = agent.system_report("2")
    for must in ("Copy every number exactly", "Never say the customer moved to a competitor", "You recommend; a person decides"):
        assert must in s

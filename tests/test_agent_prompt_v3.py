"""Report-writing prompt v3 (opt-in; measured, not adopted, 12_Agent_Evaluation.md §6.9): v2 plus one rule about ratios. SYNTHETIC. No model is called.

Why: the local model writes a ratio such as `ratio_to_baseline` as a percentage, which the evidence gate rightly blocks.
Supplying the percentage was tried and reverted (it let a false rise pass). The gate and the evidence are untouched.
"""
import hashlib
import re

from washeej import agent

V2_SHA = "4acfaca1c84388fd107ce85487d248acb67a9f051cdc7d6f8f8a64eaff585127"


def test_v3_is_v2_plus_one_rule_about_ratios():
    v2, v3 = agent.system_report("2"), agent.system_report("3")
    added = v3.replace(agent.RULE_RATIO, "")
    assert added == v2 and agent.RULE_RATIO in v3
    assert "ratio" in agent.RULE_RATIO and "not a percentage" in agent.RULE_RATIO


def test_the_rule_carries_no_figure_the_model_could_copy():
    assert not re.search(r"\d", agent.RULE_RATIO.removeprefix("\n11. "))


def test_the_rule_does_not_forbid_real_percentages():
    assert "already a percentage" in agent.RULE_RATIO


def test_v2_is_byte_identical_and_still_the_default(monkeypatch):
    monkeypatch.delenv("WASHEEJ_PROMPT_VERSION", raising=False)
    assert agent.prompt_version() == "2"
    assert hashlib.sha256(agent.system_report("2").encode()).hexdigest() == V2_SHA
    assert agent.system_report() == agent.system_report("2")
    assert agent.RULE_RATIO not in agent.system_report("1")

"""Program Stage 4 Part M: a source that did not arrive can never create a verdict (rule C, worst case).

Chosen by the user under decision D3 (14 Dec 2026) from the three candidates of
deliverables/data_intelligence/31_Phase8b_Missing_Source_Rule.md. Used only when WASHEEJ_AGENT_S4 contains M.

Trigger: an item a tool marks `missing_source: <check>` because its feed did not arrive (a NaN in a received month, an
empty interaction feed or product register). "Short history", "no baseline" and "too few peers" carry no marker and never
trigger it. Rule: subtract from the verdict's hypothesis the most each missing check could have counted against it (the
tools' existing strength limits, below; no number is new or tuned). If the verdict no longer holds, the verdict is
inconclusive; scores are unchanged.
"""
from __future__ import annotations

MARK = "missing_source"

# The most each missing check could have counted AGAINST a hypothesis (copied from eval/p8b_rule_sim.py; tested equal)
AGAINST_AT_MOST = {
    "baseline_calendar_check": {"seasonal": 0.9 + 0.35},
    "sector_compare": {"seasonal": 0.8},
    "persistence_check": {"contraction": 0.3, "deterioration": 0.3},
    "inflow_outflow_compare": {"contraction": 0.7 * 0.6, "deterioration": 0.2},
    "transfer_destination_check": {"deterioration": 0.15},
    "usage:arrears": {"contraction": 0.25},
    "usage:payroll": {"contraction": 0.25},
    "usage:pos": {"deterioration": 0.55, "contraction": 0.3},
    "usage:renewal_notes": {"deterioration": 0.5},
    "distress:arrears": {"deterioration": 0.4, "contraction": 0.2},
    "engagement_check": {"deterioration": 0.1},
    "interactions_check": {"deterioration": 0.15},
    "service:failed_txns": {"deterioration": 0.1},
}

WITHHELD_LINE = "A source that did not arrive could have counted against this verdict, so no verdict is given."


def missing_kinds(evidence) -> set[str]:
    return {str(e.values[MARK]) for e in evidence if not e.available and MARK in e.values}


def bound(evidence, hypothesis: str) -> float:
    return sum(AGAINST_AT_MOST.get(k, {}).get(hypothesis, 0) for k in missing_kinds(evidence))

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

# Missing source v2, rule C2 (docs/program/27_Missing_Source_V2_Protocol.md section 2): the most each missing check could
# have counted FOR a hypothesis on one alert, read from washeej/team/tools.py as at 1e530ea (summing items that can occur
# together, the largest of exclusive branches; where a missing feed can also ADD an item against, the net change).
# Line numbers and the derivation are in tests/test_msv2.py (V2(i)); no number is new or tuned.
FOR_AT_MOST = {
    "baseline_calendar_check": {"seasonal": 0.7 + 0.45},
    "sector_compare": {"seasonal": 0.5},
    "persistence_check": {},
    "inflow_outflow_compare": {"contraction": 0.35, "deterioration": 0.7},
    "transfer_destination_check": {"deterioration": 0.9},
    "usage:arrears": {"deterioration": 0.7 + 0.5, "contraction": 0.5},
    "usage:payroll": {"deterioration": 0.7, "contraction": 0.5},
    "usage:pos": {"deterioration": 0.6 + 0.15},
    "usage:renewal_notes": {"deterioration": 0.5 + 0.5},
    "usage:other": {"deterioration": 0.5 + 0.75 + 0.5},
    "distress:arrears": {"contraction": 0.8},
    "distress:credit_use": {"contraction": 0.2 + 0.2},
    "engagement_check": {"deterioration": 0.6},
    "interactions_check": {"deterioration": 0.5 + 0.25 + 0.4 + 0.15, "contraction": 0.35, "seasonal": 0.4},
    "service:failed_txns": {"deterioration": 0.6 + 0.1},
    "service:complaints": {"deterioration": 0.1},
}

# Rule C2's AGAINST limits: rule C's table plus the one allowed revision (doc 27 amendment A1, approved by the user
# 22 Dec 2026): without the product register the POS branch of the usage check (tools.py L329, L331 at 1e530ea) cannot
# give its items, so usage:other could have counted against as much as usage:pos. Rule C's table above stays as it was.
AGAINST_AT_MOST_C2 = {**AGAINST_AT_MOST, "usage:other": {"deterioration": 0.55, "contraction": 0.3}}

WITHHELD_LINE ="A source that did not arrive could have counted against this verdict, so no verdict is given."


def missing_kinds(evidence) -> set[str]:
    return {str(e.values[MARK]) for e in evidence if not e.available and MARK in e.values}


def bound(evidence, hypothesis: str) -> float:
    return sum(AGAINST_AT_MOST.get(k, {}).get(hypothesis, 0) for k in missing_kinds(evidence))


def c2_holds(evidence, verdict: str, hypotheses, tau: float, delta: float, scale: float) -> bool:
    """Rule C2: lower the verdict's balance by the most the marked checks could count against it, raise every rival's by
    the most they could count for it (each summed over the marked checks), clip and compare as diagnose does. The
    verdict stands only if it is still top with score >= tau and margin >= delta."""
    kinds = missing_kinds(evidence)
    if not kinds:
        return True
    alt = []
    for h in hypotheses:
        net = (sum(e.strength for e in evidence if e.hypothesis == h and e.direction == "for" and e.available)
               - sum(e.strength for e in evidence if e.hypothesis == h and e.direction == "against" and e.available))
        if h == verdict:
            net -= sum(AGAINST_AT_MOST_C2.get(k, {}).get(h, 0) for k in kinds)
        else:
            net += sum(FOR_AT_MOST.get(k, {}).get(h, 0) for k in kinds)
        alt.append((h, round(min(max(net / scale, 0.0), 1.0), 2)))
    alt.sort(key=lambda x: x[1], reverse=True)
    return alt[0][0] == verdict and alt[0][1] >= tau and round(alt[0][1] - alt[1][1], 2) >= delta

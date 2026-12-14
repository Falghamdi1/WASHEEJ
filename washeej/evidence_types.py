"""Program Stage 4 Part E: one type for every evidence item (docs/program/17_Stage4_Protocol.md section 4, Part E).

Types, in the order they are decided:
  "unavailable: tool error"  the tool raised (run_all records it with an -ERR id and values {"error": ...}); not missing data
  "missing"                  the item could not be computed (available is False): a source not received, short history,
                             no baseline, too few peers, no coverage table
  "unreliable"               the item reads the monthly table and a month this alert reads was not received in full
                             (the coverage check's own count); its figures may be zeros that are not real. Also an
                             item with a same-months-last-year figure when one of those months was not received
  "supporting" / "contradicting" / "neutral"   the item's own direction for its hypothesis

"Delayed" is not built: the public coverage table (generator v3.1) only says received or missing, so a month that is
"not yet" received cannot be told from one that never was (protocol: a type the data cannot show is not built).
The coverage check's own items keep their direction: their figures (months counted) are reliable.

Used only when WASHEEJ_AGENT_S4 contains E. Part E never changes a score, verdict or concern level; it changes which
items may support a claim (none of missing, unreliable or tool error) and how the report lists them.
"""
from __future__ import annotations

TYPES = ("supporting", "contradicting", "neutral", "missing", "unreliable", "unavailable: tool error")
NOT_CLAIMABLE = frozenset({"missing", "unreliable", "unavailable: tool error"})
TOOL_ERROR = "unavailable: tool error"

# Values that come from the interactions or the product register, not the monthly table
_NOT_MONTHLY = frozenset({"interactions_last_120_days", "messages_external_offer_or_exit", "pricing_requests", "service_complaints",
                          "management_changes", "distress_messages", "seasonal_explanations", "positive_interactions",
                          "renewal_notes", "service_complaints_120d", "closed_products", "products_held", "recorded_employees"})
_NO_MONTHLY_TOOLS = frozenset({"data_coverage_check", "interactions_check"})


def is_tool_error(e) -> bool:
    return not e.available and e.evidence_id.endswith("-ERR") and "error" in e.values


def months_not_received(evidence) -> int:
    """Months behind the alert that were not received in full, as the coverage check counted them (0 if none or unknown)."""
    return max([int(e.values.get("months_not_received") or 0) for e in evidence
                if e.tool == "data_coverage_check" and e.available] or [0])


def _reads_monthly(e) -> bool:
    numeric = {k for k, v in e.values.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    return e.tool not in _NO_MONTHLY_TOOLS and not (numeric and numeric <= _NOT_MONTHLY)


LAST_YEAR_KEYS = frozenset({"change_vs_same_months_last_year_pct"})


def last_year_not_received(evidence) -> int:
    return max([int(e.values.get("last_year_months_not_received") or 0) for e in evidence
                if e.tool == "data_coverage_check" and e.available] or [0])


def types_for(evidence) -> list[str]:
    flagged = months_not_received(evidence) > 0
    flagged_ly = last_year_not_received(evidence) > 0
    out = []
    for e in evidence:
        if is_tool_error(e):
            out.append(TOOL_ERROR)
        elif not e.available:
            out.append("missing")
        elif (flagged and _reads_monthly(e)) or (flagged_ly and LAST_YEAR_KEYS & set(e.values)):
            out.append("unreliable")
        else:
            out.append({"for": "supporting", "against": "contradicting", "neutral": "neutral"}[e.direction])
    return out


def claimable(evidence) -> set[str]:
    """Evidence ids that may support a statement."""
    return {e.evidence_id for e, t in zip(evidence, types_for(evidence)) if t not in NOT_CLAIMABLE}


UNRELIABLE_LINE = "Evidence read from months not received in full is not used for any claim."


def missing_lines(evidence) -> list[str]:
    """The report's lines for items that cannot support a claim: a tool error said as such (not as missing data), the
    missing items' own texts, and one line when any item is unreliable. No figure in any of them."""
    ty = types_for(evidence)
    out = []
    for e, t in zip(evidence, ty):
        if t == TOOL_ERROR:
            out.append(f"Tool {e.tool} could not run (a tool error, not missing data).")
        elif t == "missing":
            out.append(e.text)
    if "unreliable" in ty:
        out.append(UNRELIABLE_LINE)
    return out

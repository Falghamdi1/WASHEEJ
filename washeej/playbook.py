"""Fixed recommendation playbook. The agent may only choose an action listed here for the verdict.
Every action is a recommendation to a relationship manager; nothing contacts the customer automatically.
Commercial concessions (pricing, fee waivers, financing) are never recommended without an
eligibility and suitability check by the bank's own process."""
from __future__ import annotations

from washeej.schemas import PlaybookAction, Verdict

_NEVER_COMMON = ["Contact the customer automatically", "Offer discounts, fee waivers or financing without an eligibility and suitability check",
                 "Tell the customer the bank believes it is moving to a competitor"]

PLAYBOOK: dict[str, PlaybookAction] = {a.action_id: a for a in [
    PlaybookAction(action_id="PB-SEA-01", verdict=Verdict.SEASONAL, title="No action: seasonal pattern",
                   steps=["Close the alert as seasonal", "Re-check automatically after the calendar event ends"],
                   never=_NEVER_COMMON),
    PlaybookAction(action_id="PB-CON-01", verdict=Verdict.CONTRACTION, title="Business-health check-in",
                   steps=["Schedule a relationship review focused on the customer's trading conditions",
                          "Ask for recent management accounts or financial statements",
                          "Inform the credit team if the customer has facilities with the bank",
                          "Do not treat as a retention case"],
                   never=_NEVER_COMMON),
    PlaybookAction(action_id="PB-DET-01", verdict=Verdict.DETERIORATION, title="RM relationship review (relationship-wide)",
                   steps=["RM calls the customer to review service quality and changing needs",
                          "Review recent service incidents, pricing and turnaround times internally before the call",
                          "Check whether the current banking package still fits the customer's operations",
                          "Record the customer's stated reasons in the CRM"],
                   never=_NEVER_COMMON),
    PlaybookAction(action_id="PB-DET-02", verdict=Verdict.DETERIORATION, title="Product-level review",
                   steps=["Review the affected product's service record (settlement delays, outages, pricing)",
                          "RM discusses the specific product with the customer",
                          "Check eligibility before discussing any alternative product"],
                   never=_NEVER_COMMON),
    PlaybookAction(action_id="PB-INC-01", verdict=Verdict.INCONCLUSIVE, title="Monitor and gather missing evidence",
                   steps=["Keep the customer on the watch list", "Collect the missing evidence listed in the report",
                          "Re-run the investigation next week"],
                   never=_NEVER_COMMON),
]}


def default_action(verdict: Verdict, scope: str) -> str:
    if verdict == Verdict.DETERIORATION:
        return "PB-DET-02" if scope == "single_product" else "PB-DET-01"
    return {Verdict.SEASONAL: "PB-SEA-01", Verdict.CONTRACTION: "PB-CON-01", Verdict.INCONCLUSIVE: "PB-INC-01"}[verdict]


def actions_for(verdict: Verdict) -> list[str]:
    return [k for k, a in PLAYBOOK.items() if a.verdict == verdict]

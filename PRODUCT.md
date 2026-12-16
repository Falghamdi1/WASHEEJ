# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React web app (`web/`) served by a local FastAPI server (`washeej/api/`); the earlier Streamlit app (`app/`) is legacy. Bilingual UI: English and Arabic with an RTL layout switch (confirmed 17 Nov 2026). Earlier handover decision ("full Arabic UI cut from MVP") is superseded by this answer.

## Users

Primary: a corporate banking relationship manager (RM) at a desk monitor, working through a weekly queue of business customers whose activity through the bank has changed. Job: decide which customers need attention this week, understand why each was flagged, and approve, edit or dismiss a recommended next action. Secondary audiences (RM team leads, credit team, analytics) are assumptions, not confirmed.

## Product Purpose

WASHEEJ (وَشيج) detects material changes in a business customer's banking activity, investigates competing explanations (seasonal effect, business contraction, relationship deterioration) and returns a verdict or INCONCLUSIVE with evidence for and against, then a playbook recommendation for a human to decide. Success: the RM understands why a customer was flagged within seconds and spends calls on real relationship risk, not on Ramadan dips.

## Positioning

Not a churn score. It explains why activity changed, separates three causes plus "inconclusive", uses a Hijri-aware calendar baseline, and passes every report through a deterministic evidence gate: every number traces to evidence. The AI runs on a local open-weight model; no customer data leaves the bank.

## Operating Context

Weekly RM queue (budget of 5 items per RM per week), drill-down into an investigation, decision logged with a reason. Hackathon: AgentX Riyadh 4th edition, STC Bank challenge; first delivery 21 Nov 2026, onsite 28 to 30 Nov.

## Capabilities and Constraints

- All customer data is SYNTHETIC and must be visibly labelled on every screen.
- Verdicts: seasonal, contraction, deterioration, inconclusive. Confidence is an evidence balance, never shown as a probability.
- Human decides; nothing contacts the customer automatically; no automatic commercial offers.
- Must run offline on a laptop (RTX 3070 Laptop GPU 8 GB, 16 GB RAM).
- Tagline: نفهم العلاقة قبل أن تتراجع ("Understand the relationship before it weakens").

## Brand Commitments

- Wordmark "WASHEEJ | وشيج", separator bar in accent blue. Logo supplied by the user on 29 Nov 2026 (`assets/brand/washeej_brand_sheet.jpg`); the newer interface uses it with navy #0A3A63 and copper #AE7549.
- Verdict colours (from PRODUCT_REQUIREMENTS.md §7.1): seasonal teal #0E9384, contraction amber #B86E00, deterioration red #C0392B, inconclusive slate #5B6B80; navy #0B1F3A, blue #2F6FDE.
- Arabic typesetting rules: write the "%15" style consistently (stored as "15%", which displays as "%15" after Arabic letters; user, 16 Dec 2026); avoid en-dash ranges (write «من X إلى Y»).
- No ROI claims, no claim of global novelty, no AI stock imagery.

## Evidence on Hand

Synthetic benchmark results in data/processed/analysis_results/ (detection, diagnosis, workflow). Real SAMA POS seasonality analysis. No real customers, no testimonials, no bank validation: never fabricate any.

## Product Principles

1. Evidence before conclusion: every number shown traces to a calculation.
2. Abstention is a valid answer.
3. The RM decides; the system recommends.
4. Honest labelling: synthetic is always called synthetic.
5. Calm under seasonality: a Ramadan dip is not an alarm.

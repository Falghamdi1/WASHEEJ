"""Field mapping for the team's approved workbook (STC_Bank_Dataset, v1). SYNTHETIC DATA.

The workbook's headers are bilingual: "<Arabic label> (<english_id>)". The bracketed English ID is the
stable source field name. This module maps every source field to an internal (canonical) field and
records its role:

  input       visible to detection, diagnosis and the agent
  restricted  visible only after a date has passed (e.g. a closure reason after the closure date)
  truth       ground truth or answer key; stored apart from inputs, only eval/ may read it
  ui_example  simulated output kept to test that the RM screen can show it; never a metric
  meta        documentation (dictionary, allowed lists)

Category values are translated to English codes. The original Arabic value is ALWAYS kept in a
parallel `<field>_ar` column. Code lists are aligned to the workbook's own allowed-value sheet
(القوائم) by position, and the loader checks the alignment, so a typo cannot silently mis-map.
"""
from __future__ import annotations

from dataclasses import dataclass

SHEETS = {
    "readme": "اقرأني", "customers": "العملاء", "products": "المنتجات", "monthly": "اللقطة الشهرية",
    "events": "الأحداث والتفاعلات", "labels": "التسميات", "alerts": "التنبيهات", "scenarios": "السيناريوهات",
    "dictionary": "قاموس البيانات", "lists": "القوائم",
}

# English codes in the SAME ORDER as the workbook's allowed-value columns (sheet القوائم).
CODES: dict[str, list[str]] = {
    "sector": ["retail", "construction", "manufacturing", "logistics", "food_restaurants", "technology", "healthcare",
               "real_estate", "wholesale"],
    "segment": ["micro", "small", "medium", "large"],
    "band": ["lt_3m", "3m_40m", "40m_200m", "gt_200m"],
    "service": ["digital_self_service", "dedicated_rm"],
    "product": ["CASA", "TERM_DEPOSIT", "WCF", "ASSET_FIN", "CARD", "POS", "ECOM", "PAYROLL", "BULK_PAY", "LG", "LC"],
    "pstatus": ["active", "frozen", "closed"],
    "close_reason": ["matured", "customer_request", "moved_to_competitor", "bank_decision", "unknown"],
    "channel": ["call_center", "app", "business_portal", "mail", "rm_meeting", "external_source"],
    "event_type": ["complaint", "inquiry", "clearance_letter_request", "long_statement_request", "price_negotiation",
                   "competitor_offer_mentioned", "user_removed", "signatory_change", "service_outage", "meeting",
                   "credit_inquiry_other_bank", "management_change", "contract_award"],
    "sentiment": ["negative", "neutral", "positive"],
    "estatus": ["open", "resolved"],
    "state": ["stable", "partial_decline", "sharp_decline", "full_exit", "dormant"],
    "dtype": ["payroll", "liquidity", "collections", "financing", "broad", "not_applicable"],
    "root": ["competitor_offer", "service_quality", "pricing_fees", "financial_distress", "management_change",
             "product_gap", "seasonal", "not_applicable"],
    "level": ["low", "medium", "high", "critical"],
    "astatus": ["new", "in_progress", "contacted", "closed"],
    "feedback": ["true_alert", "false_alarm", "unsure"],
    "outcome": ["retained", "partial_exit", "full_exit", "not_applicable"],
}


@dataclass(frozen=True)
class Field:
    table: str            # internal table
    source: str           # English ID inside the workbook header brackets
    internal: str         # canonical internal field name
    dtype: str            # string | date | int | float | bool | category:<list>
    role: str             # input | restricted | truth | ui_example | meta
    unit: str = ""
    note: str = ""


F = Field
FIELDS: list[Field] = [
    # customers -> internal `customers` (matches washeej.schemas.TABLES["customers"] where it overlaps)
    F("customers", "client_id", "customer_id", "string", "input", note="key; CL-00001"),
    F("customers", "company_name", "company_name", "string", "input", note="fictional Arabic name; UI only, never sent to the LLM"),
    F("customers", "sector", "sector", "category:sector", "input"),
    F("customers", "segment", "size_band", "category:segment", "input", note="micro/small/medium/large"),
    F("customers", "onboarding_date", "onboard_date", "date", "input"),
    F("customers", "annual_revenue_band", "revenue_band", "category:band", "input", "SAR"),
    F("customers", "employees_count", "employees_count", "int", "input", "people",
      "static value; can be below payroll_employees for growing firms (flagged, not an error)"),
    F("customers", "service_model", "service_model", "category:service", "input"),
    F("customers", "rm_id", "rm_id", "string", "input"),
    F("customers", "stc_group_customer", "stc_group_customer", "bool", "input"),
    F("customers", "other_banks_count", "other_banks_count", "int", "input"),
    # products -> internal `products` (also projected into the existing `product_holdings` shape)
    F("products", "product_id", "product_id", "string", "input", note="key"),
    F("products", "client_id", "customer_id", "string", "input"),
    F("products", "product_type", "product_code", "category:product", "input"),
    F("products", "open_date", "open_date", "date", "input"),
    F("products", "status", "status_at_extract", "category:pstatus", "restricted",
      note="status on the extract date; detection derives status as of each month from open/close dates"),
    F("products", "close_date", "close_date", "date", "input", note="used only when close_date <= as_of"),
    F("products", "close_reason", "close_reason", "category:close_reason", "truth",
      note="'moved_to_competitor' appears only in decline scenarios: it is the answer, so detection never reads it"),
    # monthly snapshot -> internal `monthly` (customer x month)
    F("monthly", "client_id", "customer_id", "string", "input"),
    F("monthly", "snapshot_month", "month", "date", "input", note="first day of month"),
    F("monthly", "avg_balance", "avg_balance", "float", "input", "SAR"),
    F("monthly", "eom_balance", "eom_balance", "float", "input", "SAR"),
    F("monthly", "inflow_count", "inflow_count", "int", "input", "count"),
    F("monthly", "inflow_amount", "inflow_amount", "float", "input", "SAR", "money in = collections proxy"),
    F("monthly", "outflow_count", "outflow_count", "int", "input", "count"),
    F("monthly", "outflow_amount", "outflow_amount", "float", "input", "SAR", "includes self-transfers"),
    F("monthly", "self_transfer_out_amount", "own_transfer_out_other_banks", "float", "input", "SAR",
      "ownership is ASSUMED by the generator (no verification field)"),
    F("monthly", "payroll_employees", "payroll_employees", "int", "input", "people"),
    F("monthly", "payroll_amount", "payroll_amount", "float", "input", "SAR"),
    F("monthly", "pos_volume", "pos_volume", "float", "input", "SAR"),
    F("monthly", "ecom_volume", "ecom_volume", "float", "input", "SAR"),
    F("monthly", "active_pos_terminals", "active_pos_terminals", "int", "input", "count"),
    F("monthly", "loan_outstanding", "loan_outstanding", "float", "input", "SAR"),
    F("monthly", "utilization_pct", "utilization", "float", "input", "fraction 0-1",
      "dictionary says 0-100%; values are stored as a 0-1 fraction"),
    F("monthly", "dpd_days", "dpd_days", "int", "input", "days"),
    F("monthly", "active_products", "active_products", "int", "input", "count"),
    F("monthly", "digital_logins", "digital_logins", "int", "input", "count"),
    F("monthly", "active_users", "active_users", "int", "input", "count"),
    F("monthly", "failed_txn_count", "failed_txn_count", "int", "input", "count"),
    F("monthly", "bank_revenue", "bank_revenue", "float", "input", "SAR", "probably derived by the generator; UI/priority only"),
    # events -> internal `events`
    F("events", "event_id", "event_id", "string", "input"),
    F("events", "client_id", "customer_id", "string", "input"),
    F("events", "event_date", "event_date", "date", "input"),
    F("events", "channel", "channel", "category:channel", "input"),
    F("events", "event_type", "event_type", "category:event_type", "input"),
    F("events", "text", "text_ar", "string", "input", note="original Arabic text, kept verbatim for evidence and audit"),
    F("events", "ai_sentiment", "sentiment_workbook", "category:sentiment", "restricted",
      "pre-filled by the generator (one fixed value per template text), NOT AI output; WASHEEJ recomputes sentiment"),
    F("events", "status", "status", "category:estatus", "input"),
    F("events", "resolution_days", "resolution_days", "float", "input", "days", "blank = unknown, never 0"),
    # labels -> truth (stored apart from inputs)
    F("labels", "client_id", "customer_id", "string", "truth"),
    F("labels", "as_of_month", "as_of_month", "date", "truth"),
    F("labels", "relationship_state", "relationship_state", "category:state", "truth"),
    F("labels", "decline_next_90d", "decline_next_90d", "int", "truth"),
    F("labels", "decline_type", "decline_type", "category:dtype", "truth"),
    F("labels", "decline_start_month", "change_onset_month", "date", "truth",
      note="for S09 this is the DISTRESS onset, not a decline; see onset_kind"),
    F("labels", "root_cause", "root_cause", "category:root", "truth"),
    F("labels", "scenario_id", "scenario_id", "string", "truth"),
    # alerts -> ui_example (simulated by simple rules from the truth; never a metric)
    *[F("alerts_sim", s, i, d, "ui_example") for s, i, d in [
        ("alert_id", "alert_id", "string"), ("client_id", "customer_id", "string"), ("alert_date", "alert_date", "date"),
        ("risk_score", "risk_score", "int"), ("risk_level", "risk_level", "category:level"), ("score_change", "score_change", "int"),
        ("detected_scenario", "detected_scenario", "string"), ("top_drivers", "top_drivers_ar", "string"),
        ("ai_explanation", "explanation_ar", "string"), ("revenue_at_risk", "revenue_at_risk", "float"),
        ("recommended_action", "recommended_action_ar", "string"), ("priority", "priority", "string"),
        ("assigned_rm", "assigned_rm", "string"), ("alert_status", "alert_status", "category:astatus"),
        ("rm_feedback", "rm_feedback", "category:feedback"), ("outcome", "outcome", "category:outcome"),
        ("closed_date", "closed_date", "date")]],
]

# Workbook product codes -> the existing taxonomy codes used by the UI and recommendation context
PRODUCT_TO_TAXONOMY = {"CASA": "CASA", "POS": "POS", "ECOM": "ECOM", "PAYROLL": "PAYROLL", "WCF": "WCF", "LG": "LG", "LC": "LC",
                       "BULK_PAY": "XFER"}

# Scenario catalogue: the team's IDs, plus the versioned extensions generated by washeej.team.generator.
# expected_verdict is WASHEEJ's verdict vocabulary; used by eval/ only.
SCENARIOS = {
    "S01": ("payroll_migration", "deterioration"), "S02": ("liquidity_leakage", "deterioration"),
    "S03": ("collections_diversion", "deterioration"), "S04": ("refinancing_elsewhere", "deterioration"),
    "S05": ("service_dissatisfaction", "deterioration"), "S06": ("price_sensitivity", "deterioration"),
    "S07": ("silent_withdrawal", "deterioration"), "S08": ("management_change", "deterioration"),
    "S09": ("financial_distress", "contraction"), "S10": ("normal_seasonality", "no_alert_or_seasonal"),
    "S11": ("stable", "no_alert"),
    # extensions (team_v1_ext only; NOT in the approved workbook)
    "S12": ("channel_shift_pos_to_ecom", "no_deterioration"), "S13": ("data_feed_gap", "inconclusive_or_no_alert"),
    "S14": ("warning_then_recovery", "deterioration_then_recovered"),
}

MONTHLY_MEASURES = ("inflow_amount", "payroll_amount", "pos_volume", "ecom_volume", "avg_balance", "digital_logins")


def fields(table: str | None = None, role: str | None = None) -> list[Field]:
    return [f for f in FIELDS if (table is None or f.table == table) and (role is None or f.role == role)]

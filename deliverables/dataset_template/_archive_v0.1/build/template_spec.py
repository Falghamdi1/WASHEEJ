"""WASHEEJ dataset template: single source of truth for the empty workbook and the ER diagram.

PROPOSAL (draft v0.1, 20 Nov 2026). Not a locked schema: Stage 2 is not approved.
No customer or transaction records live here. Only structure, definitions,
reference catalogues (products, indicators, scenarios) and look-up values.
"""

# ---------------------------------------------------------------------------
# Look-up values (drive Excel drop-down validation)
# ---------------------------------------------------------------------------
LOOKUPS = {
    "dataset_id": ["dev", "validation", "test", "prevalence"],
    "data_origin": ["SYNTHETIC", "REAL_PUBLIC_AGGREGATE"],
    "client_type": ["legal_entity", "freelancer"],
    "segment": ["micro", "small", "medium", "mid_corporate", "large_corporate"],
    "sector": ["restaurants_cafes", "hotels_hospitality", "clothing_retail", "fuel_stations",
               "wholesale_distribution", "manufacturing", "construction_materials",
               "professional_services", "healthcare_clinics", "logistics_transport", "ecommerce", "other"],
    "region": ["riyadh", "makkah", "eastern", "madinah", "qassim", "asir", "tabuk", "hail",
               "northern_borders", "jazan", "najran", "al_baha", "al_jawf"],
    "customer_status": ["active", "dormant", "closed"],
    "account_use": ["operating", "collection", "payroll", "virtual_parent", "deposit", "financing"],
    "account_status": ["active", "dormant", "frozen", "closed"],
    "currency": ["SAR", "USD", "EUR", "AED", "CNY", "other"],
    "product_code": ["CASA", "LOCAL_TRANSFER", "INTL_SWIFT", "PAYROLL", "BULK_PAYOUT", "SADAD", "MOI",
                     "POS", "ECOM", "QR", "VIRTUAL_ACCOUNT", "B2B_API", "POS_FIN", "WC_FIN", "CAPEX_FIN"],
    "enrollment_status": ["active", "suspended", "closed"],
    "expected_cycle": ["daily", "weekly", "monthly", "event"],
    "counterparty_kind": ["business", "individual", "government", "financial_institution", "unknown"],
    "ownership_basis": ["registered_own_account", "beneficiary_name_match", "customer_declaration", "none"],
    "direction": ["credit", "debit"],
    "txn_type": ["transfer_in", "transfer_out", "internal_transfer", "payroll_debit", "bulk_payout_debit",
                 "bill_payment", "swift_in", "swift_out", "card_settlement_credit", "financing_drawdown",
                 "financing_repayment", "fee", "cash_in", "cash_out", "other"],
    "purpose_code": ["commercial_payment", "supplier_payment", "salary", "government_fee", "rent",
                     "utility", "own_account", "loan", "other", "not_provided"],
    "rail": ["INTERNAL", "SARIE_IPS", "SARIE_RTGS", "SWIFT", "SADAD", "MOI", "ACQUIRING", "CASH", "SYSTEM"],
    "channel": ["business_portal", "business_app", "b2b_api", "branch", "system"],
    "txn_status": ["posted", "pending", "failed", "rejected", "reversed"],
    "reject_reason": ["insufficient_balance", "invalid_beneficiary", "limit_exceeded", "compliance_hold",
                      "technical", "other"],
    "payroll_status": ["scheduled", "submitted", "executed", "partially_executed", "rejected", "cancelled"],
    "terminal_type": ["pos", "softpos"],
    "terminal_status": ["active", "inactive", "removed"],
    "acceptance_channel": ["pos", "softpos", "ecom", "qr"],
    "settlement_status": ["pending", "settled", "delayed", "held", "failed"],
    "delay_reason": ["bank_incident", "compliance_hold", "account_issue", "holiday_cutoff", "unknown"],
    "facility_status": ["active", "matured", "restructured", "closed"],
    "hijri_event": ["none", "ramadan", "ramadan_last_10", "eid_al_fitr", "hajj_season", "eid_al_adha",
                    "national_day", "founding_day", "school_holiday", "salary_window"],
    "source_id": ["core_ledger", "payroll_files", "acquiring", "ecom_gateway", "balances", "reference"],
    "coverage_state": ["complete", "partial", "delayed", "missing", "failed_ingest", "correction_pending"],
    "context_scope": ["customer", "sector", "region", "all_customers"],
    "context_event_type": ["branch_opened", "branch_closed", "terminal_swap", "payroll_date_change",
                           "channel_change", "project_ended", "ownership_change", "rm_change",
                           "bank_incident", "sector_shock", "limit_change", "customer_contact_note"],
    "metric_code": ["pos_value_weekly", "pos_count_weekly"],
    "grain": ["day", "week", "month", "cycle", "year"],
    "indicator_type": ["leading", "lagging", "contextual", "counter_evidence", "composite"],
    "applicability_state": ["not_applicable", "not_enabled", "inactive", "insufficient_history",
                            "missing_source", "partial_coverage", "observed"],
    "signal_state": ["normal", "watch", "breach", "compensated", "suspended"],
    "baseline_method": ["B1_same_period_last_year", "B2_pooled_sector_hijri", "B3_rolling_median_mad",
                        "B4_cycle_model", "none"],
    "classification": ["healthy", "contextual_change", "monitor", "early_warning", "high_priority",
                       "inconclusive"],
    "change_type": ["none", "seasonal", "growth_or_restructuring", "business_contraction",
                    "channel_shift_within_bank", "internal_reallocation", "product_decline",
                    "multi_product_decline", "possible_relationship_deterioration",
                    "bank_operational_issue", "data_issue", "insufficient_evidence"],
    "assessment_scope": ["none", "single_product", "multi_product", "relationship_wide"],
    "confidence": ["low", "medium", "high"],
    "alert_state": ["no_alert", "new", "acknowledged", "in_review", "snoozed", "closed"],
    "evidence_role": ["supports", "contradicts", "alternative_explanation", "missing_information"],
    "action_code": ["PB-SEA-01", "PB-CON-01", "PB-DET-01", "PB-DET-02", "PB-INC-01",
                    "PB-SVC-01", "PB-DATA-01", "PB-CHN-01", "PB-REC-01"],
    "priority": ["P1", "P2", "P3"],
    "decision": ["pending", "accepted", "modified", "rejected"],
    "alert_validity": ["true_positive", "false_positive", "too_early_to_tell", "unknown"],
    "behaviour_after": ["improved", "stable", "worsened", "relationship_lost", "unknown"],
    "lesson_code": ["signal_useful", "seasonality_missed", "context_missing", "data_gap",
                    "threshold_too_sensitive", "threshold_too_late", "action_effective",
                    "action_not_effective", "other"],
    "scenario_code": [f"S{i:02d}" for i in range(1, 19)],
    "outcome_type": ["none", "product_moved_partial", "product_moved_full", "relationship_lost",
                     "business_contraction", "recovered"],
    "lever_code": ["payer_hazard", "terminal_silence", "channel_mix", "settlement_delay",
                   "refund_rate", "payroll_headcount", "payroll_timing", "supplier_shift",
                   "swift_corridor", "own_external_sweep", "balance_buffer", "volume_level",
                   "feed_outage", "seasonal_amplitude", "sector_shock", "growth_trend"],
    "public_status": ["verified_public_page", "verified_terms_document", "industry_standard_proposed",
                      "proposed_future"],
    "initial_scope": ["essential", "optional", "future"],
    "yes_no": ["TRUE", "FALSE"],
}

# Short descriptions shown next to look-up lists
LOOKUP_NOTES = {
    "action_code": "PB-SEA/CON/DET/INC exist in washeej/playbook.py; PB-SVC/DATA/CHN/REC are PROPOSED new playbook entries.",
    "classification": "Proposed RM-facing outcome of an assessment (see Classification sheet).",
    "applicability_state": "Evaluated in this order; first match wins. Missing data is never scored as zero.",
    "region": "The 13 administrative regions of Saudi Arabia.",
    "sector": "Initial sector list; extend only with a seasonality profile per sector.",
}

# ---------------------------------------------------------------------------
# Column helper
# ---------------------------------------------------------------------------
def c(name, dtype, req, definition, fmt="", ex="", rule="", origin="Bank source", comp="", ui="", key=""):
    return dict(name=name, dtype=dtype, req=req, definition=definition, fmt=fmt, example=ex, rule=rule,
                origin=origin, comp=comp, ui=ui, key=key)

TS = "TIMESTAMP"
TSF = "YYYY-MM-DDThh:mm:ss+03:00"
DF = "YYYY-MM-DD"
AVAIL = lambda comp="DETECT (as-of replay)": c(
    "available_at", TS, "Required", "When the bank's systems could first see this row. A decision at time T may read the row only if available_at <= T.",
    TSF, "2025-03-02T06:00:00+03:00", "available_at >= event time", "Bank source", comp, "")

# ---------------------------------------------------------------------------
# Tables
# layer: 1 Reference | 2 Activity | 3 Context & quality | 4 System outputs | 5 Hidden evaluation
# scope: essential / optional / future
# ---------------------------------------------------------------------------
TABLES = []

def table(name, layer, scope, grain, purpose, pk, writer, readers, cols, rows_hint="", filled=False):
    TABLES.append(dict(name=name, layer=layer, scope=scope, grain=grain, purpose=purpose, pk=pk,
                       writer=writer, readers=readers, cols=cols, rows_hint=rows_hint, filled=filled))

# ---- Layer 1: reference ------------------------------------------------------
table("customers", "1 Reference", "essential", "One row per corporate customer (legal entity or certified freelancer)",
      "Who the customer is: segment, sector, region, relationship start and RM. Drives peer groups, size-aware baselines and the profile screen.",
      "customer_id", "Generator (synthetic) / CRM extract (real)", "All components; UI profile and portfolio",
      [
          c("customer_id", "STRING", "Required", "Stable pseudonymous customer key. Never a real CR or name.", "CUS-######", "CUS-000123", "Unique; pattern ^CUS-[0-9]{6}$", "Bank source", "ALL", "All", "PK"),
          c("dataset_id", "ENUM", "Required", "Which synthetic split the customer belongs to. Splits never share customers.", "enum: dataset_id", "dev", "In list", "Simulated", "EVAL", "", ""),
          c("data_origin", "ENUM", "Required", "Provenance label shown on every screen and report.", "enum: data_origin", "SYNTHETIC", "Must be SYNTHETIC for this table", "Simulated", "UI", "All (badge)", ""),
          c("legal_name_token", "STRING", "Required", "Pseudonymised legal name (the 'Client Name' on STC Bank's Corporate Channels form). Generated fictional name, never real.", "free text", "Riwaq Trading Co. (fictional)", "No real company names", "Bank source", "UI", "Profile, Portfolio", ""),
          c("brand_name_token", "STRING", "Optional", "Pseudonymised trade or brand name ('Client Brand Name' on the form).", "free text", "Riwaq (fictional)", "", "Bank source", "UI", "Profile", ""),
          c("cr_token", "STRING", "Required", "Hash of the commercial registration / unified number / freelancer certificate. Used only to group and de-duplicate.", "64-char hex", "9f2c...e1", "Unique per legal entity", "Bank source", "DQ", "", ""),
          c("client_type", "ENUM", "Required", "Legal entity or certified freelancer (both are clients under the Corporate Channels terms).", "enum: client_type", "legal_entity", "In list", "Bank source", "DETECT (peer group)", "Profile", ""),
          c("segment", "ENUM", "Required", "Size segment. Drives size-aware baselines and the RM coverage model.", "enum: segment", "small", "In list", "Bank source", "DETECT, RECOMMEND", "Portfolio, Profile", ""),
          c("sector", "ENUM", "Required", "Business sector. Selects the seasonal profile and the peer group.", "enum: sector", "restaurants_cafes", "In list", "Bank source", "DETECT, INVESTIGATE", "Profile, Portfolio", ""),
          c("region", "ENUM", "Required", "Administrative region of the head office.", "enum: region", "riyadh", "In list", "Bank source", "DETECT (peer group)", "Profile", ""),
          c("relationship_start_date", "DATE", "Required", "Date the customer first held an active product at the bank.", DF, "2021-09-14", "<= every enrolled_date", "Bank source", "DETECT (history length)", "Profile", ""),
          c("n_branches", "INTEGER", "Optional", "Number of operating branches or outlets.", ">= 1", "3", ">= 1", "Bank source", "INVESTIGATE", "Profile", ""),
          c("group_id", "STRING", "Optional", "Corporate group key when several customers belong to one group.", "GRP-####", "GRP-0007", "Group members share group_id", "Bank source", "INVESTIGATE", "Profile", ""),
          c("parent_customer_id", "STRING", "Optional", "Parent entity inside the group.", "CUS-######", "CUS-000100", "Must exist in customers; not self", "Bank source", "INVESTIGATE", "Profile", "FK -> customers.customer_id"),
          c("rm_id", "STRING", "Required", "Relationship manager (or pooled desk for micro customers) currently assigned.", "RM-###", "RM-014", "Exactly one per customer", "Bank source", "RECOMMEND", "Portfolio, Recommendations", ""),
          c("customer_status", "ENUM", "Required", "Current relationship status as recorded by the bank.", "enum: customer_status", "active", "In list", "Bank source", "DETECT", "Portfolio", ""),
          c("record_known_at", TS, "Required", "When this version of the customer record became known. Changes are also logged in context_events.", TSF, "2021-09-14T09:00:00+03:00", "", "Bank source", "DETECT (as-of replay)", "", ""),
      ], "≈500 per dataset")

table("accounts", "1 Reference", "essential", "One row per account",
      "Links each account to its customer and states what the account is used for (operating, collection, payroll ...). Required for internal transfers, balances and settlement routing.",
      "account_id", "Generator / core banking extract", "DETECT, INVESTIGATE, UI profile",
      [
          c("account_id", "STRING", "Required", "Stable pseudonymous account key. Never a real IBAN.", "ACC-########", "ACC-00001234", "Unique", "Bank source", "ALL", "Profile", "PK"),
          c("customer_id", "STRING", "Required", "Owner of the account.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "Profile", "FK -> customers.customer_id"),
          c("account_use", "ENUM", "Required", "Business purpose of the account. STC Bank's terms mention a collection account.", "enum: account_use", "operating", "In list", "Bank source", "DETECT", "Profile", ""),
          c("currency", "ENUM", "Required", "Account currency.", "enum: currency", "SAR", "In list", "Bank source", "DQ", "Profile", ""),
          c("is_primary_operating", "BOOLEAN", "Required", "TRUE for the customer's main operating account.", "TRUE / FALSE", "TRUE", "Exactly one TRUE per active customer", "Bank source", "DETECT", "Profile", ""),
          c("opened_date", "DATE", "Required", "Account opening date.", DF, "2021-09-14", ">= customers.relationship_start_date", "Bank source", "DETECT", "Profile", ""),
          c("closed_date", "DATE", "Optional", "Closing date; empty while open.", DF, "", "> opened_date", "Bank source", "DETECT", "Profile", ""),
          c("account_status", "ENUM", "Required", "Current status.", "enum: account_status", "active", "closed requires closed_date", "Bank source", "DETECT", "Profile", ""),
      ], "≈1.5k per dataset")

table("products", "1 Reference", "essential", "One row per product or service code (catalogue)",
      "Product catalogue with expected usage cycle and how well each product is evidenced publicly for STC Bank. Pre-filled in this workbook (reference content, not customer data).",
      "product_code", "Design team (this workbook)", "DETECT (applicability), UI",
      [
          c("product_code", "ENUM", "Required", "Product or service code.", "enum: product_code", "PAYROLL", "Unique", "Reference", "ALL", "Profile", "PK"),
          c("product_name", "STRING", "Required", "Readable name.", "free text", "Payroll payment (Mudad / WPS)", "", "Reference", "UI", "Profile", ""),
          c("family", "STRING", "Required", "Indicator family the product belongs to.", "collections / payments / payroll / liquidity / merchant / financing / channel", "payroll", "", "Reference", "DETECT (breadth)", "", ""),
          c("expected_cycle", "ENUM", "Required", "How often normal usage is expected. Sets the monitoring grain.", "enum: expected_cycle", "monthly", "In list", "Reference", "DETECT", "", ""),
          c("dormancy_days", "INTEGER", "Required", "Days without usage before an enrolled product counts as inactive. ASSUMPTION, tune on dev.", "integer", "45", "> 0", "Reference", "DETECT", "", ""),
          c("public_status", "ENUM", "Required", "How the product is evidenced for STC Bank.", "enum: public_status", "verified_public_page", "In list", "Reference", "UI (honesty)", "", ""),
          c("initial_scope", "ENUM", "Required", "Whether the product is simulated in the first version.", "enum: initial_scope", "essential", "In list", "Reference", "", "", ""),
          c("source_ref", "STRING", "Required", "Source ID from the Sources_Assumptions sheet.", "SRC-##", "SRC-03", "Must exist in Sources_Assumptions", "Reference", "", "", ""),
      ], "15 (pre-filled)", filled=True)

table("product_enrollments", "1 Reference", "essential", "One row per customer × product × enrolment period",
      "Which products each customer actually uses, since when, and on which account. Without it the system would penalise customers for products they never had.",
      "enrollment_id", "Generator / product systems", "DETECT (applicability state), UI profile",
      [
          c("enrollment_id", "STRING", "Required", "Enrolment key.", "ENR-########", "ENR-00004567", "Unique", "Bank source", "DETECT", "", "PK"),
          c("customer_id", "STRING", "Required", "Customer.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "Profile", "FK -> customers.customer_id"),
          c("product_code", "ENUM", "Required", "Product enrolled.", "enum: product_code", "POS", "Must exist in products", "Bank source", "DETECT", "Profile", "FK -> products.product_code"),
          c("account_id", "STRING", "Conditional", "Settlement or debit account for the product. Required for POS, ECOM, QR, PAYROLL.", "ACC-########", "ACC-00001234", "Account belongs to the same customer", "Bank source", "DETECT", "", "FK -> accounts.account_id"),
          c("merchant_id", "STRING", "Conditional", "Merchant ID (MID) issued per subscribed acquiring service. Required for POS, ECOM, QR.", "MID-######", "MID-004512", "", "Bank source", "DETECT", "Profile", ""),
          c("enrollment_status", "ENUM", "Required", "Status of this enrolment period.", "enum: enrollment_status", "active", "In list", "Bank source", "DETECT", "Profile", ""),
          c("enrolled_date", "DATE", "Required", "Start of the enrolment period.", DF, "2022-01-10", ">= relationship_start_date", "Bank source", "DETECT (history length)", "Profile", ""),
          c("ended_date", "DATE", "Optional", "End of the enrolment period; empty while active.", DF, "", "> enrolled_date", "Bank source", "DETECT", "Profile", ""),
          c("expected_cycle_day", "INTEGER", "Optional", "Expected day of the cycle, e.g. payday 27 for monthly payroll. Payday 27 is an ASSUMPTION.", "1-31", "27", "1..31", "Bank source", "DETECT (timing drift)", "", ""),
      ], "≈4k per dataset")

table("counterparties", "1 Reference", "essential", "One row per counterparty account token",
      "Who money comes from and goes to, without real identities. Holds the only evidence that a destination belongs to the customer itself at another bank, and since when that is known.",
      "counterparty_token", "Generator / payments data", "DETECT (payer churn, leakage), INVESTIGATE, EXPLAIN",
      [
          c("counterparty_token", "STRING", "Required", "Pseudonymous token of a counterparty account (hash of IBAN). Never the real IBAN.", "CPT-##########", "CPT-0000098765", "Unique", "Bank source", "DETECT", "Investigation", "PK"),
          c("bank_code", "STRING", "Required", "Bank of the counterparty account ('STCB' for this bank).", "4-letter code", "OTHR", "Pseudonymous code list; no real bank names in synthetic data", "Bank source", "DETECT", "Investigation", ""),
          c("counterparty_kind", "ENUM", "Required", "Type of counterparty.", "enum: counterparty_kind", "business", "In list", "Bank source", "INVESTIGATE", "Investigation", ""),
          c("owner_customer_id", "STRING", "Optional", "Filled ONLY when the account is verified as belonging to a monitored customer (its own account elsewhere).", "CUS-######", "", "Requires ownership_basis != none", "Bank source", "DETECT (leakage)", "Investigation", "FK -> customers.customer_id"),
          c("ownership_basis", "ENUM", "Required", "How ownership was established. 'none' means unknown: never treat as own account.", "enum: ownership_basis", "none", "In list", "Bank source", "DETECT, EXPLAIN", "Investigation", ""),
          c("ownership_verified_at", TS, "Conditional", "When ownership became known. Earlier transactions are not re-labelled as own-account flows before this time.", TSF, "", "Required if owner_customer_id is set", "Bank source", "DETECT (as-of replay)", "", ""),
          c("first_seen_date", "DATE", "Required", "First transaction with this counterparty.", DF, "2022-03-01", "", "Derived", "DETECT (new vs lost payers)", "Investigation", ""),
      ], "≈40k per dataset")

table("terminals", "1 Reference", "essential", "One row per POS / SoftPOS terminal",
      "Terminal and branch structure, so that a terminal going silent (an early POS signal) can be told apart from a terminal swap or a branch closure.",
      "terminal_id", "Generator / acquiring system", "DETECT (terminal silence), INVESTIGATE",
      [
          c("terminal_id", "STRING", "Required", "Terminal key.", "TRM-######", "TRM-002233", "Unique", "Bank source", "DETECT", "Investigation", "PK"),
          c("customer_id", "STRING", "Required", "Merchant customer.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("merchant_id", "STRING", "Required", "MID the terminal is attached to.", "MID-######", "MID-004512", "Matches an enrolment of the same customer", "Bank source", "DETECT", "", ""),
          c("terminal_type", "ENUM", "Required", "Physical POS or SoftPOS.", "enum: terminal_type", "pos", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("branch_label", "STRING", "Required", "Pseudonymous branch or outlet label.", "BR-##", "BR-02", "", "Bank source", "INVESTIGATE, EXPLAIN", "Investigation", ""),
          c("city", "STRING", "Optional", "City of the outlet.", "free text", "Riyadh", "", "Bank source", "INVESTIGATE", "", ""),
          c("installed_date", "DATE", "Required", "Installation date.", DF, "2022-02-01", "", "Bank source", "DETECT", "", ""),
          c("removed_date", "DATE", "Optional", "Removal date; empty while installed.", DF, "", "> installed_date", "Bank source", "DETECT", "", ""),
          c("terminal_status", "ENUM", "Required", "Current status.", "enum: terminal_status", "active", "removed requires removed_date", "Bank source", "DETECT", "", ""),
      ], "≈1k per dataset")

# ---- Layer 2: activity --------------------------------------------------------
table("transactions", "2 Activity", "essential", "One row per posting leg on a customer account (a transfer between two own accounts = two rows sharing transfer_id)",
      "All account movements except card-level merchant detail: transfers in and out (Sarie IPS / RTGS, internal, SWIFT), payroll and bulk debits, SADAD / MOI, settlement credits, financing, fees, cash.",
      "txn_id", "Generator / core ledger", "DETECT, INVESTIGATE, EXPLAIN (evidence refs)",
      [
          c("txn_id", "STRING", "Required", "Row key.", "TXN-############", "TXN-000000123456", "Unique", "Bank source", "ALL", "Investigation (drill-down)", "PK"),
          c("source_record_id", "STRING", "Required", "ID in the source system. (source_record_id, version) is the de-duplication key.", "free text", "CBS-2025-0301-998877", "(source_record_id, version) unique", "Bank source", "DQ", "", ""),
          c("version", "INTEGER", "Required", "1 for the original; +1 for each correction.", ">= 1", "1", ">= 1", "Bank source", "DQ", "", ""),
          c("account_id", "STRING", "Required", "Account the leg is posted to.", "ACC-########", "ACC-00001234", "Must exist and be open at occurred_at", "Bank source", "ALL", "", "FK -> accounts.account_id"),
          c("customer_id", "STRING", "Required", "Owner of account_id (kept for fast filtering).", "CUS-######", "CUS-000123", "Must equal accounts.customer_id", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("transfer_id", "STRING", "Conditional", "Links the two legs of an internal transfer. Required when txn_type = internal_transfer.", "TRF-##########", "TRF-0000045678", "Exactly 2 legs, equal amounts, opposite directions", "Bank source", "DETECT (internal reallocation)", "", ""),
          c("payroll_run_id", "STRING", "Conditional", "Payroll run executed by this debit. Required when txn_type = payroll_debit.", "PAY-########", "PAY-00001234", "Must exist in payroll_runs", "Bank source", "DETECT", "", "FK -> payroll_runs.payroll_run_id"),
          c("settlement_id", "STRING", "Conditional", "Merchant settlement credited by this row. Required when txn_type = card_settlement_credit.", "STL-##########", "STL-0000012345", "Must exist in settlements", "Bank source", "DETECT", "", "FK -> settlements.settlement_id"),
          c("original_txn_id", "STRING", "Conditional", "Original row for a reversal or correction.", "TXN-############", "", "Must exist; same account", "Bank source", "DQ", "", "FK -> transactions.txn_id"),
          c("occurred_at", TS, "Required", "When the payment instruction was executed.", TSF, "2025-03-01T10:15:00+03:00", "", "Bank source", "DETECT", "Investigation", ""),
          c("value_date", "DATE", "Required", "Value date. After cut-off or on Fri/Sat/holidays it moves to the next business day.", DF, "2025-03-02", "value_date >= DATE(occurred_at)", "Bank source", "DETECT", "", ""),
          AVAIL(),
          c("direction", "ENUM", "Required", "Credit (money in) or debit (money out) from the customer's view.", "enum: direction", "credit", "In list", "Bank source", "DETECT", "", ""),
          c("txn_type", "ENUM", "Required", "Operational type of the movement.", "enum: txn_type", "transfer_in", "In list; consistent with rail", "Bank source", "DETECT", "Investigation", ""),
          c("purpose_code", "ENUM", "Optional", "Purpose given on the payment instruction, when provided.", "enum: purpose_code", "supplier_payment", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("rail", "ENUM", "Required", "Payment rail used.", "enum: rail", "SARIE_IPS", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("channel", "ENUM", "Required", "Channel the instruction came through (portal, app, B2B API ...).", "enum: channel", "business_portal", "In list", "Bank source", "INVESTIGATE (channel shift)", "", ""),
          c("counterparty_token", "STRING", "Conditional", "Other side of the payment. Required for transfers, SWIFT and bill payments.", "CPT-##########", "CPT-0000098765", "Must exist in counterparties", "Bank source", "DETECT (payers, leakage)", "Investigation", "FK -> counterparties.counterparty_token"),
          c("currency", "ENUM", "Required", "Original currency.", "enum: currency", "SAR", "In list", "Bank source", "DQ", "", ""),
          c("amount_orig", "DECIMAL(18,2)", "Required", "Amount in original currency, always positive (direction gives the sign).", "> 0", "12500.00", "> 0", "Bank source", "DETECT", "", ""),
          c("fx_rate", "DECIMAL(12,6)", "Required", "Rate to SAR (1 for SAR).", "> 0", "1.000000", "= 1 when currency = SAR", "Bank source", "DQ", "", ""),
          c("amount_sar", "DECIMAL(18,2)", "Required", "Amount in SAR.", "> 0", "12500.00", "= amount_orig × fx_rate (±0.01)", "Derived", "DETECT", "Investigation", ""),
          c("status", "ENUM", "Required", "Posting status. Only posted rows count as activity; rejected rows feed the rejection indicator.", "enum: txn_status", "posted", "In list", "Bank source", "DETECT", "", ""),
          c("reject_reason", "ENUM", "Conditional", "Required when status = rejected or failed.", "enum: reject_reason", "", "In list", "Bank source", "DETECT (liquidity stress)", "Investigation", ""),
      ], "3–5M per dataset")

table("payroll_runs", "2 Activity", "essential", "One row per payroll file (customer × payroll month × file)",
      "Payroll at run level: when it was expected, submitted and paid, how many employees were paid. No employee-level or personal data.",
      "payroll_run_id", "Generator / payroll file system", "DETECT (headcount, timing), INVESTIGATE",
      [
          c("payroll_run_id", "STRING", "Required", "Payroll file key.", "PAY-########", "PAY-00001234", "Unique", "Bank source", "DETECT", "Investigation", "PK"),
          c("customer_id", "STRING", "Required", "Employer customer.", "CUS-######", "CUS-000123", "Must exist; PAYROLL enrolled", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("account_id", "STRING", "Required", "Debit account.", "ACC-########", "ACC-00001234", "Belongs to the customer", "Bank source", "DETECT", "", "FK -> accounts.account_id"),
          c("branch_label", "STRING", "Optional", "Branch the file covers when files are split by branch.", "BR-##", "BR-01", "", "Bank source", "INVESTIGATE", "Investigation", ""),
          c("payroll_month", "STRING", "Required", "Month the salaries relate to.", "YYYY-MM", "2025-02", "Pattern ^[0-9]{4}-[0-9]{2}$", "Bank source", "DETECT", "", ""),
          c("expected_pay_date", "DATE", "Required", "Expected payday from the enrolment cycle.", DF, "2025-02-27", "", "Derived", "DETECT (timing drift)", "", ""),
          c("submitted_at", TS, "Optional", "When the file was submitted; empty if never submitted.", TSF, "2025-02-25T14:00:00+03:00", "", "Bank source", "DETECT", "", ""),
          c("executed_date", "DATE", "Optional", "Date salaries were paid.", DF, "2025-02-27", ">= DATE(submitted_at)", "Bank source", "DETECT", "", ""),
          c("headcount_submitted", "INTEGER", "Required", "Employees in the submitted file.", ">= 0", "42", ">= 0", "Bank source", "DETECT", "Profile", ""),
          c("headcount_paid", "INTEGER", "Required", "Employees actually paid.", ">= 0", "42", "<= headcount_submitted", "Bank source", "DETECT", "Profile", ""),
          c("total_paid_sar", "DECIMAL(18,2)", "Required", "Total paid.", ">= 0", "214500.00", "Equals the linked payroll_debit amount", "Bank source", "DETECT", "Profile", ""),
          c("wps_file_flag", "BOOLEAN", "Optional", "TRUE when a WPS file was produced for Mudad. Availability to the bank is an ASSUMPTION.", "TRUE / FALSE", "TRUE", "", "Bank source", "INVESTIGATE", "", ""),
          c("status", "ENUM", "Required", "Run status.", "enum: payroll_status", "executed", "In list", "Bank source", "DETECT", "", ""),
          AVAIL(),
      ], "≈15k per dataset")

table("merchant_activity_daily", "2 Activity", "essential", "One row per terminal × day (POS / SoftPOS) or merchant × channel × day (e-commerce, QR)",
      "Merchant acceptance at a grain that shows terminal silence, channel mix, refunds and ticket size without storing every card transaction.",
      "activity_id", "Generator / acquiring and gateway systems", "DETECT, INVESTIGATE, UI trends",
      [
          c("activity_id", "STRING", "Required", "Row key.", "MAD-############", "MAD-000000045678", "Unique; (terminal_id or merchant_id, acceptance_channel, activity_date) unique", "Bank source", "DETECT", "", "PK"),
          c("customer_id", "STRING", "Required", "Merchant customer.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("merchant_id", "STRING", "Required", "MID.", "MID-######", "MID-004512", "Matches an enrolment", "Bank source", "DETECT", "", ""),
          c("terminal_id", "STRING", "Conditional", "Required for pos / softpos rows; empty for ecom.", "TRM-######", "TRM-002233", "Terminal installed on activity_date", "Bank source", "DETECT (terminal silence)", "", "FK -> terminals.terminal_id"),
          c("acceptance_channel", "ENUM", "Required", "How the payment was accepted.", "enum: acceptance_channel", "pos", "In list; matches product enrolment", "Bank source", "DETECT (channel shift)", "Early warning", ""),
          c("activity_date", "DATE", "Required", "Business date of the sales.", DF, "2025-03-01", "", "Bank source", "DETECT", "", ""),
          c("n_sales", "INTEGER", "Required", "Approved sale transactions (0 is a real zero when the feed is complete).", ">= 0", "86", ">= 0", "Bank source", "DETECT", "", ""),
          c("gross_sales_sar", "DECIMAL(18,2)", "Required", "Value of approved sales.", ">= 0", "7450.00", ">= 0", "Bank source", "DETECT", "", ""),
          c("n_refunds", "INTEGER", "Required", "Refunds processed.", ">= 0", "1", ">= 0", "Bank source", "DETECT", "", ""),
          c("refund_sar", "DECIMAL(18,2)", "Required", "Refund value.", ">= 0", "120.00", ">= 0", "Bank source", "DETECT", "", ""),
          c("reversal_chargeback_sar", "DECIMAL(18,2)", "Required", "Reversals and chargebacks deducted.", ">= 0", "0.00", ">= 0", "Bank source", "DETECT", "", ""),
          c("n_failed_auth", "INTEGER", "Optional", "Declined or failed authorisations.", ">= 0", "4", ">= 0", "Bank source", "INVESTIGATE", "", ""),
          c("mada_share", "DECIMAL(5,4)", "Optional", "Share of sales value paid with mada.", "0–1", "0.7200", "0..1", "Bank source", "INVESTIGATE", "", ""),
          c("settlement_id", "STRING", "Required", "Settlement batch that pays these sales.", "STL-##########", "STL-0000012345", "Must exist", "Bank source", "DETECT", "", "FK -> settlements.settlement_id"),
          AVAIL(),
      ], "3–4M per dataset")

table("settlements", "2 Activity", "essential", "One row per merchant settlement batch",
      "When merchant money was due and when it actually reached the customer's account. Settlement delays are a service problem that often comes before a merchant leaves.",
      "settlement_id", "Generator / acquiring system", "DETECT (delay rate), INVESTIGATE, RECOMMEND",
      [
          c("settlement_id", "STRING", "Required", "Settlement key.", "STL-##########", "STL-0000012345", "Unique", "Bank source", "DETECT", "Investigation", "PK"),
          c("customer_id", "STRING", "Required", "Merchant customer.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("merchant_id", "STRING", "Required", "MID.", "MID-######", "MID-004512", "", "Bank source", "DETECT", "", ""),
          c("acceptance_channel", "ENUM", "Required", "Channel settled.", "enum: acceptance_channel", "pos", "In list", "Bank source", "DETECT", "", ""),
          c("business_date", "DATE", "Required", "Sales date covered.", DF, "2025-03-01", "", "Bank source", "DETECT", "", ""),
          c("expected_settlement_at", TS, "Required", "When funds were due under the merchant terms.", TSF, "2025-03-02T08:00:00+03:00", ">= business_date", "Bank source", "DETECT", "", ""),
          c("actual_settlement_at", TS, "Optional", "When funds were credited; empty while pending.", TSF, "2025-03-02T08:05:00+03:00", "", "Bank source", "DETECT", "Investigation", ""),
          c("gross_sar", "DECIMAL(18,2)", "Required", "Net sales covered (sales − refunds − reversals).", ">= 0", "7330.00", "= Σ linked merchant_activity_daily net", "Derived", "DQ", "", ""),
          c("fee_sar", "DECIMAL(18,2)", "Required", "Merchant fees (MDR) deducted.", ">= 0", "58.64", ">= 0", "Bank source", "INVESTIGATE", "", ""),
          c("net_sar", "DECIMAL(18,2)", "Required", "Amount credited.", ">= 0", "7271.36", "= gross_sar − fee_sar", "Derived", "DQ", "", ""),
          c("settlement_account_id", "STRING", "Required", "Account credited.", "ACC-########", "ACC-00001234", "Belongs to the customer", "Bank source", "DETECT", "", "FK -> accounts.account_id"),
          c("settlement_status", "ENUM", "Required", "Status.", "enum: settlement_status", "settled", "delayed if actual > expected", "Bank source", "DETECT", "Early warning", ""),
          c("delay_reason", "ENUM", "Conditional", "Required when status is delayed or held.", "enum: delay_reason", "", "In list", "Bank source", "INVESTIGATE", "Investigation", ""),
          AVAIL(),
      ], "≈0.5M per dataset")

table("daily_balances", "2 Activity", "essential", "One row per account × day",
      "End-of-day balances on every account, the basis of the operating-balance indicator and of reconciliation tests.",
      "account_id + balance_date", "Generator / core ledger", "DETECT (balance buffer), DQ (reconciliation)",
      [
          c("account_id", "STRING", "Required", "Account.", "ACC-########", "ACC-00001234", "Must exist and be open", "Bank source", "DETECT", "", "PK, FK -> accounts.account_id"),
          c("balance_date", "DATE", "Required", "Calendar date.", DF, "2025-03-01", "One row per open account per day", "Bank source", "DETECT", "", "PK"),
          c("customer_id", "STRING", "Required", "Owner (fast filtering).", "CUS-######", "CUS-000123", "= accounts.customer_id", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("closing_balance_sar", "DECIMAL(18,2)", "Required", "End-of-day ledger balance.", "any", "184220.55", "Δ day-on-day = Σ posted transactions that day", "Bank source", "DETECT", "Profile, Early warning", ""),
          c("available_balance_sar", "DECIMAL(18,2)", "Optional", "End-of-day available balance (after holds).", "any", "180000.00", "<= closing_balance_sar", "Bank source", "INVESTIGATE", "", ""),
          AVAIL(),
      ], "≈1M per dataset")

table("facilities", "2 Activity", "optional", "One row per facility × month-end snapshot",
      "Financing context (POS, working-capital, capex financing). Not a decline signal on its own; raises priority and adds credit-risk context.",
      "facility_id + as_of_date", "Generator / lending system", "RECOMMEND (priority), INVESTIGATE",
      [
          c("facility_id", "STRING", "Required", "Facility key.", "FAC-######", "FAC-000321", "", "Bank source", "INVESTIGATE", "Profile", "PK"),
          c("as_of_date", "DATE", "Required", "Month-end snapshot date.", DF, "2025-02-28", "Month end", "Bank source", "INVESTIGATE", "", "PK"),
          c("customer_id", "STRING", "Required", "Borrower.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "ALL", "", "FK -> customers.customer_id"),
          c("product_code", "ENUM", "Required", "POS_FIN, WC_FIN or CAPEX_FIN.", "enum: product_code", "POS_FIN", "Financing products only", "Bank source", "INVESTIGATE", "Profile", "FK -> products.product_code"),
          c("limit_sar", "DECIMAL(18,2)", "Required", "Approved limit.", "> 0", "500000.00", "> 0", "Bank source", "INVESTIGATE", "Profile", ""),
          c("drawn_sar", "DECIMAL(18,2)", "Required", "Outstanding amount.", ">= 0", "320000.00", "<= limit_sar", "Bank source", "INVESTIGATE", "Profile", ""),
          c("maturity_date", "DATE", "Required", "Final maturity.", DF, "2026-01-31", "", "Bank source", "RECOMMEND", "Recommendations", ""),
          c("days_past_due", "INTEGER", "Required", "Days past due at snapshot.", ">= 0", "0", ">= 0", "Bank source", "INVESTIGATE", "Profile", ""),
          c("facility_status", "ENUM", "Required", "Status.", "enum: facility_status", "active", "In list", "Bank source", "INVESTIGATE", "", ""),
          AVAIL(),
      ], "≈3k per dataset")

# ---- Layer 3: context and data quality -------------------------------------------
table("calendar", "3 Context & quality", "essential", "One row per date",
      "Gregorian and Hijri (Umm al-Qura) calendar, business days and seasonal events. Supports day / week / month / year aggregation and seasonal baselines.",
      "calendar_date", "Generated from hijridate (Umm al-Qura) + SAMA holiday notices", "DETECT (baselines), INVESTIGATE (seasonality), UI axes",
      [
          c("calendar_date", "DATE", "Required", "Gregorian date.", DF, "2025-03-01", "Unique, continuous", "Reference", "ALL", "All (time axes)", "PK"),
          c("week_start_date", "DATE", "Required", "Sunday that starts the Saudi business week containing the date.", DF, "2025-02-23", "Is a Sunday", "Derived", "DETECT (weekly grain)", "", ""),
          c("month", "STRING", "Required", "Gregorian month.", "YYYY-MM", "2025-03", "", "Derived", "DETECT (monthly grain)", "", ""),
          c("year", "INTEGER", "Required", "Gregorian year.", "YYYY", "2025", "", "Derived", "MEASURE (yearly review)", "", ""),
          c("hijri_date", "STRING", "Required", "Umm al-Qura Hijri date.", "YYYY-MM-DD (AH)", "1446-09-01", "", "Reference", "DETECT", "Investigation", ""),
          c("hijri_month", "INTEGER", "Required", "Hijri month number.", "1–12", "9", "1..12", "Reference", "DETECT", "", ""),
          c("is_business_day", "BOOLEAN", "Required", "FALSE on Friday, Saturday and banking holidays.", "TRUE / FALSE", "FALSE", "", "Reference", "DETECT (cut-offs)", "", ""),
          c("event_code", "ENUM", "Required", "Main seasonal event on this date ('none' otherwise).", "enum: hijri_event", "ramadan", "In list", "Reference", "DETECT, EXPLAIN", "Early warning (shading)", ""),
          c("is_salary_window", "BOOLEAN", "Required", "TRUE in the days around the assumed private-sector payday (27th: ASSUMPTION).", "TRUE / FALSE", "FALSE", "", "Reference", "DETECT", "", ""),
      ], "≈1.5k (4 years)")

table("source_coverage", "3 Context & quality", "essential", "One row per customer × source × day",
      "Whether each data feed actually arrived. Separates 'no data received' from 'no activity' so that a feed outage never looks like a customer leaving.",
      "customer_id + source_id + coverage_date", "Ingestion pipeline (real) / generator outage injector (synthetic)", "DETECT (applicability state), EXPLAIN (missing info), DQ",
      [
          c("customer_id", "STRING", "Required", "Customer, or ALL for a feed-wide row.", "CUS-###### or ALL", "CUS-000123", "Must exist or = ALL", "Bank source", "DETECT", "", "PK"),
          c("source_id", "ENUM", "Required", "Data feed.", "enum: source_id", "acquiring", "In list", "Bank source", "DETECT", "Investigation", "PK"),
          c("coverage_date", "DATE", "Required", "Business date covered.", DF, "2025-03-01", "", "Bank source", "DETECT", "", "PK"),
          c("expected", "BOOLEAN", "Required", "TRUE if records were expected that day (product enrolled and source normally sends).", "TRUE / FALSE", "TRUE", "", "Derived", "DETECT", "", ""),
          c("records_received", "INTEGER", "Required", "Rows received for this customer, source and date.", ">= 0", "3", ">= 0", "Bank source", "DQ", "", ""),
          c("coverage_state", "ENUM", "Required", "Feed state. Anything other than complete changes the dependent indicators' applicability state.", "enum: coverage_state", "complete", "In list", "Derived", "DETECT, EXPLAIN", "Investigation (data gaps)", ""),
          c("delay_hours", "DECIMAL(8,2)", "Optional", "Hours between expected and actual arrival.", ">= 0", "0.00", ">= 0", "Derived", "DQ", "", ""),
          AVAIL("DETECT (as-of replay)"),
      ], "≈3M per dataset (can be stored as exceptions only)")

table("context_events", "3 Context & quality", "essential", "One row per documented event (customer, sector, region or bank-wide)",
      "Known explanations that the numbers alone cannot show: branch opened or closed, terminal swapped, payday changed, bank incident, sector shock, RM change. Visible to detection only from known_at.",
      "context_event_id", "Generator (synthetic) / CRM and operations logs (real)", "INVESTIGATE (alternative explanations), EXPLAIN",
      [
          c("context_event_id", "STRING", "Required", "Event key.", "CTX-########", "CTX-00000321", "Unique", "Bank source", "INVESTIGATE", "Investigation", "PK"),
          c("scope", "ENUM", "Required", "Who the event applies to.", "enum: context_scope", "customer", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("customer_id", "STRING", "Conditional", "Required when scope = customer.", "CUS-######", "CUS-000123", "Must exist", "Bank source", "INVESTIGATE", "", "FK -> customers.customer_id"),
          c("sector", "ENUM", "Conditional", "Required when scope = sector.", "enum: sector", "", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("region", "ENUM", "Conditional", "Required when scope = region.", "enum: region", "", "In list", "Bank source", "INVESTIGATE", "", ""),
          c("event_type", "ENUM", "Required", "What happened.", "enum: context_event_type", "branch_closed", "In list", "Bank source", "INVESTIGATE, EXPLAIN", "Investigation", ""),
          c("effective_date", "DATE", "Required", "When it took effect.", DF, "2025-01-15", "", "Bank source", "INVESTIGATE", "Investigation", ""),
          c("end_date", "DATE", "Optional", "When it ended (incidents, temporary closures).", DF, "", ">= effective_date", "Bank source", "INVESTIGATE", "", ""),
          c("known_at", TS, "Required", "When the bank knew about it. Controls visibility in replay, not effective_date.", TSF, "2025-01-20T09:00:00+03:00", "", "Bank source", "DETECT (as-of replay)", "", ""),
          c("description", "STRING", "Optional", "Short neutral note. No personal data.", "<= 200 chars", "Outlet BR-02 closed for renovation", "<= 200 chars; no names", "Bank source", "EXPLAIN", "Investigation", ""),
      ], "≈2k per dataset")

table("sector_benchmarks", "3 Context & quality", "optional", "One row per sector × metric × week",
      "REAL public aggregates (SAMA weekly POS via KAPSARC) used only as sector context: 'is the whole sector down?'. Never treated as customer records.",
      "sector + metric_code + period_start", "Loader from data/original (read-only source)", "INVESTIGATE (peer comparison)",
      [
          c("sector", "ENUM", "Required", "Sector (mapped from the SAMA sector name).", "enum: sector", "restaurants_cafes", "Mapping documented", "Reference", "INVESTIGATE", "Investigation", "PK"),
          c("metric_code", "ENUM", "Required", "Metric.", "enum: metric_code", "pos_value_weekly", "In list", "Reference", "INVESTIGATE", "", "PK"),
          c("period_start", "DATE", "Required", "Week start.", DF, "2025-03-02", "", "Reference", "INVESTIGATE", "", "PK"),
          c("value", "DECIMAL(18,2)", "Required", "Value in the stated unit.", "number", "(real value)", "", "Reference", "INVESTIGATE", "Investigation", ""),
          c("unit", "STRING", "Required", "Unit, e.g. 'thousand SAR'.", "free text", "thousand SAR", "", "Reference", "", "", ""),
          c("data_origin", "ENUM", "Required", "Always REAL_PUBLIC_AGGREGATE.", "enum: data_origin", "REAL_PUBLIC_AGGREGATE", "= REAL_PUBLIC_AGGREGATE", "Reference", "UI", "Investigation (badge)", ""),
          c("published_at", "DATE", "Required", "Assumed publication date (week end + 7–14 days: ASSUMPTION).", DF, "2025-03-15", ">= period_start", "Reference", "DETECT (as-of replay)", "", ""),
          c("source_ref", "STRING", "Required", "Source ID.", "SRC-##", "SRC-10", "", "Reference", "", "", ""),
      ], "≈5k (17 sectors × 270 weeks if fully pulled)")

# ---- Layer 4: system outputs -------------------------------------------------------
table("indicators", "4 System outputs", "essential", "One row per indicator (catalogue)",
      "Definition of every detection indicator. Pre-filled in this workbook (design content). Full specification is on the Indicator_Specs sheet.",
      "indicator_code", "Design team (this workbook)", "DETECT, EXPLAIN, UI",
      [
          c("indicator_code", "STRING", "Required", "Indicator key.", "I##", "I03", "Unique", "Reference", "ALL", "Early warning", "PK"),
          c("indicator_name", "STRING", "Required", "Readable name.", "free text", "Expected-payer return rate", "", "Reference", "UI", "Early warning", ""),
          c("family", "STRING", "Required", "Indicator family (for breadth).", "free text", "collections", "", "Reference", "DETECT", "", ""),
          c("indicator_type", "ENUM", "Required", "Leading, lagging, contextual, counter-evidence or composite (a HYPOTHESIS to test on synthetic data).", "enum: indicator_type", "leading", "In list", "Reference", "DETECT, EXPLAIN", "Investigation", ""),
      ], "22 (pre-filled; see Indicator_Specs)", filled=True)

table("indicator_values", "4 System outputs", "essential", "One row per customer × indicator × period × as_of",
      "Computed indicator values with their baseline, band and state. The bridge from raw data to alerts; every chart in the early-warning screen reads from here.",
      "value_id", "DETECT step (WASHEEJ)", "INVESTIGATE, EXPLAIN, UI",
      [
          c("value_id", "STRING", "Required", "Row key.", "VAL-############", "VAL-000000012345", "Unique", "System output", "ALL", "", "PK"),
          c("customer_id", "STRING", "Required", "Customer.", "CUS-######", "CUS-000123", "Must exist", "System output", "ALL", "", "FK -> customers.customer_id"),
          c("indicator_code", "STRING", "Required", "Indicator.", "I##", "I03", "Must exist in indicators", "System output", "ALL", "Early warning", "FK -> indicators.indicator_code"),
          c("product_code", "ENUM", "Optional", "Product the value relates to (empty = relationship level).", "enum: product_code", "", "In list", "System output", "INVESTIGATE", "Early warning", "FK -> products.product_code"),
          c("grain", "ENUM", "Required", "Aggregation grain.", "enum: grain", "week", "In list", "System output", "DETECT", "", ""),
          c("period_end", "DATE", "Required", "Last date of the measured period.", DF, "2025-03-01", "", "System output", "DETECT", "Early warning (x-axis)", ""),
          c("as_of", TS, "Required", "When it was computed; only data with available_at <= as_of was used.", TSF, "2025-03-02T06:00:00+03:00", ">= period_end", "System output", "DETECT", "", ""),
          c("observed_value", "DECIMAL(18,4)", "Conditional", "Measured value. EMPTY (not 0) when the applicability state is missing_source.", "number", "0.7100", "Empty iff state in (not_applicable, not_enabled, missing_source)", "System output", "DETECT", "Early warning", ""),
          c("expected_value", "DECIMAL(18,4)", "Conditional", "Customer-specific expected value from the baseline.", "number", "0.9200", "", "System output", "DETECT", "Early warning", ""),
          c("lower_band", "DECIMAL(18,4)", "Optional", "Lower edge of the normal band.", "number", "0.8100", "<= expected_value", "System output", "DETECT", "Early warning", ""),
          c("upper_band", "DECIMAL(18,4)", "Optional", "Upper edge of the normal band.", "number", "1.0000", ">= expected_value", "System output", "DETECT", "Early warning", ""),
          c("deviation_pct", "DECIMAL(9,4)", "Conditional", "observed / expected − 1.", "fraction", "-0.2283", "", "Derived", "DETECT", "Early warning", ""),
          c("baseline_method", "ENUM", "Required", "Baseline used.", "enum: baseline_method", "B4_cycle_model", "In list", "System output", "EXPLAIN", "Investigation", ""),
          c("baseline_n_periods", "INTEGER", "Required", "Periods of history behind the baseline (low = low confidence).", ">= 0", "26", ">= 0", "System output", "EXPLAIN (confidence)", "Investigation", ""),
          c("applicability_state", "ENUM", "Required", "Applicability and coverage state (first match wins).", "enum: applicability_state", "observed", "In list", "System output", "DETECT, EXPLAIN", "Early warning", ""),
          c("signal_state", "ENUM", "Required", "Result of the detection rule for this indicator.", "enum: signal_state", "watch", "In list", "System output", "DETECT", "Early warning", ""),
          c("release_id", "STRING", "Required", "Version of features, thresholds and models used.", "REL-###", "REL-001", "", "System output", "MEASURE", "", ""),
      ], "≈1–2M per dataset")

table("assessments", "4 System outputs", "essential", "One row per customer × as_of (latest row = current state; rows with alert_state != no_alert are alerts)",
      "The system's judgement for a customer at a point in time: classification, change type, scope, confidence and priority. Also carries the alert life-cycle, so no separate alerts table is needed.",
      "assessment_id", "DETECT + INVESTIGATE steps (WASHEEJ)", "UI portfolio, early warning, investigation; RECOMMEND; MEASURE",
      [
          c("assessment_id", "STRING", "Required", "Row key.", "ASM-##########", "ASM-0000004321", "Unique", "System output", "ALL", "Early warning", "PK"),
          c("customer_id", "STRING", "Required", "Customer.", "CUS-######", "CUS-000123", "Must exist", "System output", "ALL", "Portfolio", "FK -> customers.customer_id"),
          c("as_of", TS, "Required", "Decision time.", TSF, "2025-03-02T06:00:00+03:00", "", "System output", "ALL", "Early warning (detection date)", ""),
          c("classification", "ENUM", "Required", "RM-facing outcome.", "enum: classification", "early_warning", "In list", "System output", "ALL", "Portfolio, Early warning", ""),
          c("change_type", "ENUM", "Required", "What kind of change the evidence points to.", "enum: change_type", "possible_relationship_deterioration", "In list", "System output", "EXPLAIN", "Investigation", ""),
          c("scope", "ENUM", "Required", "Product-level or relationship-level.", "enum: assessment_scope", "multi_product", "In list", "System output", "EXPLAIN", "Early warning", ""),
          c("affected_products", "STRING", "Optional", "Comma-separated product codes involved.", "CODE,CODE", "POS,PAYROLL", "Each code in products", "System output", "UI", "Early warning", ""),
          c("onset_date", "DATE", "Optional", "Estimated start of the change.", DF, "2025-01-12", "<= DATE(as_of)", "System output", "EXPLAIN", "Investigation (when did it begin)", ""),
          c("families_in_watch_n", "INTEGER", "Required", "Independent indicator families in watch or breach (breadth).", ">= 0", "3", ">= 0", "System output", "DETECT", "Investigation", ""),
          c("supporting_n", "INTEGER", "Required", "Evidence items that support the classification.", ">= 0", "4", "= count in evidence_items", "System output", "EXPLAIN", "Investigation", ""),
          c("contradicting_n", "INTEGER", "Required", "Evidence items that contradict it.", ">= 0", "1", "= count in evidence_items", "System output", "EXPLAIN", "Investigation", ""),
          c("missing_info_n", "INTEGER", "Required", "Items of missing information.", ">= 0", "1", "= count in evidence_items", "System output", "EXPLAIN", "Investigation", ""),
          c("confidence", "ENUM", "Required", "Confidence label (no probability unless calibrated).", "enum: confidence", "medium", "In list", "System output", "EXPLAIN", "Early warning", ""),
          c("confidence_reason", "STRING", "Required", "Short reason, e.g. 'short history', 'feed partial'.", "<= 200 chars", "Ownership of external account verified; 26 weeks of history", "", "System output", "EXPLAIN", "Early warning", ""),
          c("priority_score", "DECIMAL(6,2)", "Optional", "Queue ordering score (0–100).", "0–100", "72.50", "0..100", "System output", "RECOMMEND", "Portfolio", ""),
          c("flow_at_risk_sar", "DECIMAL(18,2)", "Optional", "Monthly flow covered by affected products (size of what is at stake, not revenue).", ">= 0", "380000.00", ">= 0", "System output", "RECOMMEND", "Early warning", ""),
          c("alert_state", "ENUM", "Required", "Alert life-cycle; no_alert for healthy / contextual rows.", "enum: alert_state", "new", "In list", "System output", "RECOMMEND", "Portfolio, Early warning", ""),
          c("episode_key", "STRING", "Conditional", "Same key for repeated assessments of one episode, so re-runs do not create duplicate alerts.", "CUS-######-YYYY-WW", "CUS-000123-2025-02", "Required if alert_state != no_alert", "System output", "RECOMMEND", "", ""),
          c("report_ref", "STRING", "Optional", "ID of the agent's investigation report (numbers in it come only from tool results).", "RPT-##########", "RPT-0000001111", "", "System output", "EXPLAIN", "Investigation", ""),
          c("release_id", "STRING", "Required", "Version of the decision logic.", "REL-###", "REL-001", "", "System output", "MEASURE", "", ""),
      ], "≈25k per dataset (weekly)")

table("evidence_items", "4 System outputs", "essential", "One row per piece of evidence attached to an assessment",
      "The traceable reasons behind an assessment: what supports it, what contradicts it, which alternative explanation was checked, and what is missing. Each item points back to source rows.",
      "evidence_id", "INVESTIGATE step (tools + agent; numbers from tools only)", "EXPLAIN, UI investigation, MEASURE",
      [
          c("evidence_id", "STRING", "Required", "Row key.", "EVD-##########", "EVD-0000009876", "Unique", "System output", "EXPLAIN", "Investigation", "PK"),
          c("assessment_id", "STRING", "Required", "Assessment.", "ASM-##########", "ASM-0000004321", "Must exist", "System output", "EXPLAIN", "Investigation", "FK -> assessments.assessment_id"),
          c("value_id", "STRING", "Optional", "Indicator value the item is based on.", "VAL-############", "VAL-000000012345", "Must exist", "System output", "EXPLAIN", "Investigation", "FK -> indicator_values.value_id"),
          c("role", "ENUM", "Required", "Role in the case.", "enum: evidence_role", "supports", "In list", "System output", "EXPLAIN", "Investigation", ""),
          c("statement", "STRING", "Required", "One-sentence finding built from tool numbers.", "<= 300 chars", "Expected-payer return rate fell from 0.92 to 0.71 over 8 weeks", "Every number traceable to value_id / source_refs", "System output", "EXPLAIN", "Investigation", ""),
          c("source_table", "STRING", "Required", "Table the evidence comes from.", "table name", "transactions", "Valid table name", "System output", "EXPLAIN", "Investigation (drill-down)", ""),
          c("source_refs", "STRING", "Required", "Row keys or aggregate key backing the statement.", "comma-separated IDs", "TXN-000000123456,TXN-000000123999", "Each ID exists and has available_at <= as_of", "System output", "EXPLAIN", "Investigation (drill-down)", ""),
          c("observed_from", "DATE", "Optional", "Start of the period observed.", DF, "2025-01-05", "", "System output", "EXPLAIN", "Investigation", ""),
          c("observed_to", "DATE", "Optional", "End of the period observed.", DF, "2025-03-01", ">= observed_from", "System output", "EXPLAIN", "Investigation", ""),
      ], "≈100k per dataset")

table("recommendations", "4 System outputs", "essential", "One row per recommended action",
      "Suggested next action from the fixed playbook, its reason and priority, and the RM's decision. No automatic client contact.",
      "recommendation_id", "RECOMMEND step (playbook) + RM decision in the UI", "UI recommendations, MEASURE",
      [
          c("recommendation_id", "STRING", "Required", "Row key.", "REC-########", "REC-00000456", "Unique", "System output", "RECOMMEND", "Recommendations", "PK"),
          c("assessment_id", "STRING", "Required", "Assessment.", "ASM-##########", "ASM-0000004321", "Must exist", "System output", "RECOMMEND", "Recommendations", "FK -> assessments.assessment_id"),
          c("customer_id", "STRING", "Required", "Customer.", "CUS-######", "CUS-000123", "= assessments.customer_id", "System output", "RECOMMEND", "Recommendations", "FK -> customers.customer_id"),
          c("action_code", "ENUM", "Required", "Playbook action.", "enum: action_code", "PB-DET-01", "In list", "System output", "RECOMMEND", "Recommendations", ""),
          c("rationale", "STRING", "Required", "Why this action, in one or two sentences.", "<= 400 chars", "Payroll headcount and payer return rate weakened together; external sweeps rose", "", "System output", "RECOMMEND", "Recommendations", ""),
          c("evidence_ids", "STRING", "Required", "Evidence items behind the action.", "comma-separated EVD IDs", "EVD-0000009876,EVD-0000009877", "Each exists for the same assessment", "System output", "RECOMMEND", "Recommendations", ""),
          c("priority", "ENUM", "Required", "P1 highest.", "enum: priority", "P2", "In list", "System output", "RECOMMEND", "Recommendations", ""),
          c("proposed_owner", "STRING", "Required", "Who should act (RM ID or team).", "RM-### / team", "RM-014", "", "System output", "RECOMMEND", "Recommendations", ""),
          c("proposed_due_date", "DATE", "Required", "Suggested deadline.", DF, "2025-03-09", ">= DATE(created_at)", "System output", "RECOMMEND", "Recommendations", ""),
          c("created_at", TS, "Required", "When proposed.", TSF, "2025-03-02T06:05:00+03:00", "", "System output", "RECOMMEND", "", ""),
          c("decision", "ENUM", "Required", "RM decision.", "enum: decision", "pending", "In list", "System output", "RECOMMEND", "Recommendations (approve / reject)", ""),
          c("decided_by", "STRING", "Conditional", "RM who decided. Required unless pending.", "RM-###", "", "", "System output", "MEASURE", "Recommendations", ""),
          c("decided_at", TS, "Conditional", "Decision time. Required unless pending.", TSF, "", ">= created_at", "System output", "MEASURE", "Recommendations", ""),
          c("decision_note", "STRING", "Optional", "RM's reason, especially for rejections.", "<= 400 chars", "", "No personal data", "System output", "MEASURE", "Recommendations", ""),
          c("follow_up_date", "DATE", "Optional", "When to check again.", DF, "", ">= DATE(decided_at)", "System output", "MEASURE", "Recommendations, Outcomes", ""),
      ], "≈5k per dataset")

table("outcomes", "4 System outputs", "essential", "One row per follow-up review of a recommendation",
      "What was done and what happened afterwards: was the alert valid, did behaviour improve, what was learned. Feeds lead-time and false-positive measurement.",
      "outcome_id", "RM in the UI + MEASURE step", "UI outcome tracking, MEASURE, evaluation",
      [
          c("outcome_id", "STRING", "Required", "Row key.", "OUT-########", "OUT-00000789", "Unique", "System output", "MEASURE", "Outcomes", "PK"),
          c("recommendation_id", "STRING", "Required", "Recommendation reviewed.", "REC-########", "REC-00000456", "Must exist", "System output", "MEASURE", "Outcomes", "FK -> recommendations.recommendation_id"),
          c("customer_id", "STRING", "Required", "Customer.", "CUS-######", "CUS-000123", "Must exist", "System output", "MEASURE", "Outcomes", "FK -> customers.customer_id"),
          c("action_taken", "ENUM", "Required", "Action actually carried out (may differ from the recommendation).", "enum: action_code", "PB-DET-01", "In list", "System output", "MEASURE", "Outcomes", ""),
          c("action_date", "DATE", "Optional", "When the action happened.", DF, "2025-03-05", "", "System output", "MEASURE", "Outcomes", ""),
          c("review_date", "DATE", "Required", "Date of this review.", DF, "2025-05-01", ">= action_date", "System output", "MEASURE", "Outcomes", ""),
          c("alert_validity", "ENUM", "Required", "Was the alert valid, judged at review_date.", "enum: alert_validity", "true_positive", "In list", "System output", "MEASURE", "Outcomes", ""),
          c("behaviour_after", "ENUM", "Required", "Customer behaviour since the action, from indicator_values.", "enum: behaviour_after", "improved", "In list", "System output", "MEASURE", "Outcomes", ""),
          c("observed_through", "DATE", "Required", "Last date of data considered (labels after this date are unknown, not negative).", DF, "2025-04-30", "<= review_date", "System output", "MEASURE", "Outcomes", ""),
          c("lesson_code", "ENUM", "Optional", "What was learned.", "enum: lesson_code", "signal_useful", "In list", "System output", "MEASURE", "Outcomes", ""),
          c("note", "STRING", "Optional", "Short note. No personal data.", "<= 400 chars", "", "", "System output", "MEASURE", "Outcomes", ""),
      ], "≈3k per dataset")

# ---- Layer 5: hidden evaluation ------------------------------------------------------
HIDDEN = "Hidden truth"
table("gt_scenarios", "5 Hidden evaluation", "essential", "One row per scenario instance (one customer can have one main scenario per dataset)",
      "HIDDEN ground truth: which scenario was simulated for a customer and its staged timeline. Stored in a separate folder; only the evaluation code may read it, and only after predictions are frozen.",
      "scenario_instance_id", "Generator only", "EVAL only (never DETECT / INVESTIGATE / EXPLAIN / UI)",
      [
          c("scenario_instance_id", "STRING", "Required", "Row key.", "SCN-######", "SCN-000045", "Unique", HIDDEN, "EVAL", "", "PK"),
          c("customer_id", "STRING", "Required", "Customer the scenario was applied to.", "CUS-######", "CUS-000123", "Must exist", HIDDEN, "EVAL", "", "FK -> customers.customer_id"),
          c("dataset_id", "ENUM", "Required", "Split.", "enum: dataset_id", "test", "= customers.dataset_id", HIDDEN, "EVAL", "", ""),
          c("scenario_code", "ENUM", "Required", "Scenario type from the Scenario_Catalogue.", "enum: scenario_code", "S14", "In list", HIDDEN, "EVAL", "", ""),
          c("variant", "STRING", "Optional", "Variant label; test splits include unseen variants.", "free text", "payroll_first", "", HIDDEN, "EVAL", "", ""),
          c("affected_products", "STRING", "Optional", "Products the scenario acts on.", "CODE,CODE", "PAYROLL,POS", "Each in products", HIDDEN, "EVAL", "", ""),
          c("intensity", "DECIMAL(5,4)", "Required", "Severity 0–1 (drawn per instance; no fixed % for all).", "0–1", "0.6500", "0..1", HIDDEN, "EVAL", "", ""),
          c("ew_start_date", "DATE", "Conditional", "Start of the early-warning stage (leading levers move, totals still in band).", DF, "2024-11-03", "Required for deteriorating scenarios", HIDDEN, "EVAL", "", ""),
          c("progressive_start_date", "DATE", "Conditional", "Start of visible decline.", DF, "2025-01-12", ">= ew_start_date", HIDDEN, "EVAL", "", ""),
          c("outcome_effective_date", "DATE", "Conditional", "When the outcome happened (e.g. payroll fully moved).", DF, "2025-04-27", ">= progressive_start_date", HIDDEN, "EVAL (lead time)", "", ""),
          c("outcome_type", "ENUM", "Required", "Outcome ('none' for healthy, seasonal, channel-shift scenarios).", "enum: outcome_type", "product_moved_full", "In list", HIDDEN, "EVAL", "", ""),
          c("intervention_date", "DATE", "Optional", "Simulated RM intervention (recovery scenarios).", DF, "", "", HIDDEN, "EVAL", "", ""),
          c("recovery_date", "DATE", "Optional", "When behaviour returned to band.", DF, "", ">= intervention_date", HIDDEN, "EVAL", "", ""),
          c("expected_classification", "ENUM", "Required", "Classification the system should reach (from the catalogue).", "enum: classification", "early_warning", "In list", HIDDEN, "EVAL", "", ""),
          c("seed", "INTEGER", "Required", "Random seed of the instance.", "integer", "303045", "", HIDDEN, "EVAL (reproducibility)", "", ""),
      ], "≈500 per dataset")

table("gt_scenario_events", "5 Hidden evaluation", "optional", "One row per lever change inside a scenario instance",
      "HIDDEN detail of which lever moved when (payer hazard, terminal silence, payroll headcount ...). Lets evaluation check whether each indicator fired at the right stage.",
      "gt_event_id", "Generator only", "EVAL only",
      [
          c("gt_event_id", "STRING", "Required", "Row key.", "GTE-########", "GTE-00000123", "Unique", HIDDEN, "EVAL", "", "PK"),
          c("scenario_instance_id", "STRING", "Required", "Scenario instance.", "SCN-######", "SCN-000045", "Must exist", HIDDEN, "EVAL", "", "FK -> gt_scenarios.scenario_instance_id"),
          c("lever_code", "ENUM", "Required", "Lever changed.", "enum: lever_code", "payroll_headcount", "In list", HIDDEN, "EVAL", "", ""),
          c("start_date", "DATE", "Required", "When the lever starts moving.", DF, "2024-11-03", "", HIDDEN, "EVAL", "", ""),
          c("end_date", "DATE", "Optional", "When it stops (empty = persists).", DF, "", ">= start_date", HIDDEN, "EVAL", "", ""),
          c("magnitude", "DECIMAL(9,4)", "Required", "Size of the change in the lever's own unit (documented per lever).", "number", "-0.3000", "", HIDDEN, "EVAL", "", ""),
          c("affected_object", "STRING", "Optional", "Specific terminal, account, counterparty or branch affected.", "ID", "TRM-002233", "Exists in its table", HIDDEN, "EVAL", "", ""),
      ], "≈3k per dataset")

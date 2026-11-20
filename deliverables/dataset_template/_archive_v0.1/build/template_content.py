"""Reference and design content for the WASHEEJ dataset template workbook.

Everything here is design content (definitions, catalogues, mappings, sources).
None of it is a customer or transaction record.
"""

# ---------------------------------------------------------------------------
# Sources (Sources_Assumptions sheet). status: VERIFIED = read at the source;
# SECONDARY = news / third-party; REFERENCE = research or dataset documentation.
# ---------------------------------------------------------------------------
SOURCES = [
    ("SRC-01", "AgentX Finance & Business track: STC Bank challenge 'Early Detection of Corporate Relationship Decline'", "https://www.agentx.sa/pages/finance", "Official challenge text: overview, four abilities (identify activity shifts; distinguish normal fluctuations; understand the changes; enable timely actions), four criteria. No dataset provided.", "VERIFIED (live page read 20 Nov 2026; matches 16 Nov screenshot)"),
    ("SRC-02", "STC Bank: Business", "https://stcbank.com.sa/en/business", "Business account for small, medium and large companies; POS; eCommerce; SME financing; Mudad usage figure; merchant app features.", "VERIFIED (18 Nov 2026)"),
    ("SRC-03", "STC Bank: POS", "https://stcbank.com.sa/en/pos", "mada / Visa / MasterCard / Apple Pay; multiple settlements per day; aimed at micro, SME and corporate merchants.", "VERIFIED (18 Nov 2026)"),
    ("SRC-04", "STC Bank: eCommerce", "https://stcbank.com.sa/en/ecommerce", "Payment gateway; refunds and reversals; real-time or multiple settlements.", "VERIFIED (18 Nov 2026)"),
    ("SRC-05", "STC Bank: Support / FAQ", "https://stcbank.com.sa/en/support", "Business payments, QR payments, online payments, payroll, payouts; Mudad and Musaned; transfers by phone / account / IBAN.", "VERIFIED (18 Nov 2026)"),
    ("SRC-06", "STC Bank: Product and service fees", "https://stcbank.com.sa/en/product-and-service-fees", "IPS and RTGS fees; business payment and online payment fees.", "VERIFIED (18 Nov 2026)"),
    ("SRC-07", "STC Bank: Special Terms for Corporate Channels (PDF, 66 pp.)", "https://merchant.stcbank.com.sa/assets/Corporate_Channels_Final_Draft_Approved_SAMA.pdf", "Clients incl. certified freelancers; intra-bank payments (own or other STC accounts); Sarie IPS / RTGS; SWIFT; payroll; SADAD; MOI; collections; collection account; virtual accounts; account verification; rejected payments; refunds and reversals; business day and cut-off; application form fields (Client Name, Client Brand Name).", "VERIFIED (read in full 18 Nov 2026; file name says draft)"),
    ("SRC-08", "STC Bank: POS financing and working-capital financing pages", "https://stcbank.com.sa/en/pos-financing", "POS financing sized on POS sales performance; working capital for SME liquidity.", "VERIFIED in part (search snippets; pages not read in full)"),
    ("SRC-09", "SAMA: Sarie instant payments and SARIE RTGS", "https://sama.gov.sa/en-US/payment/Pages/SARIEE.aspx", "SARIE RTGS live since 1997; instant payment system 'Sarie' launched Feb 2021 (24/7 low-value transfers). See also IBM press release 21 Apr 2021.", "VERIFIED (official page listed; launch details from SAMA news-649 and press coverage)"),
    ("SRC-10", "SAMA weekly POS statistics via KAPSARC data portal (repo copy in data/original)", "https://datasource.kapsarc.org/", "REAL national and sector weekly POS aggregates 2020-05 to 2025-07; Ramadan and Eid effects differ by sector. Licence not confirmed: do not redistribute.", "VERIFIED (repo files); licence UNVERIFIED"),
    ("SRC-11", "HRSD: Wage protection file upload service (Mudad)", "https://hrsd.gov.sa/en/ministry-services/services/wage-protection-file-upload-service", "Wage protection files are uploaded through the Mudad compliance system; banks can supply salary files.", "VERIFIED (official page, via search result)"),
    ("SRC-12", "Al Rajhi Bank: Cash management (WPS, Business 2 Business, liquidity management)", "https://www.alrajhibank.com.sa/en/Business/Cash-Management", "Peer-bank example: automatic WPS upload to Mudad; bulk transfers, government payments; sweeping and cash consolidation across accounts.", "VERIFIED (official pages, via search results). NOT an STC Bank service."),
    ("SRC-13", "SAB: Payment management services", "https://www.sab.com/en/business/Home/Corporate-Institutional-Banking/global-liquidity-and-cash-management/payment-management-services", "Peer-bank example: payroll and bulk payments with WPS return file to Mudad; collection management; local and international transfers.", "VERIFIED (official pages, via search results). NOT an STC Bank service."),
    ("SRC-14", "LabX Synthetic Banking Dataset", "https://synthetic.labx.ee/", "Structural reference: customer groups, paired payroll runs, original + converted amounts, anomaly catalogue. Only the retail part is downloadable; licence not stated; Estonia context.", "REFERENCE (page read 18–19 Nov 2026)"),
    ("SRC-15", "Berka / PKDD'99 financial dataset (repo copy)", "data/external (repo)", "Real historical Czech bank data, mostly retail accounts: base rate of large inflow drops (8.1% of accounts), month-end patterns. Licence not stated: statistics only.", "REFERENCE"),
    ("SRC-16", "UCI Online Retail II (Chen, 2012, doi:10.24432/C5CG6D, CC BY 4.0)", "https://archive.ics.uci.edu/dataset/502/online+retail+ii", "B2B buyer recurrence and churn patterns to calibrate the payer cycle. Purchases, not bank payments.", "REFERENCE (CC BY 4.0)"),
    ("SRC-17", "MBD / MBD-mini, Sber AI Lab (arXiv 2409.17587; Hugging Face ai-lab/MBD-mini)", "https://arxiv.org/abs/2409.17587", "Real anonymised corporate-client event sequences (CC BY 4.0): inter-event times, activity regularity. Targets are product purchases, not churn.", "REFERENCE (dataset card + abstract)"),
    ("SRC-18", "IBM AMLworld synthetic AML transactions (Altman et al., arXiv 2306.16424; github.com/IBM/AML-Data)", "https://arxiv.org/abs/2306.16424", "Agent-based synthetic transactions with hidden labels kept apart from features. Useful as a generator-design reference. AML labels, not relationship decline. Licence not verified.", "REFERENCE"),
    ("SRC-19", "PaySim (Lopez-Rojas, Elmir, Axelsson, 2016)", "https://www.kaggle.com/datasets/ealaxi/paysim1", "Agent-based mobile-money simulator calibrated on real logs; shows how to calibrate a simulator from aggregates. 30 days only; retail mobile money. Licence not verified.", "REFERENCE"),
    ("SRC-20", "J.P. Morgan AI Research synthetic datasets (payments, AML, customer journey)", "https://www.jpmorgan.com/synthetic-data", "Planning-based simulators that produce tabular events; datasets available on request to researchers. Reference for method only.", "REFERENCE"),
    ("SRC-21", "Assefa et al. (2020) 'Generating synthetic data in finance: opportunities, challenges and pitfalls' (arXiv 2011.01826)", "https://arxiv.org/abs/2011.01826", "Evaluation pitfalls for synthetic financial data: fidelity, privacy, and the risk of models learning the generator.", "REFERENCE"),
    ("SRC-22", "ONS industry-to-industry payment flows (with Pay.UK)", "https://www.ons.gov.uk/", "Real UK aggregates of business-to-business payments by industry. Optional shape reference for payer / payee sector mix.", "REFERENCE (licence not checked)"),
    ("SRC-23", "hijridate (Umm al-Qura calendar) Python package", "https://pypi.org/project/hijridate/", "Gregorian ↔ Hijri conversion used by the repo's calendar code.", "REFERENCE"),
    ("SRC-24", "WASHEEJ repository audit and Stage 1 design pack (internal)", "WASHEEJ_DATA_FOUNDATION_REVIEW.md; docs/data_foundation_v2/", "Synthetic holdout timing: 1% / 31% / 59% of declining customers flagged within 30 / 60 / 90 days (SYNTHETIC). Indicator specs and scenario candidates this template builds on.", "INTERNAL (synthetic results only)"),
]

ASSUMPTIONS = [
    ("ASM-01", "Private-sector payday is around the 27th of the month.", "Taken from the repo calendar code; not verified for STC Bank customers.", "calendar.is_salary_window; product_enrollments.expected_cycle_day"),
    ("ASM-02", "SAMA weekly POS data is published 7–14 days after week end.", "KAPSARC shows no publication timestamps.", "sector_benchmarks.published_at"),
    ("ASM-03", "Dormancy days per product (e.g. 45 for monthly products, 14 for daily).", "Design default; tune on the dev split only.", "products.dormancy_days"),
    ("ASM-04", "The bank can establish that an external account belongs to the customer (registered own account, beneficiary-name match or customer declaration).", "Not confirmed by STC Bank. Without it, external outflows stay 'unknown' and can never prove movement to another bank.", "counterparties.ownership_basis"),
    ("ASM-05", "WPS / Mudad file status is visible to the bank.", "Banks can upload WPS files (peer banks SRC-12/13); STC Bank's visibility is unconfirmed.", "payroll_runs.wps_file_flag"),
    ("ASM-06", "Terminal × day is enough grain for POS early warning; individual card transactions are not needed.", "Design choice to keep the dataset manageable.", "merchant_activity_daily"),
    ("ASM-07", "A merchant ID (MID) is issued per acquiring service.", "Stated in the Corporate Channels terms (SRC-07).", "product_enrollments.merchant_id"),
    ("ASM-08", "Business week runs Sunday–Thursday; Friday and Saturday are not business days.", "Corporate Channels terms define business days (SRC-07).", "calendar.is_business_day"),
    ("ASM-09", "Early-warning stage lasts 4–12 weeks and progressive stage 4–16 weeks, drawn per scenario instance.", "Simulation assumption; no public source.", "gt_scenarios dates"),
    ("ASM-10", "Realistic share of deteriorating customers is around 8%.", "Proxy from the Berka base rate of large inflow drops (SRC-15); not a bank statistic.", "prevalence split"),
    ("ASM-11", "Segment activity ranges (micro 3k–50k SAR a week ... large 5M–25M).", "Simulation assumption.", "customers.segment (generator)"),
    ("ASM-12", "Headcount per payroll file is available, but not employee-level detail.", "Privacy-preserving design choice.", "payroll_runs.headcount_*"),
]

# ---------------------------------------------------------------------------
# Products catalogue (rows of the products table; reference content)
# (code, name, family, cycle, dormancy_days, public_status, initial_scope, source)
# ---------------------------------------------------------------------------
PRODUCTS = [
    ("CASA", "Business current account", "liquidity", "daily", 30, "verified_public_page", "essential", "SRC-02"),
    ("LOCAL_TRANSFER", "Local transfers (Sarie IPS / RTGS, intra-bank)", "collections", "weekly", 30, "verified_terms_document", "essential", "SRC-07"),
    ("INTL_SWIFT", "International remittance (SWIFT)", "payments", "event", 120, "verified_terms_document", "optional", "SRC-07"),
    ("PAYROLL", "Payroll payment (Mudad / WPS)", "payroll", "monthly", 45, "verified_public_page", "essential", "SRC-05"),
    ("BULK_PAYOUT", "Bulk payouts to individuals", "payments", "event", 60, "verified_public_page", "optional", "SRC-05"),
    ("SADAD", "Utility and government bills (SADAD)", "payments", "monthly", 60, "verified_terms_document", "essential", "SRC-07"),
    ("MOI", "Ministry of Interior payments", "payments", "event", 120, "verified_terms_document", "optional", "SRC-07"),
    ("POS", "Point of sale acquiring", "merchant", "daily", 14, "verified_public_page", "essential", "SRC-03"),
    ("ECOM", "E-commerce payment gateway", "merchant", "daily", 14, "verified_public_page", "essential", "SRC-04"),
    ("QR", "QR payments", "merchant", "daily", 21, "verified_public_page", "optional", "SRC-05"),
    ("VIRTUAL_ACCOUNT", "Virtual accounts and collection reports", "collections", "weekly", 45, "verified_terms_document", "optional", "SRC-07"),
    ("B2B_API", "B2B channel (ERP / API integration)", "channel", "weekly", 30, "verified_terms_document", "optional", "SRC-07"),
    ("POS_FIN", "POS financing", "financing", "monthly", 60, "verified_public_page", "optional", "SRC-08"),
    ("WC_FIN", "Working-capital financing", "financing", "monthly", 60, "verified_public_page", "optional", "SRC-08"),
    ("CAPEX_FIN", "Capex financing", "financing", "monthly", 60, "verified_public_page", "future", "SRC-02"),
]

# ---------------------------------------------------------------------------
# Banking categories assessed (research; Banking_Categories sheet)
# (category, operation, why_it_matters, deterioration_signs, alternatives, decision, stc_status, tables)
# ---------------------------------------------------------------------------
CATEGORIES = [
    ("Local incoming transfers (collections from payers)", "Customers' clients pay invoices by Sarie IPS, RTGS or intra-bank transfer into the company's account.", "The core of 'collections' in the challenge. Payers who stop paying here are often the first visible sign that receivables are being routed elsewhere.", "Habitual payers miss their usual cycle; number of distinct payers falls; new payers stop appearing while totals still look normal.", "Lost customers (business problem), longer payment terms, seasonal billing, payers paying by card instead.", "Essential", "VERIFIED: IPS / RTGS / intra-bank in terms (SRC-07) and fees (SRC-06)", "transactions, counterparties"),
    ("Local outgoing transfers (supplier and beneficiary payments)", "The company pays suppliers, landlords and service providers from its account.", "Shows whether the bank is still the company's operating bank. Contraction cuts both sales and supplier payments; migration cuts payments here while the business carries on.", "Recurring payees no longer paid from here; payments shrink while collections hold.", "Supplier change, project end, prepayment, seasonal buying.", "Essential", "VERIFIED (SRC-07)", "transactions, counterparties"),
    ("International transfers (SWIFT)", "Import payments and foreign receipts.", "Relevant for importers and larger corporates; a silent corridor can be an early sign that trade flows moved.", "A regular corridor goes silent beyond its cycle.", "Import seasons, supplier change, FX conditions.", "Optional", "VERIFIED in terms (SRC-07); not on public business pages", "transactions"),
    ("Payroll (Mudad / WPS)", "Monthly salary file paying employees, linked to wage protection.", "The strongest relationship anchor: a company rarely moves payroll unless it is moving its main banking. Headcount and timing change before totals do.", "Fewer employees paid here while the business is stable; a branch file missing; payday drifting; partial runs.", "Real layoffs, seasonal staff, payday policy change, file split across banks for legitimate reasons.", "Essential", "VERIFIED: payroll, Mudad, Musaned (SRC-05, SRC-07)", "payroll_runs, transactions"),
    ("Internal transfers between accounts", "Moves between the company's own accounts at the bank (e.g. collection → operating) or to other STC Bank customers.", "Explains balance changes that are not a decline; needed so liquidity management is not misread as money leaving.", "Collections no longer swept to the operating account; money passes through and leaves quickly (retention leakage).", "Treasury reorganisation, new account structure.", "Essential (as counter-evidence)", "VERIFIED: intra-bank own / other STC accounts; collection account (SRC-07)", "transactions (two legs), accounts"),
    ("POS acquiring", "Card payments at the merchant's terminals, settled to the account.", "STC Bank's base is merchant-heavy; terminal-level silence is visible days after it starts, well before monthly totals fall.", "Terminals go silent while others run; transaction count falls; settlements per day fall.", "Branch renovation, terminal swap, Ramadan / Eid patterns, move to e-commerce or QR at the same bank.", "Essential", "VERIFIED (SRC-03)", "terminals, merchant_activity_daily, settlements"),
    ("E-commerce gateway", "Online card payments through the bank's gateway.", "Lets the system tell a channel shift (POS down, online up at this bank) from a real decline.", "Gateway sales fall or checkout failures rise.", "Gateway outage; customer moved online sales to marketplaces.", "Essential (for channel-shift tests)", "VERIFIED (SRC-04)", "merchant_activity_daily, settlements"),
    ("QR payments", "Static or dynamic QR acceptance.", "Another channel the merchant can shift to; must not be double-counted with POS.", "QR collections fall.", "Customers paying by card instead.", "Optional", "VERIFIED (SRC-05)", "merchant_activity_daily"),
    ("Corporate collections / virtual accounts", "Virtual account per payer or per invoice, with collection reports.", "Gives payer-level collection detail without parsing transfer references.", "Virtual accounts that used to receive money go quiet.", "Contract ends, re-linking of virtual accounts.", "Optional", "VERIFIED (SRC-07)", "accounts (virtual_parent), transactions"),
    ("Balances and operating liquidity", "End-of-day balances on all accounts.", "In the challenge text ('operating balances'). Buffers often erode before flows fall.", "Average operating balance trends down beyond its seasonal band; balance kept near zero; payments rejected for insufficient balance.", "Large purchase, dividend, payroll day, cash pooling at group level.", "Essential", "Industry standard; not a public product page", "daily_balances, transactions (rejections)"),
    ("Government and utility payments (SADAD, MOI)", "Recurring bills and government fees.", "Weak but cheap regularity signal: recurring billers paid elsewhere.", "Recurring billers no longer paid from here.", "Annual fees, bill consolidation.", "Essential (SADAD) / optional (MOI)", "VERIFIED in terms (SRC-07)", "transactions"),
    ("Financing (POS, working capital, capex)", "Credit facilities, some sized on POS sales.", "Not a decline signal by itself, but raises priority and adds credit-risk context (POS financing depends on POS sales).", "Utilisation spikes, days past due, non-renewal.", "Planned repayment, seasonal working-capital needs.", "Optional", "VERIFIED (SRC-02, SRC-08)", "facilities"),
    ("Digital banking and API usage", "Logins, initiations and approvals through portal, app and B2B API.", "Helps tell channel migration (portal → API) from disengagement.", "Fewer productive days across all channels.", "Channel change, ERP integration.", "Optional (as transactions.channel); separate log = future", "VERIFIED: portal, app, B2B channel (SRC-07)", "transactions.channel"),
    ("Direct debits / recurring payments", "Standing orders and mandates.", "Regularity signal similar to billers.", "Mandates cancelled.", "Contract end.", "Future", "Not found publicly for STC Bank business", "—"),
    ("Cash deposits and withdrawals", "Branch or machine cash handling.", "Limited for a digital bank.", "—", "—", "Optional (txn_type cash_in / cash_out)", "Not found publicly", "transactions"),
    ("Trade finance (letters of guarantee / credit)", "Guarantees and documentary credits.", "Important for corporates in general, but not evidenced for STC Bank.", "—", "—", "Future (not modelled)", "NOT found publicly (absence ≠ not offered)", "—"),
    ("Service quality (settlement delays, complaints)", "How well the bank serves the merchant.", "Service problems often come before a merchant leaves.", "Settlement delays rise; repeated complaints.", "Bank-wide incident (affects many merchants at once).", "Essential (settlement delays) / future (complaint tickets)", "Settlement timing VERIFIED as a product feature (SRC-03, SRC-04)", "settlements, context_events"),
]

# ---------------------------------------------------------------------------
# Indicators (22). Each tuple:
# code, name, family, type, measured, unit, grain, source_fields, applicable,
# baseline, context, false_pos, guard, missing, scenarios
# ---------------------------------------------------------------------------
INDICATORS = [
    ("I01", "Total collections", "collections", "lagging",
     "Σ posted third-party credits (transfer_in, swift_in) + net merchant sales (sales − refunds − reversals) across all channels. Excludes own transfers and settlement credits (sales are counted once, from merchant activity).",
     "SAR", "day → week (4-week rolling)", "transactions.amount_sar, txn_type, direction, status; merchant_activity_daily.gross_sales_sar, refund_sar, reversal_chargeback_sar; counterparties.owner_customer_id",
     "Always", "B2 pooled sector × size with Hijri features and B1 same Hijri period last year; band from customer's own residual spread", "calendar events; sector_benchmarks; context_events", "Ramadan / Eid, sector downturn, one large invoice in the base period", "Never alert on I01 alone: needs a leading or breadth signal; compare with sector peers (I19)", "Value suspended if any collection source is missing for the period", "S01–S07, S14, S16, S17"),
    ("I02", "Third-party transfer collections", "collections", "lagging",
     "Σ posted transfer_in credits from counterparties not owned by the customer, net of reversals; plus count of distinct payers.", "SAR, count", "transfer → week",
     "transactions; counterparties", "≥ 1 incoming transfer in 3 of the last 6 months", "B2 + B1", "calendar (month-end billing)", "Invoicing cycle change, a large client paying quarterly", "Read with I03 (who paid) before reading the level", "Suspended if core_ledger missing", "S07, S10, S14"),
    ("I03", "Expected-payer return rate", "collections", "leading",
     "Habitual payers (≥ 3 past payments) whose next payment was due by T and who paid within due date + tolerance ÷ habitual payers due by T. Payers not yet due are excluded.", "ratio 0–1", "payer cycle → week",
     "transactions.counterparty_token, occurred_at, amount_sar; counterparties.first_seen_date", "≥ 3 habitual payers", "B4 cycle model per payer (median interval ± robust spread)", "context_events (contract end)", "Irregular B2B payers, long contracts, holidays shifting payment dates", "Count a payer missing only after its own tolerance; require ≥ 2 top payers overdue or a sustained drop", "Payers whose period overlaps a feed gap are excluded", "S07, S12, S14, S15"),
    ("I04", "POS net sales", "merchant", "lagging",
     "Σ (gross_sales − refund − reversal_chargeback) for pos / softpos rows, by terminal, branch and total.", "SAR", "terminal-day → week",
     "merchant_activity_daily", "POS enrolled", "B2 sector Hijri by branch + B1", "calendar; sector_benchmarks; context_events (branch closure)", "Ramadan / Eid, renovation, sector downturn", "Always run the channel-compensation test with I06", "Suspended if acquiring feed missing", "S03, S04, S05, S06, S16, S17"),
    ("I05", "Active terminal ratio", "merchant", "leading",
     "Installed terminals with ≥ 1 sale in their usual active days ÷ installed terminals. Flag terminals silent for k expected-active days.", "ratio 0–1", "terminal-day → day / week",
     "terminals.installed_date, removed_date; merchant_activity_daily.n_sales", "≥ 2 installed terminals", "B3 rolling median per terminal", "context_events (terminal_swap, branch_closed)", "Terminal swap, temporary closure, Fri / holiday closing", "A remove + install on the same day is a swap, not silence; need ≥ k expected-active days", "Suspended if acquiring feed missing", "S04, S05, S14"),
    ("I06", "E-commerce + QR net sales (channel compensation)", "merchant", "counter_evidence",
     "Net sales for ecom and qr channels; and channel mix share vs POS.", "SAR, share", "merchant-channel-day → week",
     "merchant_activity_daily.acceptance_channel", "ECOM or QR enrolled", "B3", "—", "Gateway outage", "If POS ↓ and ECOM / QR ↑ at this bank with total stable ⇒ channel_shift_within_bank, no alert", "Suspended if ecom_gateway missing", "S05, S06"),
    ("I07", "Settlement delay rate", "service", "leading",
     "Settlements credited after expected_settlement_at ÷ settlements due; median delay hours.", "ratio, hours", "settlement → week",
     "settlements.expected_settlement_at, actual_settlement_at, delay_reason", "POS or ECOM enrolled", "B3 + cross-customer comparison", "context_events (bank_incident)", "Holiday cut-offs, a bank-wide incident", "If many merchants are delayed in the same window ⇒ bank_operational_issue, routed to operations, not a customer verdict", "—", "S08"),
    ("I08", "Refund and reversal rate", "merchant", "leading",
     "(refund_sar + reversal_chargeback_sar) ÷ gross_sales_sar.", "ratio", "terminal-day → week",
     "merchant_activity_daily", "POS / ECOM enrolled", "B3", "sector norms", "Product recall, promotion returns", "Context only unless with I04 / I05", "Suspended if acquiring missing", "S08, S14"),
    ("I09", "Payroll headcount paid here", "payroll", "leading",
     "headcount_paid per payroll month (total and by branch); files expected vs received.", "count", "payroll run → month",
     "payroll_runs.headcount_paid, branch_label, status", "PAYROLL enrolled with ≥ 3 runs", "B4 cycle model + B3 on count", "context_events (headcount_change, project_ended)", "Real layoffs, seasonal staff, Ramadan / Hajj staffing", "Check I11 / I01: stable business + falling headcount here = possible partial move; falling everything = contraction", "Suspended if payroll_files missing; never 'late' before the payday has passed", "S09, S14, S15, S16"),
    ("I10", "Payroll timing drift", "payroll", "leading",
     "executed_date − expected_pay_date (days); missed runs.", "days", "payroll run → month",
     "payroll_runs.expected_pay_date, executed_date, status; calendar.is_business_day", "PAYROLL enrolled", "B4", "calendar (holidays), context_events (payroll_date_change)", "Payday moved by policy, holiday shift", "A documented payroll_date_change resets the cycle", "Suspended if payroll_files missing", "S09, S14"),
    ("I11", "Supplier and beneficiary payments", "payments", "lagging",
     "Σ posted transfer_out to non-owned counterparties (purpose supplier_payment or commercial_payment) + count of recurring payees paid.", "SAR, count", "transfer → month",
     "transactions; counterparties", "Has recurring payees", "B2 + B1", "context_events (project_ended)", "Project end, supplier change, prepayment", "Discriminator: falls with sales ⇒ contraction; falls while sales hold ⇒ payments moved", "Suspended if core_ledger missing", "S10, S14, S16"),
    ("I12", "Verified external outflow ratio (retention leakage)", "liquidity", "leading",
     "Σ outflows to counterparties with owner_customer_id = this customer at another bank (ownership verified at or before T) ÷ total collections (I01). Unverified external outflows are reported separately and never counted as own.", "ratio", "transfer → week / month",
     "transactions; counterparties.owner_customer_id, ownership_basis, ownership_verified_at", "Always computable (0 when no verified accounts)", "B3 on the ratio", "context_events (ownership_change)", "Routine group cash pooling, a one-off investment transfer", "Only verified ownership counts; a token verified later never re-labels earlier periods; one-off transfers need persistence", "—", "S12, S14"),
    ("I13", "Average operating balance", "liquidity", "leading",
     "Mean of daily closing balances over operating + collection accounts.", "SAR", "account-day → week / month",
     "daily_balances; accounts.account_use", "Always", "B3 + B1, adjusted for payday", "calendar (salary window), I14", "Large purchase, payroll day, dividend, group pooling", "Watch only if it persists ≥ 3 weeks and is not explained by I14", "Days with missing balances excluded; < 80% of days ⇒ partial", "S12, S14"),
    ("I14", "Internal transfers between own accounts", "liquidity", "counter_evidence",
     "Σ matched two-leg internal transfers between the customer's own accounts.", "SAR", "transfer pair → week",
     "transactions.transfer_id, txn_type = internal_transfer", "≥ 2 accounts", "—", "—", "—", "Explains balance drops that are reallocation, not loss", "—", "S12"),
    ("I15", "International activity", "payments", "lagging",
     "Count and value of SWIFT payments by currency corridor.", "count, SAR", "transfer → month / quarter",
     "transactions (rail = SWIFT)", "≥ 4 SWIFT payments in the last 12 months", "B1 (import seasons)", "calendar", "Import seasons, supplier change", "Corridor silence counts only beyond its own cycle; low power ⇒ context, not alert alone", "—", "S11"),
    ("I16", "Recurring government / utility bills paid", "payments", "leading",
     "Recurring SADAD / MOI billers paid by their due date ÷ billers due.", "ratio", "biller payment → month",
     "transactions (rail = SADAD / MOI); counterparties", "Has recurring billers", "B4", "calendar", "Annual fees, consolidation", "Weak signal: corroboration only", "—", "S10, S14"),
    ("I17", "Rejected payment rate", "liquidity", "leading",
     "Rejected or failed debits ÷ attempted debits; share rejected for insufficient balance.", "ratio", "transaction → week",
     "transactions.status, reject_reason", "Always", "B3", "context_events (limit_change)", "New limits, technical incident", "Technical rejections across many customers ⇒ bank issue", "—", "S14"),
    ("I18", "Active products", "product", "lagging",
     "Enrolled products used within 2 × their cycle ÷ enrolled products.", "count, ratio", "enrolment → month",
     "product_enrollments; products.dormancy_days; activity tables", "Always", "—", "products.expected_cycle", "Seasonal products", "Products never enabled or not applicable never lower the score", "Per-product states inherited", "S05, S14"),
    ("I19", "Sector peer deviation", "context", "contextual",
     "Customer's deviation (I01 / I04) minus the median deviation of its sector × size peers (and the SAMA sector series where available).", "percentage points", "week",
     "indicator_values (peers); sector_benchmarks", "≥ 10 peers or a SAMA sector series", "—", "sector_benchmarks", "Small peer groups", "If peers fall equally ⇒ sector effect, not relationship", "Peers with missing data excluded", "S03, S16, S17"),
    ("I20", "Data coverage", "context", "contextual",
     "Received ÷ expected source-days per source.", "ratio", "source-day → week",
     "source_coverage", "Always", "—", "—", "—", "Sets applicability_state: missing ⇒ dependent indicators suspended (null, not zero); partial ⇒ need corroboration", "—", "S13"),
    ("I21", "Breadth of weakening", "composite", "composite",
     "Number of independent indicator families (collections, merchant, payroll, payments, liquidity, service) with an uncompensated watch or breach.", "count", "week",
     "indicator_values.signal_state; indicators.family", "Always", "—", "compensation rules (I06, I14, context_events)", "Correlated indicators counted twice", "Count families, not indicators; apply compensation first", "Suspended families are not counted as healthy or weak", "S07, S14, S15"),
    ("I22", "Facility utilisation (optional)", "financing", "contextual",
     "drawn_sar ÷ limit_sar; days past due; maturity within 90 days.", "ratio, days", "month-end",
     "facilities", "Facility held", "—", "—", "Seasonal working-capital use", "Raises priority only; never a decline verdict alone", "—", "S16"),
]

# ---------------------------------------------------------------------------
# Scenario catalogue (18). Columns follow the brief.
# id, name, profile, initial, changes, data, detection, alternative, classification,
# confidence, evidence, ui, action, ground_truth
# ---------------------------------------------------------------------------
SCENARIOS = [
    ("S01", "Healthy and stable", "Any sector and size; e.g. small logistics company", "Collections, payroll and payments inside their seasonal bands", "No structural change; normal noise and calendar effects only", "All activity tables; calendar", "No indicator in watch beyond noise", "—", "healthy", "high", "Supports: all families within band. Contradicts: none", "Green status; trend sparkline; no alert", "None (PB-SEA-01 not needed)", "scenario_code S01; outcome_type none; no stage dates"),
    ("S02", "Growing customer", "Medium e-commerce or wholesale company", "Stable", "Gradual rise in collections, new terminals or products, headcount up", "merchant_activity_daily, terminals, payroll_runs, product_enrollments", "Upward deviation; no decline signals", "—", "healthy", "high", "Supports: growth across families", "Green; 'growing' tag; opportunity note", "Optional growth conversation (not part of the decline playbook)", "S02; outcome none; growth_trend lever"),
    ("S03", "Seasonal decline", "Restaurant / café (Ramadan dip) or clothing retailer (Eid peak then drop)", "Stable with a strong sector-specific Hijri pattern", "Volumes fall in the seasonal window, then recover", "calendar, merchant_activity_daily, sector_benchmarks", "Deviation explained by the seasonal baseline; peers move the same way", "Real decline that happens to start in Ramadan", "contextual_change", "high", "Supports seasonal: same Hijri window last year, sector peers down. Contradicts: none", "Chart with Ramadan / Eid shading; 'seasonal' label; no alert", "PB-SEA-01 (no action)", "S03; outcome none; seasonal_amplitude lever"),
    ("S04", "Temporary operational disruption with recovery", "Small restaurant with 3 outlets", "Stable", "One outlet closes 2–6 weeks (renovation); its terminals go silent; other outlets normal; recovers", "terminals, merchant_activity_daily, context_events", "Terminal silence at one branch; ratios elsewhere stable; recovery detected", "Early sign of partial move of POS to another acquirer", "monitor", "medium (high once a context event is recorded)", "Supports disruption: silence limited to one branch, documented context event, other channels stable. Contradicts: none after recovery", "Amber 'monitor' badge; branch-level chart; context note", "PB-INC-01 (monitor, confirm reason); auto-close after recovery", "S04; outcome none; terminal_silence lever with end_date"),
    ("S05", "Single-product decline, others healthy", "Medium retailer using POS, e-commerce and payroll", "Stable", "E-commerce gateway sales fall to near zero over 6–10 weeks (gateway replaced elsewhere); POS, payroll and transfers unchanged", "merchant_activity_daily (ecom), product_enrollments, settlements", "One product dormant; other families normal; breadth = 1", "Online sales moved to a marketplace (business choice, not the bank)", "early_warning (scope single_product)", "medium", "Supports: ECOM falls while traffic elsewhere stable. Contradicts: no relationship-wide signal", "Product-level alert; 'single product' scope chip; product trend", "PB-DET-02 (product-level review)", "S05; outcome product_moved_full (ECOM); dates staged"),
    ("S06", "Channel migration within the bank", "Clothing retailer", "Stable POS-heavy mix", "POS sales fall 30–50% while e-commerce / QR sales at this bank rise; total collections stable", "merchant_activity_daily (all channels), settlements", "POS down but compensated by ECOM / QR; total stable ⇒ channel shift", "POS business lost while online grows from another source", "contextual_change", "high", "Supports channel shift: I06 up, I01 stable. Contradicts: none", "'Channel shift' label; stacked channel chart; no alert", "PB-CHN-01 (no retention action; note for product team)", "S06; outcome none; channel_mix lever"),
    ("S07", "Collections decline across several channels", "Wholesale distributor", "Stable", "Third-party transfers and POS fall together over 8–12 weeks; payroll and supplier payments still normal at first", "transactions, counterparties, merchant_activity_daily", "Two collection families in watch; payer return rate falling; breadth 2+", "Business losing its own customers (contraction) — check I11 and I09", "early_warning (scope multi_product)", "medium", "Supports: I02, I03, I04 down. Contradicts / checks: I11 and I09 stable (argues against contraction)", "Alert with multi-product scope; evidence list with supporting and contradicting items", "PB-DET-01 (relationship review)", "S07; outcome product_moved_partial; payer_hazard + volume_level levers"),
    ("S08", "Increasing settlement delays", "Restaurant chain on POS", "Stable", "Settlements arrive later each week; refunds slightly up; sales still normal", "settlements, merchant_activity_daily, context_events", "I07 rising for this customer. If many merchants are affected in the same window ⇒ bank incident", "Bank-wide incident or holiday cut-off (not the customer's fault)", "monitor (customer-specific) or contextual_change (bank incident)", "medium", "Supports service risk: I07 up for this merchant only. Contradicts: incident covering many merchants", "Service-risk badge; settlement timeline; incident link when present", "PB-SVC-01 (fix the service problem before the customer reacts)", "S08; outcome none or product_moved_partial (variant); settlement_delay lever"),
    ("S09", "Declining or irregular payroll", "Construction company with 3 site payrolls", "Monthly payroll on the 27th, stable headcount", "One branch file stops arriving; headcount paid falls 20–40%; payday drifts; collections stable", "payroll_runs, calendar, context_events", "I09 and I10 in watch while I01 and I11 stable", "Real layoffs or project end (check context events and supplier payments)", "early_warning", "medium", "Supports partial move: business activity stable, headcount here falls, file missing. Contradicts: a recorded project_ended event", "Payroll panel with expected vs paid headcount; missing-file flag", "PB-DET-02 (payroll service review)", "S09; outcome product_moved_partial (PAYROLL); payroll_headcount + payroll_timing levers"),
    ("S10", "Change in supplier and beneficiary payments", "Manufacturing company", "Stable", "Recurring payees stop being paid from here; supplier payments fall 30%+ while collections hold", "transactions, counterparties", "I11 down with I01 stable; recurring payees missing", "Supplier change, prepayment, project end", "monitor → early_warning if persistent", "low → medium", "Supports: payees paid here drop while sales hold. Contradicts: context event project_ended", "Payees chart; list of recurring payees no longer paid (tokens only)", "PB-DET-01 if persistent; otherwise PB-INC-01", "S10; outcome product_moved_partial; supplier_shift lever"),
    ("S11", "Change in local and international transfers", "Importer (wholesale)", "Regular monthly SWIFT payments to one corridor", "SWIFT corridor goes silent beyond its cycle; local supplier payments partly replace it", "transactions (SWIFT, local), calendar", "I15 silence beyond cycle; local payments partly up", "Import season, supplier switched to a local distributor", "monitor", "low", "Supports: corridor silent. Contradicts: local supplier payments rising (substitution)", "Corridor timeline; 'low power' note", "PB-INC-01 (gather information)", "S11; outcome none or product_moved_partial (variant); swift_corridor lever"),
    ("S12", "Verified movement of funds to an own account elsewhere", "Medium professional-services firm", "Stable; balances steady", "Rising, persistent sweeps to the customer's own verified account at another bank; balance buffer shrinks; total collections still within band", "transactions, counterparties (ownership), daily_balances", "I12 rising and persistent; I13 falling; I14 does not explain it", "Group cash pooling or a one-off investment", "early_warning (high_priority if with I03 or I09)", "high only when ownership is verified; otherwise inconclusive", "Supports: verified own-external outflows, falling buffer. Contradicts: documented group pooling", "Leakage ratio chart; ownership basis shown; 'unverified' outflows shown separately", "PB-DET-01 (relationship review)", "S12; outcome product_moved_partial / relationship_lost (variant); own_external_sweep + balance_buffer levers"),
    ("S13", "Missing or delayed data feed", "Any merchant customer", "Stable", "Acquiring feed missing for 5–15 days (or delayed); real activity unchanged", "source_coverage", "I20 shows missing coverage; dependent indicators suspended (null, not zero)", "A real stop in sales (only visible once the feed returns)", "inconclusive (no RM alert; data task)", "high (that data is missing)", "Supports data issue: coverage_state missing. Contradicts: other feeds normal", "Data-gap banner; greyed-out charts; no alert to the RM", "PB-DATA-01 (route to the data owner)", "S13; outcome none; feed_outage lever"),
    ("S14", "Gradual multi-signal deterioration", "Medium restaurant group with payroll and POS", "Stable", "EW stage: payer return rate and terminal activity slip, a payroll branch file goes missing, external sweeps start — totals still in band. Progressive: collections fall, terminals removed. Outcome: payroll fully moved / primary account dormant", "All activity tables; counterparties; calendar", "Breadth rises across families in the EW stage; escalates as progressive signals appear", "Business contraction (would cut supplier payments and sales together)", "early_warning in EW stage → high_priority in progressive stage", "medium → high", "Supports: I03, I05, I09, I12 in EW; I01, I04 in progressive. Contradicts: I11 stable early (not contraction)", "Timeline with stage markers; breadth meter; evidence for / against", "PB-DET-01 (relationship review), P1 once high_priority", "S14; all four stage dates; outcome product_moved_full or relationship_lost"),
    ("S15", "Warning signs then recovery after intervention", "Small clinic", "Stable", "EW signals appear (payer pause, one terminal quiet); RM acts; signals return to band within 4–8 weeks", "As S14 + recommendations, outcomes", "Early warning raised; later indicators return to band; outcome recorded as improved", "Natural recovery without intervention", "early_warning → healthy", "medium", "Supports recovery: indicators back in band after action date", "Alert history with action and recovery; outcome card", "PB-DET-01 then PB-REC-01 (verify recovery)", "S15; ew_start, intervention_date, recovery_date; outcome recovered"),
    ("S16", "Business contraction (not a relationship loss)", "Small fuel station or clothing shop", "Stable", "Sales, supplier payments and payroll all fall together; retention ratio and internal behaviour unchanged", "All activity tables; sector_benchmarks", "Breadth up, but I12 flat and outflows fall with inflows ⇒ contraction", "Relationship deterioration (would show leakage or payments moving)", "monitor (change_type business_contraction)", "medium", "Supports contraction: I11 and I09 fall with I01; I12 flat. Contradicts: none", "'Business contraction' label; credit-risk note if a facility exists", "PB-CON-01 (business-health check-in)", "S16; outcome business_contraction"),
    ("S17", "Sector-wide shock", "Several hotels / restaurants", "Stable", "The whole sector falls for weeks (e.g. regional event); peers and SAMA sector series down", "sector_benchmarks, indicator_values of peers", "Customer deviation ≈ peer deviation (I19 near zero)", "Customer-specific decline hidden by the sector fall", "contextual_change", "medium", "Supports sector effect: peers and SAMA series down equally", "Peer comparison chart; 'sector-wide' label", "PB-SEA-01 / no action; monitor", "S17; outcome none; sector_shock lever (scope sector)"),
    ("S18", "New customer / insufficient history", "Micro freelancer onboarded 2–4 months ago", "Short history", "Irregular early activity", "customers.relationship_start_date, product_enrollments", "Indicators in insufficient_history state", "Early decline that cannot be judged yet", "inconclusive", "low", "Missing information: < 8 weeks or < 3 payroll cycles", "'Insufficient history' badge; peer baseline shown as context", "PB-INC-01 (monitor)", "S18; outcome none"),
]

# Scenario × indicator matrix: S = should move / support, C = counter-evidence or compensation, X = context check
MATRIX = {
    "S01": {}, "S02": {"I01": "X", "I18": "X"},
    "S03": {"I01": "S", "I04": "S", "I19": "C"},
    "S04": {"I04": "S", "I05": "S", "I06": "X", "I21": "X"},
    "S05": {"I06": "S", "I18": "S", "I04": "C", "I21": "X"},
    "S06": {"I04": "S", "I06": "C", "I01": "C"},
    "S07": {"I01": "S", "I02": "S", "I03": "S", "I04": "S", "I09": "C", "I11": "C", "I21": "S"},
    "S08": {"I07": "S", "I08": "S", "I01": "X"},
    "S09": {"I09": "S", "I10": "S", "I01": "C", "I11": "C"},
    "S10": {"I11": "S", "I16": "S", "I01": "C"},
    "S11": {"I15": "S", "I11": "C"},
    "S12": {"I12": "S", "I13": "S", "I14": "C", "I03": "X", "I01": "X"},
    "S13": {"I20": "S"},
    "S14": {"I03": "S", "I05": "S", "I09": "S", "I10": "S", "I12": "S", "I13": "S", "I17": "S", "I01": "S", "I04": "S", "I11": "C", "I16": "S", "I18": "S", "I21": "S"},
    "S15": {"I03": "S", "I05": "S", "I21": "S"},
    "S16": {"I01": "S", "I04": "S", "I09": "S", "I11": "S", "I12": "C", "I19": "X", "I22": "X"},
    "S17": {"I01": "S", "I04": "S", "I19": "C"},
    "S18": {"I18": "X"},
}

# ---------------------------------------------------------------------------
# Classifications
# ---------------------------------------------------------------------------
CLASSIFICATIONS = [
    ("healthy", "No uncompensated signal; behaviour inside its own seasonal band.", "No", "Green", "S01, S02, S15 after recovery", "(no verdict) "),
    ("contextual_change", "A real change that the evidence explains without relationship risk: seasonality, channel shift within the bank, sector-wide shock, internal reallocation.", "No", "Blue / grey label with the explanation", "S03, S06, S17", "seasonal"),
    ("monitor", "One family in watch, or a change whose cause is plausible but unconfirmed (temporary disruption, business contraction, low-power signals).", "Watch list (no task)", "Amber badge; review date", "S04, S08, S10, S11, S16", "contraction / inconclusive"),
    ("early_warning", "Leading signals in ≥ 2 independent families, or one persistent main leading signal (I03, I09, I12), not explained by context.", "Yes (P2–P3)", "Alert card with evidence for and against", "S05, S07, S09, S12, S14 (EW stage), S15", "deterioration"),
    ("high_priority", "Early warning plus progressive signals (levels falling) or ≥ 3 families, or verified leakage together with payer or payroll loss.", "Yes (P1)", "Red alert at the top of the queue", "S14 (progressive stage), S12 variant", "deterioration"),
    ("inconclusive", "Evidence missing, conflicting, or history too short. Never forced into a verdict.", "No RM alert (data task if data is missing)", "Grey 'insufficient evidence' with what is missing", "S13, S18", "inconclusive"),
]

# ---------------------------------------------------------------------------
# UI field mapping
# (screen, element, fields, derivation)
# ---------------------------------------------------------------------------
UI = [
    ("P1 Portfolio overview", "Customers monitored", "customers.customer_id (status active)", "COUNT DISTINCT for the RM's portfolio (customers.rm_id)"),
    ("P1 Portfolio overview", "Healthy / attention / high-priority counts", "assessments.classification (latest per customer)", "Latest assessment per customer, grouped by classification"),
    ("P1 Portfolio overview", "Recent changes", "assessments.as_of, classification, change_type", "Customers whose classification changed in the last 7 days"),
    ("P1 Portfolio overview", "Alert trend over time", "assessments.as_of, alert_state", "Weekly count of alerts opened and closed"),
    ("P1 Portfolio overview", "Work queue order", "assessments.priority_score, flow_at_risk_sar; recommendations.priority", "Sorted by priority; budgeted queue per RM"),
    ("P1 Portfolio overview", "Synthetic data badge", "customers.data_origin", "Shown whenever any row is SYNTHETIC"),
    ("P2 Customer profile", "Company profile", "customers.legal_name_token, brand_name_token, segment, sector, region, n_branches, group_id, client_type", "Direct"),
    ("P2 Customer profile", "Relationship duration", "customers.relationship_start_date", "Today − start date"),
    ("P2 Customer profile", "Products used", "product_enrollments.product_code, enrollment_status, enrolled_date; products.product_name, public_status", "Active and ended enrolments; applicability state from indicator_values"),
    ("P2 Customer profile", "Accounts and balances", "accounts.*; daily_balances.closing_balance_sar", "Latest balance and 13-week average per account"),
    ("P2 Customer profile", "Historical behaviour", "indicator_values (I01, I04, I09, I13) observed vs expected", "Weekly series for 2 years"),
    ("P2 Customer profile", "Current relationship health", "assessments.classification, confidence", "Latest assessment"),
    ("P2 Customer profile", "Changes across products", "indicator_values.deviation_pct by product_code", "Latest period per product"),
    ("P2 Customer profile", "Payroll summary", "payroll_runs.headcount_paid, total_paid_sar, executed_date", "Last 12 runs"),
    ("P2 Customer profile", "Facilities (optional)", "facilities.limit_sar, drawn_sar, maturity_date, days_past_due", "Latest snapshot"),
    ("P3 Early warning dashboard", "Alert severity", "assessments.classification, priority_score", "early_warning / high_priority rows"),
    ("P3 Early warning dashboard", "Detection date", "assessments.as_of (first in episode_key)", "MIN(as_of) per episode"),
    ("P3 Early warning dashboard", "Signal type", "indicator_values.indicator_code (signal_state watch / breach); indicators.indicator_name, indicator_type", "Indicators in watch for the assessment"),
    ("P3 Early warning dashboard", "Affected product", "assessments.affected_products, scope", "Direct"),
    ("P3 Early warning dashboard", "Change from baseline", "indicator_values.observed_value, expected_value, deviation_pct, lower_band, upper_band", "Latest period"),
    ("P3 Early warning dashboard", "Trend over time", "indicator_values series; calendar.event_code", "Weekly series with seasonal shading"),
    ("P3 Early warning dashboard", "Confidence and uncertainty", "assessments.confidence, confidence_reason; indicator_values.baseline_n_periods, applicability_state", "Direct"),
    ("P4 Investigation workspace", "Why was the alert generated?", "evidence_items (role = supports).statement; assessments.families_in_watch_n", "Ordered by evidence strength"),
    ("P4 Investigation workspace", "What changed?", "indicator_values with signal_state watch / breach", "Direct"),
    ("P4 Investigation workspace", "When did it begin?", "assessments.onset_date", "Change-point estimate"),
    ("P4 Investigation workspace", "Supporting indicators", "evidence_items.role = supports; source_table, source_refs", "Drill-down to source rows"),
    ("P4 Investigation workspace", "Contradicting indicators", "evidence_items.role = contradicts", "Direct"),
    ("P4 Investigation workspace", "Could seasonality explain it?", "calendar.event_code; indicator_values.baseline_method; sector_benchmarks; I19", "Seasonal baseline vs plain baseline; peer deviation"),
    ("P4 Investigation workspace", "Is data missing?", "source_coverage.coverage_state; I20; indicator_values.applicability_state", "Gaps in the observed window"),
    ("P4 Investigation workspace", "Known context", "context_events (known_at <= as_of)", "Events affecting the customer, sector or bank"),
    ("P4 Investigation workspace", "What else is needed?", "evidence_items.role = missing_information", "Direct"),
    ("P4 Investigation workspace", "Drill-down to source rows", "transactions, payroll_runs, merchant_activity_daily, settlements via evidence_items.source_refs", "Filtered by available_at <= as_of"),
    ("P5 Recommendations", "Suggested action", "recommendations.action_code (+ playbook title)", "Direct"),
    ("P5 Recommendations", "Reason", "recommendations.rationale", "Direct"),
    ("P5 Recommendations", "Supporting evidence", "recommendations.evidence_ids → evidence_items.statement", "Join"),
    ("P5 Recommendations", "Priority", "recommendations.priority", "Direct"),
    ("P5 Recommendations", "Approve / reject", "recommendations.decision, decided_by, decided_at, decision_note", "Written by the RM"),
    ("P5 Recommendations", "Follow-up date", "recommendations.follow_up_date", "Written by the RM"),
    ("P6 Outcome tracking", "Was the alert valid?", "outcomes.alert_validity", "Written at review"),
    ("P6 Outcome tracking", "Was the recommendation accepted?", "recommendations.decision", "Direct"),
    ("P6 Outcome tracking", "What action was taken?", "outcomes.action_taken, action_date", "Direct"),
    ("P6 Outcome tracking", "Did behaviour improve?", "outcomes.behaviour_after; indicator_values after action_date", "Before / after comparison"),
    ("P6 Outcome tracking", "False positive?", "outcomes.alert_validity = false_positive", "Count by indicator and scenario (synthetic evaluation only)"),
    ("P6 Outcome tracking", "What did we learn?", "outcomes.lesson_code, note", "Grouped counts"),
]

# ---------------------------------------------------------------------------
# Cross-table validation rules
# (id, table, rule, severity, stage)
# ---------------------------------------------------------------------------
RULES = [
    ("VR-01", "all", "Every foreign key resolves to an existing parent row.", "block", "ingest"),
    ("VR-02", "transactions", "(source_record_id, version) is unique; re-loading the same file adds no rows.", "block", "ingest"),
    ("VR-03", "transactions", "Internal transfers have exactly two legs with the same transfer_id, equal amount_sar and opposite direction, both owned by the same customer (or the other STC customer for third-party intra-bank).", "block", "ingest"),
    ("VR-04", "transactions", "amount_sar = amount_orig × fx_rate within 0.01; fx_rate = 1 when currency = SAR.", "block", "ingest"),
    ("VR-05", "transactions", "account_id belongs to customer_id and is open at occurred_at.", "block", "ingest"),
    ("VR-06", "transactions", "value_date ≥ DATE(occurred_at); available_at ≥ occurred_at.", "block", "ingest"),
    ("VR-07", "transactions", "Reversals reference an original posted row on the same account with the same amount.", "warn", "ingest"),
    ("VR-08", "daily_balances", "Day-on-day balance change equals the sum of posted transactions that day for the account (exact reconciliation).", "block", "derive"),
    ("VR-09", "payroll_runs", "headcount_paid ≤ headcount_submitted; total_paid_sar equals the linked payroll_debit transaction.", "block", "ingest"),
    ("VR-10", "merchant_activity_daily", "pos / softpos rows need a terminal installed on activity_date; ecom rows have no terminal_id.", "block", "ingest"),
    ("VR-11", "settlements", "gross_sar = Σ net sales of linked merchant_activity_daily rows; net_sar = gross_sar − fee_sar; one card_settlement_credit transaction per settled settlement with amount = net_sar.", "block", "derive"),
    ("VR-12", "indicators", "Card settlement credits are excluded from transfer collections (no double counting with merchant sales).", "block", "derive"),
    ("VR-13", "counterparties", "owner_customer_id set ⇒ ownership_basis ≠ none and ownership_verified_at set; transactions before ownership_verified_at are never treated as own-external.", "block", "derive"),
    ("VR-14", "product_enrollments", "No product activity outside an enrolment period (grace 7 days).", "warn", "ingest"),
    ("VR-15", "source_coverage", "Indicators depending on a missing source are null (not zero) for that period.", "block", "derive"),
    ("VR-16", "all derived", "As-of replay: an output with as_of = T uses only rows with available_at ≤ T (and known_at ≤ T for context).", "block", "derive"),
    ("VR-17", "gt_scenarios, gt_scenario_events", "Stored in a separate hidden folder; no DETECT / INVESTIGATE / EXPLAIN / UI code may import them (automated separation test).", "block", "build"),
    ("VR-18", "customers", "Splits (dev / validation / test / prevalence) share no customer_id, cr_token or group_id.", "block", "build"),
    ("VR-19", "customers", "data_origin = SYNTHETIC for every generated row; no real names, IBANs or CR numbers.", "block", "build"),
    ("VR-20", "assessments", "supporting_n / contradicting_n / missing_info_n equal the counts in evidence_items.", "block", "derive"),
    ("VR-21", "evidence_items", "Every number in statement is traceable to value_id or source_refs (evidence gate).", "block", "derive"),
    ("VR-22", "calendar", "One row per date, no gaps; week_start_date is a Sunday.", "block", "build"),
]

# ---------------------------------------------------------------------------
# Evaluation plan (sheet)
# (area, question, how, data, caveat)
# ---------------------------------------------------------------------------
EVALUATION = [
    ("Structural consistency", "Do tables match the template (types, enums, required fields)?", "Schema checks on every load", "All tables", "Proves format only"),
    ("Referential integrity", "Do all keys resolve; do legs, settlements and payroll reconcile?", "VR-01 … VR-13", "All tables", "—"),
    ("Realistic financial behaviour", "Are distributions plausible (inter-payment times, ticket sizes, seasonality, noise)?", "Compare shapes with SAMA sector series, UCI buyer recurrence, MBD-mini regularity (aggregates only)", "Activity tables; external references", "Plausible ≠ STC Bank reality"),
    ("Temporal consistency", "Do event times, value dates, available_at and known_at line up?", "VR-06, VR-16; as-of replay test (same T ⇒ same output)", "All", "—"),
    ("Diversity", "Are sectors, segments, regions and product mixes represented?", "Coverage table per split", "customers, product_enrollments", "—"),
    ("Scenario coverage", "Does every scenario code have enough instances per split, incl. unseen variants in test?", "Count per scenario × split", "gt_scenarios", "—"),
    ("Ground-truth quality", "Are stage dates consistent and outcomes observable?", "Date-order checks; label_state unknown when the window is incomplete", "gt_scenarios", "Labels are only as good as the generator"),
    ("Missing-data handling", "Do outages produce suspended indicators and no alerts?", "Inject outages (S13); check null-not-zero and no RM alert", "source_coverage, indicator_values, assessments", "—"),
    ("Detection usefulness", "Precision and recall of early_warning + high_priority vs hidden outcome", "Per split, per segment, per scenario; at enriched and ~8% prevalence", "assessments + gt_scenarios (eval only)", "Synthetic performance never proves real-world performance"),
    ("Early-warning lead time", "How many days before outcome_effective_date was the first alert?", "Share of positives flagged ≥ 30 / 60 / 90 days before outcome; median lead time; share flagged in EW stage", "assessments + gt_scenarios", "Report with the false-alert rate at each horizon"),
    ("False-positive rate", "How often do non-deteriorating customers get an alert?", "Alerts per 100 healthy / seasonal / channel-shift / contraction customers per quarter", "assessments + gt_scenarios", "Must include seasonal and channel-shift scenarios"),
    ("Baselines", "Does WASHEEJ beat simple methods?", "Always report lag-52 and Gregorian-only baselines, including where they win", "indicator_values", "—"),
    ("Generator leakage", "Is the detector just learning the generator's rules?", "Tune on dev only; select on validation; score test once; test has unseen variants, 2 unseen sectors and different seeds; ablate each lever; chronological split", "All splits", "Residual risk remains: same team wrote both"),
]

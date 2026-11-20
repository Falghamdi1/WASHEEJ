# 05 · Dataset research report

**Status:** Stage 1. Sources were checked on 18–19 Nov 2026. Nothing was downloaded in this stage.

**Positioning to use:** *real-data-informed synthetic modelling, supported by real-world datasets.* No synthetic record is derived from a real bank customer.

## Summary

| Source | Inspected | Available | Licence | Real / synthetic | Proposed role | Use records? |
|---|---|---|---|---|---|---|
| **Saudi POS (SAMA via KAPSARC)** | Repo files + KAPSARC page | In repo: national total + 4 sectors, weekly, 270 weeks (2020-05-10 → 2025-07-06). Full dataset: 31,262 records, 17 sectors, 11 cities | **Unverified.** The dataset page shows no licence field; the portal footer says "All rights reserved"; the terms page returned 404 | Real public aggregate | **Seasonality and sector shape** (already used, v1); `sector_benchmarks` with `published_at` | Aggregate shapes only; **don't redistribute the CSV** until the licence is confirmed |
| **SAMA weekly POS PDFs / Monthly Bulletin** | Known URLs (DATA_SOURCES.md) | Weekly to Oct 2026; SARIE transfer totals monthly | SAMA site terms (not checked) | Real public aggregate | Optional: extend sectors and cities; SARIE volume context | Aggregates only |
| **STC Bank public material** | Business, POS, eCommerce, Support, Fees pages; Corporate Channels terms (66 pp, read in full) | Product list, rails, fees, application-form fields | Public web / T&C | Real public documentation | **Product catalogue and `public_status`**; fee schedule for `fee_events`; field naming | Structure and parameters only |
| **LabX Synthetic Banking Dataset** (synthetic.labx.ee) | Landing page and in-page data dictionary | **Downloadable part = private (retail) segment only** (200k customers, 121M transactions, ~2.4 GB tar.gz). SME (20k) and corporate (1k) are described but **not downloadable** | **Not stated** on the page; no publisher named | Synthetic | **Structural reference only** (see below) | No: corporate data is unavailable, there is no licence, and it is Estonia-oriented |
| **MBD / MBD-mini** (Sber AI Lab, HF `ai-lab/MBD-mini`) | Dataset card + arXiv 2409.17587 abstract | Mini: 10% of clients, 12 months, 3.38 GB; modalities trx / geo / dialog embeddings; targets = issuance of 4 unnamed products | **CC BY 4.0** | Real (anonymised) **corporate** clients of a large bank ("more than 2M corporate clients" in the full MBD) | **Statistical reference** for corporate transaction sequences: inter-event times, event-type mix, amount distributions, activity regularity | Possibly (licence permits with attribution); **labels are product-purchase propensity, not churn, and must not be reinterpreted** |
| **Berka / PKDD'99** | Repo copy, row counts verified (trans 1,056,320; accounts 4,500; 1993–1998) | In repo | **Not stated** by either source | Real, historical, Czech, mostly retail accounts | Already used: base rate (8.1% of accounts with ≥ 30% inflow drop), month-end seasonality | Statistics only; no redistribution |
| **UCI Online Retail II** | Repo copy + UCI page | 1,067,371 invoice lines, 2009-12-01 → 2011-12-09, UK retailer (many wholesale buyers) | **CC BY 4.0** (Chen 2012, doi 10.24432/C5CG6D) | Real retail **purchases** (not bank payments) | Payer behaviour model: B2B buyer recurrence, inter-purchase intervals, buyer churn → **calibrates the payer-cycle process behind indicator 3** | Distributions only; never presented as payments |
| **ONS industry-to-industry payment flows** (with Pay.UK / Vocalink) | ONS article pages | Bacs + FPS flows between SIC industries, ~3.1M organisations; 2017/2019–2025; official statistics in development | Check on the dataset page (ONS outputs are normally Open Government Licence; **not verified here**) | Real UK aggregates | Optional: sector-to-sector payment structure (who pays whom), to shape payer / payee sector mix | Aggregates only; low priority |
| **Existing WASHEEJ v1 ledger** | Full code + data | dev / holdout, 400 customers each | Own work | Synthetic | v1 baseline, frozen | Kept |
| **Illustrative A/B/C series** | Repo | 26 weeks × 3 | Own work | Synthetic, illustrative | Slides only | Not for modelling |

## LabX: detail

**What it is** (verified on the page):

| Item | Detail |
|---|---|
| Name | "Synthetic Banking Dataset" |
| Scale | "A realistic, full-stack retail banking dataset": 221k customers, 151.1M transactions, 24 months (Jan 2024–Dec 2025) |
| Format | 8 tables, mostly EUR |
| Geography | Tallinn / Tartu / Narva / Pärnu regions, so Estonia is implied |
| Segments | private 200k, SME 20k, corporate 1k |
| Anomalies | ~0.5% injected (e.g. temporal inconsistencies, FX mismatches, mule chains) |
| Seed | 202401 |

**Tables and useful fields:**
- `customers`: `segment`, `type_cd`, `birth_or_reg_dt`, `household_id`, `group_head_flg`, `corp_group_id`.
- `transactions`: `acct_iban`, `counterparty_iban`, `book_date`, `book_time`, `amount_orig`, `trx_ccy`, `amount_eur`, `channel`, `dc_indicator`, `mcc`, `txn_type`, `purpose_code`.
- Product snapshots: leasing, life insurance, property insurance, pension, margin assets, margin liabilities.

**Transaction types:** `payroll_run` (employer debit paired with salary), `business_payment`, `business_receipt`, `internal_transfer`, `utility_bill`, `savings_sweep`, `loan_servicing`, and others.

**Not verified:**
- the generation methodology (none published);
- the licence;
- whether the dataset matches its stated statistics;
- any SME / corporate records, which cannot be downloaded.

**What to borrow:**
- `corp_group_id` + `group_head_flg` for group structure, which matches our `group_id` / `parent_company_id`;
- employer `payroll_run` **paired** with recipient salary rows, which matches our batch header / items;
- `book_date` + `book_time`;
- original and converted amounts with currency, which matches `amount_orig` / `fx_rate`;
- explicit `purpose_code`;
- an anomaly-injection catalogue, comparable to our `dq_injections`.

**What not to borrow:**
- Estonian merchant / MCC mix, SEPA purpose codes, EUR amounts, retail products (insurance / pension).
- Any claim about corporate behaviour, since corporate data is not available.

**Recommendation:** structural reference, cited in our docs. Do **not** download the 2.4 GB retail archive. It adds no corporate signal, and its licence is unknown.

## MBD-mini: detail

**Verified:**

| Item | Detail |
|---|---|
| Licence | CC BY 4.0 |
| Paper | arXiv 2409.17587, "Multimodal Banking Dataset: Understanding Client Needs through Event Sequences" |
| Full MBD | > 2M **corporate** clients; ~950M transactions; 1B geo events; 5M dialogue embeddings |
| Mini | 10% of clients, 12 months |
| `trx` fields | `client_id`, `event_time`, `amount`, `event_type`, `event_subtype`, `currency`, `src_type11/12/21/22/31/32`, `dst_type11/12` |
| Targets | `target_1..4` = "mark of product issuance" per month (products unnamed) |
| Folds | 5-fold client split |

**Potential use (Stage 2, optional, needs team approval to download ~3.4 GB):**
- Fit per-client statistics: inter-event time distribution, daily activity regularity, event-type entropy, amount dispersion.
- Use those to **calibrate the noise and regularity** of the v2 generator (per segment).
- Use the dialogue-modality presence as an analogue for support contact frequency.

**Limits:**
- Russian bank context.
- Anonymised codes (event types are not semantically named).
- No relationship outcome labels.
- Amounts may be transformed.
- **Never** use `target_*` as churn or deterioration labels.

## Saudi POS: what is verified and what is assumed

- **Files in the repo:**
  - `pos_total_value_weekly.csv` (270 rows, `d` = week start, `v` = thousand SAR, sum-checked against the API);
  - `pos_selected_sectors_weekly.csv` (Total, Restaurants & Cafés, Hotels, Clothing & Footwear, Gas Stations).
- **How the data is used:**
  - Effect sizes from `hijri_test` (e.g. Eid al-Fitr window −46%, last ten days of Ramadan +29%, salary week +18%) are measured on the national total.
  - v1 already injects empirical sector shapes for 4 sectors. **v2 needs sector shapes for the new sectors** (wholesale, manufacturing, construction, professional services, logistics, e-commerce):
    - **Options:** pull the 13 unsaved KAPSARC sectors (preferred), or use a damped national shape labelled as an assumption.
- **`published_at` assumption:** KAPSARC does not show publication timestamps. Assume SAMA weekly data is published about 7–14 days after week end, as a test parameter.
- **Not ground truth:** national aggregates are never used as company records or relationship outcomes.

## Licence actions before any external release

1. **KAPSARC / SAMA:** confirm the terms of use, or cite and link without redistributing the CSV.
2. **Berka:** licence not stated. Keep statistics only.
3. **UCI and MBD:** CC BY 4.0. Attribute in the README and decks.
4. **LabX:** no licence. Cite as a design reference only; copy no records.
5. **The launch video music** (carried over from Phase 7): check its licence.

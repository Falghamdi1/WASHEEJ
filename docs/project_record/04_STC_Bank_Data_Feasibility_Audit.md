# STC Bank — Data Feasibility, Validation and Commitment Audit

Date: 15 Nov 2026. Labels: [F] verified fact, [I] inference, [H] hypothesis, [U] unknown. "Tested" means I ran it in this session; everything else says so.

## 0. Verdict

**B — COMMIT WITH CONDITIONS.**

Real public data supports one layer of the system (calendar and sector seasonality of consumer-facing spending). Everything at customer level is synthetic. That is acceptable for a hackathon only if the claims are narrowed, the Hijri differentiator passes a stricter test than the one it passed today, and STC Bank is asked for a schema or sample at the bootcamp.

| Question | Answer |
|---|---|
| Data foundation strength | 5.5 / 10 |
| Feasibility of the complete project | 8 / 10 |
| Competitiveness of the data strategy | 6.5 / 10 |
| Share of system buildable on real data | The calendar/seasonality layer for retail-facing sectors: one of four model layers, one of six signal families |
| Synthetic share of customer-level experimental data | About 100% in the main benchmark (estimate, by design: no public Saudi corporate ledger was found). Real data enters only as seasonal parameters |
| Biggest remaining risk | A banking judge rejects the simulator's behavioural assumptions, because contraction-vs-migration separability is true by construction |
| Next action | Register; then rerun the Hijri test per sector with a better specification before making it the headline |

## 1. What was actually tested

| Attempt | Result |
|---|---|
| Shell download from datasource.kapsarc.org | **Failed**: my sandbox proxy returned 403 (host not on this session's allowlist). A limit of my environment, not of the dataset |
| KAPSARC API through a browser | **Succeeded**, no login. Schema, counts, date range and facets read directly |
| KAPSARC export endpoint (`/exports/json`) | Triggered a file download in the browser, confirming export works; the file was not reachable from my workspace |
| National weekly value series (270 rows) | Read page by page from the API, transcribed to CSV, **checksum matched the API's own sum (2,937,772,769)**, processed in Python |
| SAMA weekly PDFs | Text layer confirmed (tables indexed as text). **Python extraction not tested** |
| SAMA statistical portal download, GASTAT, Open Data Saudi Arabia, Ministry of Commerce, Saudi Exchange | **Not investigated** in this audit |
| Berka and UCI Online Retail II | Existence and descriptions verified on their host pages. **Downloads not tested** |
| stcbank.com.sa business page | Blocked automated reading earlier |

## 2. Dataset findings

### 2.1 KAPSARC — "Point-of-sale transactions by sector and city" (source: SAMA weekly)
URL: https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/
API: https://datasource.kapsarc.org/api/explore/v2.1/catalog/datasets/point-of-sale-transactions-by-sector-and-city/records

- [F] 31,262 records. Columns: `starting_date`, `number_value_change_transactions` (four measures: value in thousand SAR, number in thousands, and the weekly % change of each), `sectors`, `city`, `value`.
- [F] Coverage 2020-05-10 to 2025-07-06, weekly, 270 weeks. **Stale by about 16 months.**
- [F] 17 sectors plus Total; 11 cities plus Total. Sector series exist only at national level and city series only for all sectors combined. **There is no sector-by-city cross.**
- [F] No missing weeks in the national series. One irregular week start (2020-06-20, a Saturday) produces a 6-day and an 8-day gap.
- [I] The first weeks sit in the 2020 pandemic period and distort any baseline trained on them.
- [F] Contains five Ramadans (2021–2025), five Eid al-Fitr and six Eid al-Adha periods.
- [U] Licence and reuse terms (not checked).

### 2.2 SAMA — Weekly Points of Sale Transactions (primary source)
Example: https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf
- [F] Published weekly as PDF, current to at least 31 Oct 2026, with tables by activity and by city.
- [I] The category scheme changed during 2025 (early-2025 files say "Sector", 2026 files say "Activity" with new lines such as airlines), which probably explains why the KAPSARC copy stops in July 2025. Extending the series needs a mapping.
- Extraction: untested; roughly 70 PDFs would be needed to reach the present.

### 2.3 SAMA — Monthly Statistical Bulletin
Example: https://www.sama.gov.sa/en-US/EconomicReports/MonthlyStatistics/Monthly_Bulletin_Jan_2026.pdf
- [F] Includes SARIE transfer values and counts, bulk messages, bank credit by economic activity, cheque clearing by city.
- [I] SARIE is closer to business payments than POS, but it is monthly, national and aggregate. Not customer-level.
- [F] SAMA also has a data-request form offering Excel/CSV/API delivery; it is a request process, not an instant download.

### 2.4 International, for method checks only
- **PKDD'99 Financial (Berka)**, https://relational.fel.cvut.cz/dataset/Financial — [F] real Czech bank data, about 5,300 clients and 1,000,000 transactions. Retail accounts from the 1990s. Transferability to Saudi corporate banking: low. Use: test ledger features on real account histories.
- **UCI Online Retail II**, https://archive.ics.uci.edu/dataset/502/online+retail+ii — [F] 1,067,371 real transactions, 1 Dec 2009 to 9 Dec 2011, UK giftware seller, many customers are wholesalers, CC BY 4.0, 43.5 MB xlsx. Use: real business customers with real seasonality, where a customer going quiet is observable. Not banking; cannot separate contraction from migration.
- No public dataset of corporate banking relationships or commercial-customer attrition was found. [U] whether one exists.

## 3. What real data can and cannot support

| Capability | Class | Note |
|---|---|---|
| Ramadan and Eid patterns, aggregate | A | Tested |
| Gregorian effects | A | Tested |
| Hijri effects | A (aggregate) | Tested, see section 4 |
| Salary-week effect | A | Observed in the data |
| Other public holidays | B | Not tested |
| Sector-level seasonal shape | A | 17 sectors, national |
| City-level | A for all-sector totals; D for sector-by-city | Cross does not exist |
| Baseline forecasting, aggregate | A | Tested |
| Seasonal anomaly detection, aggregate | B | |
| Customer-level behaviour change | C | Synthetic only |
| Business contraction detection | C | Synthetic only |
| Bank relationship deterioration | C for the mechanism; **D for any real-world accuracy claim** | |
| Seasonality of non-retail sectors (contracting, manufacturing, wholesale) | C | POS does not measure it |

**Where the boundary lies.** POS is consumer card spending at merchants, by merchant category. It can legitimately shape the *card-collection inflows of retail-facing business clients* by sector. It says nothing about payroll, supplier payments, business-to-business receivables, balances, product usage, variation between individual companies, or any bank's share of a client.

## 4. Hijri calendar test (run today on real data)

Data: national weekly POS value, 270 weeks. Three rolling test years (from Jul 2022, Jul 2023, Jul 2024), 156 test weeks. Scripts kept in the session workspace.

**Effect sizes are large (full-sample fit, full-week exposure):** salary week +18%; week after +14%; ordinary Ramadan week −7%; last ten days of Ramadan +29%; Eid al-Fitr window −46%; Hajj / Eid al-Adha window −20%.

**Specification 1: trend + annual Fourier terms + salary week, with and without Hijri features**

| Weeks | Lag-52 naive | Gregorian model | + Hijri |
|---|---|---|---|
| All (156) | 8.8% | 11.6% | 11.1% |
| Hijri-event (25) | 24.8% | 18.9% | 11.0% |
| Other (131) | 5.8% | 10.2% | 11.1% |

Mean absolute percentage error. In event weeks the Hijri model was better in 76% of weeks, and the paired bootstrap interval for the gain excluded zero. Across all weeks the gain was not distinguishable from zero.

**Specification 2: year-over-year change explained by change in calendar exposure**

| Weeks | Lag-52 | + salary | + salary + Hijri |
|---|---|---|---|
| All (156) | 10.4% | 10.4% | 9.0% |
| Hijri-affected (34) | 23.0% | 23.1% | 16.7% |
| Other (122) | 6.9% | 6.9% | 6.9% |

The gain was present in two of three test years, absent in the third, and its 95% interval narrowly included zero.

**False "decline" flags at a fixed threshold (actual more than 15% below expected):** lag-52 rule 18 weeks, of which 12 fell in the 34 Hijri-affected weeks (35%) versus 6 of 122 other weeks (5%). With my Hijri features: 17 weeks, 11 in Hijri-affected weeks. **No material reduction.**

**Sector contrast, Ramadan 2024 (four Ramadan weeks vs. the four weeks before):** national total −2%; clothing and footwear +71%; jewellery +43%; restaurants and cafés −26%; construction materials −23%; education −40%; health +1%. One year, one comparison.

**Reading.**
- [F] Ramadan and Eid move weekly spending by tens of percent, and a year-over-year rule misfires in roughly a third of Hijri-affected weeks on real data. The problem the product claims to solve is real and measurable.
- [F] A simple lag-52 baseline beats my parametric models in ordinary weeks. The quick models are not good enough yet.
- [F] Hijri features cut average error in event weeks but, in this quick weekly national specification, **did not reduce threshold-based false flags**. The headline claim "fewer false alerts thanks to the Hijri layer" is **not yet demonstrated**.
- [I] The national total hides opposite sector movements, so the layer should be tested per sector, where effects are far larger.
- Limits: five Ramadans, weekly resolution (Eid falls mid-week), three test years. Daily public data does not exist.

Recommended metrics: error in event weeks and in ordinary weeks separately; false flags at fixed materiality thresholds; paired intervals; always against lag-52 and Gregorian-only baselines.

## 5. Can the model be validated?

Structure proposed: real aggregates give sector seasonal shapes → synthetic clients inherit them → scenarios inject the three causes → the simulator keeps ground truth → performance is measured.

- **Defensible as** a controlled simulation study calibrated on real seasonality.
- **Not defensible as** evidence of accuracy on banking data.
- **The circularity that matters:** the simulator defines migration as inflow/outflow asymmetry and own-account sweeps, and the detector looks for exactly those. The benchmark therefore measures correct implementation and robustness to noise, not whether the theory of how companies leave banks is true. Only bank data or bank experts can test the theory.

What can be claimed: "Under stated assumptions, on a simulation calibrated to public Saudi seasonality, the method separates the three causes with measured performance, and here is how it degrades when the assumptions are bent."
What cannot: any accuracy, lead-time or revenue figure for STC Bank or real clients.

A less synthetic addition: run the decline-detection step on Online Retail II, where customers, seasonality and going-quiet are all real. It validates the detection method on real customer-level series, not the three-way diagnosis.

## 6. Minimum viable data foundation

- **Real:** KAPSARC POS, 17 national sector series, weekly value and count, 2021 onward (drop the 2020 weeks). Optional: SAMA PDFs for Jul 2025 onward.
- **Synthetic:** client master (sector, size); daily flows by type (card and transfer collections, supplier payments, payroll, government payments, transfers to own accounts with destination bank); balances; product flags; scenario labels.
- **Calendar:** Umm al-Qura dates via the `hijridate` Python package (installed and used today); SAMA's published bank-holiday calendar; salary day as an explicit assumption.
- **Optional:** SARIE monthly aggregates; Online Retail II; Berka.
- **Unavailable:** any real Saudi corporate ledger; share of wallet; competitor data; relationship-manager outcomes.
- **Size and shape:** 300–500 clients, 6–8 sectors, at least 4 years daily (three Ramadans to train, one to test). Parquet. pandas, numpy, hijridate, scikit-learn or statsmodels, ruptures. Difficulty: moderate; roughly a day for the simulator and half a day for calibration.

## 7. Alternative data strategies, ranked

1. Real aggregate seasonality + transparent scenario simulator + blind benchmark. Recommended.
2. The same plus a real customer-level method check on Online Retail II.
3. STC Bank's own schema or sample, if offered. Best outcome, currently unknown.
4. Berka for ledger-feature checks. Low priority.
5. Pure synthetic with no calibration. Weakest; avoid.

Use regression with calendar regressors and change detection. Nothing here justifies a deep model.

## 8. Red team

| # | Attack | Verdict | Mitigation |
|---|---|---|---|
| 1 | Is this banking data? | No | Say so first. Call it a calibrated simulation |
| 2 | Consumer spending confused with corporate transactions? | Risk is real | Use POS only for retail-facing clients' collections; label every other flow as assumed |
| 3 | You manufacture the patterns you discover | Largely true for the diagnosis | Scenario author separate from model author; hidden parameters; live judge-chosen scenario; an "undetermined" output |
| 4 | A simple seasonal baseline does as well | True in ordinary weeks today | Keep lag-52 as the bar; report where we lose |
| 5 | Is the Hijri contribution measurable? | Partly | Per-sector retest; demote the claim if it fails |
| 6 | Unrealistic simulator assumptions | Likely somewhere | Have a banker or STC mentor review the signal list at the bootcamp; sensitivity analysis |
| 7 | Aggregate data used for customer-level claims | Must not happen | No customer-level claim rests on POS |
| 8 | Can it separate contraction from defection? | Only by construction | State it as a hypothesis the bank's data would test |
| 9 | Does the recommended action follow from evidence? | Design-dependent | Fixed playbook keyed to evidence types; every number traceable |
| 10 | What makes a banker reject it? | Overclaiming, or ignoring data the bank offers | Narrow claims; ask for their schema |

**Fatal:** none, provided no real-world performance is claimed. **Would become fatal:** presenting simulated accuracy as banking accuracy, or STC Bank supplying data and the project not using it. **Manageable:** all ten above.

## 9. Scorecard

Weights: relevance and validation value count double, because a good dataset that does not fit the problem is of little use. Overall = weighted mean.

| Dimension | KAPSARC POS | SAMA weekly PDFs | SAMA monthly bulletin | Berka | Online Retail II |
|---|---|---|---|---|---|
| Authenticity | 9 | 10 | 10 | 8 | 9 |
| Relevance (×2) | 4 | 4 | 5 | 5 | 4 |
| Accessibility | 9 | 8 | 7 | 7 | 8 |
| Extractability | 9 | 5 | 4 | 8 | 8 |
| Historical depth | 6 | 7 | 8 | 6 | 4 |
| Granularity | 5 | 5 | 3 | 8 | 8 |
| Quality | 7 | 7 | 8 | 7 | 7 |
| Validation value (×2) | 5 | 5 | 3 | 6 | 6 |
| Saudi relevance | 10 | 10 | 10 | 1 | 1 |
| Hackathon readiness | 8 | 4 | 3 | 6 | 7 |
| **Overall** | **6.8** | **6.2** | **5.8** | **6.1** | **6.0** |

Scores for the last three rest on descriptions, not on tested downloads.

**Complete data strategy: 6 / 10.** Strong on Saudi calendar realism and accessibility; weak on relevance to corporate relationships, which no public dataset covers.

## 10. Conditions for commitment

1. All results are presented as a calibrated simulation benchmark.
2. The Hijri layer is retested per sector with a better specification. It becomes the headline only if it reduces event-week error with an interval excluding zero in most sectors **and** lowers fixed-threshold false flags. Otherwise it is a supporting feature.
3. Simulator and detector are built separately, with hidden-parameter scenarios, sensitivity analysis and an "undetermined" class.
4. STC Bank is asked on 18 Nov for a schema, a sample, or a review of the signal list.
5. Lag-52 and Gregorian-only baselines are always reported, including where they win.
6. If time allows, one real customer-level method check.

## 11. What would change the recommendation

- STC Bank provides data or a schema → **A, commit**.
- A banker says the migration signals are unrealistic, or the per-sector Hijri test fails → keep the project, drop that claim; if both, **C, pivot** to a simpler seasonality-aware early-warning tool.
- Another challenge offers real data and the needed specialists join → reconsider.

## 12. Against a top-three entry

A top-three entry needs a working product, a measured result and a story that survives questions. This data foundation delivers the first two only in simulated form. It is adequate, not a strength. If this project places, it will be because the validation is unusually candid and the live demonstration works, not because of the data.

# WASHEEJ — Data sources and provenance

Where every data file came from, what is real and what is synthetic, data that was read but not saved (and how to get it back), the analysis results on real data, how the data powers the product, and its limits. Field-level definitions are in `DATA_DICTIONARY.md`.

Labels: **[F]** verified fact · **[D]** decision already made · **[P]** proposal written for the handover, not yet approved · **[A]** untested assumption · **[U]** unknown.
Section numbers (§) match the master handover in `docs/project_record/05_Handover_to_Claude_Code.md`.

## Real vs processed: how `/data` is split

| Folder | Contents | Rule |
|---|---|---|
| `data/original/` | The one real dataset, **byte-identical** to the file created on 15 Nov 2026 (sha256 `adf621ea163207621c303404f64ebb325176d983b8297eb343e42c8b1dcc5536`) | Read-only. Never edit |
| `data/processed/derived_from_real/` | `pos_chart.json`, computed from the original CSV | Re-derivable; derivation re-verified 16 Nov |
| `data/processed/synthetic_illustrative/` | Fictional A/B/C client series used on slides | **Synthetic. Not a modelling dataset** |
| `data/processed/analysis_results/` | Outputs of the two Hijri tests on the real CSV, re-run 16 Nov | Reproducible from `code/analysis/` |

## Provenance of the real dataset

| Field | Value |
|---|---|
| Original publisher | Saudi Central Bank (SAMA), *Weekly Points of Sale Transactions* reports |
| Distributor used | KAPSARC Data Portal, dataset `point-of-sale-transactions-by-sector-and-city` |
| Dataset page | https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/ |
| API endpoint | https://datasource.kapsarc.org/api/explore/v2.1/catalog/datasets/point-of-sale-transactions-by-sector-and-city/records |
| Retrieved | 15 Nov 2026, read page by page through a browser (the sandbox shell was blocked from KAPSARC) and transcribed to CSV |
| Integrity check | Column sum 2,937,772,769 = the API's own aggregate [F] |
| Series | National total, all sectors, all cities; weekly value in thousand SAR; 2020-05-10 to 2025-07-06 (270 weeks) |
| Exact filter string | **[U] not saved.** Reproduce with Total sector + Total city + the value measure, sorted by `starting_date`, and check the sum |
| Licence | **[U] not checked** |
| Primary-source example | https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf |

## Provenance of processed and synthetic files

| File | Made by | When | How to regenerate |
|---|---|---|---|
| `pos_chart.json` | Session script during deck building (script not kept) | 15 Nov 2026 | Last 79 rows of the CSV; `v/1e6` rounded to 2 dp; `e` = any day in Ramadan, 1–5 Shawwal or 8–13 Dhu al-Hijjah (verified 16 Nov: 79/79 match) |
| `illustrative_client_scenarios.json` | `code/synthetic_series/export_illustrative_series.js` (logic copied from `code/presentation/build.js`, seed 7) | 16 Nov 2026 | `node code/synthetic_series/export_illustrative_series.js` |
| `analysis_results/hijri_test_output.txt`, `hijri_test2_output.txt` | `code/analysis/hijri_test.py`, `hijri_test2.py` | Re-run 16 Nov 2026 | `python3 -I code/analysis/hijri_test.py data/original/pos_total_value_weekly.csv` |

## 3. Detail carried over from the master handover

### 3.1 Inventory (all in this repo unless stated)

| File | Real / derived / synthetic | Rows | Source | sha256 (first 16) |
|---|---|---|---|---|
| `data/original/pos_total_value_weekly.csv` | **Real**, original, unmodified | 270 | SAMA weekly POS via KAPSARC API | `adf621ea16320762` |
| `data/processed/derived_from_real/pos_chart.json` | **Derived** from the CSV (last 79 weeks) | 79 | Computed in session; derivation re-verified 16 Nov | `4c09666be8e510ef` |
| `data/processed/synthetic_illustrative/illustrative_client_scenarios.json` | **Synthetic**, illustrative only | 26 weeks × 3 clients | Exported 16 Nov from the seeded generator in `code/presentation/build.js` | see MANIFEST |
| `code/synthetic_series/export_illustrative_series.js` | Script that regenerates the file above | — | Copied logic from build.js lines 86–95 | see MANIFEST |
| `data/processed/analysis_results/*.txt` | Analysis outputs (real data) | — | Re-run 16 Nov; identical to the audit's figures | see MANIFEST |

**[F] There is no synthetic client ledger yet.** The simulator (F2) is the first thing to build.

### 3.5 Data read or referenced but not saved as files
Recovery steps are given for each.

| Item | What we know [F] | How to recover |
|---|---|---|
| Full KAPSARC dataset | 31,262 records; columns `starting_date`, `number_value_change_transactions` (4 measures: value in thousand SAR, number in thousands, weekly % change of each), `sectors` (17 + Total), `city` (11 + Total), `value`. No sector-by-city cross | Use the API above. Export via `/exports/json` or `/exports/csv` (export works in a browser; it was blocked from the old sandbox) |
| Sector series used for the Ramadan 2024 contrast | Clothing and footwear +71%; jewellery +43%; restaurants and cafés −26%; construction materials −23%; education −40%; health +1%; national −2% (four Ramadan weeks vs four weeks before) | Values were read through the API in the browser and **not saved**. **Update 17 Nov:** 4 of the 17 sectors are now saved (`data/original/pos_selected_sectors_weekly.csv`; sums verified). The other 13 are still not saved; their API sums are listed in `docs/data_assessments/SECTOR_DATA_USEFULNESS.md` |
| SAMA weekly POS PDFs | Current to at least 31 Oct 2026; tables by activity and city; category scheme changed in 2025 | e.g. https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf. Python extraction untested; about 70 PDFs to reach the present |
| SAMA Monthly Statistical Bulletin | SARIE transfers, bank credit by activity, cheque clearing; monthly, national | e.g. https://www.sama.gov.sa/en-US/EconomicReports/MonthlyStatistics/Monthly_Bulletin_Jan_2026.pdf |
| UCI Online Retail II | **Now in the repo (17 Nov)**: `data/external/uci_online_retail_ii/`. 1,067,371 transactions, CC BY 4.0 | See "Added 17 Nov 2026" below |
| PKDD'99 Berka | **Now in the repo (17 Nov)**: `data/external/berka_pkdd99/`. 4,500 accounts, 1,056,320 transactions; licence not stated | See "Added 17 Nov 2026" below |

### 3.7 Analysis results on real data (re-run 16 Nov; reproduced exactly)

**Effect sizes** (full sample, log-linear; full-week exposure):

| Feature | Effect |
|---|---|
| Salary week | +18% |
| Week after salary | +14% |
| Ordinary Ramadan week | −7% |
| Last ten days of Ramadan | +29% |
| Eid al-Fitr window | −46% |
| Hajj / Eid al-Adha window | −20% |

**Specification 1** (156 test weeks over three rolling years; MAPE):

| Weeks | Lag-52 | Gregorian | + Hijri |
|---|---|---|---|
| All (156) | 8.8% | 11.6% | 11.1% |
| Event (25) | 24.8% | 18.9% | **11.0%** |
| Other (131) | 5.8% | 10.2% | 11.1% |

In event weeks the bootstrap interval for the gain excludes zero.

**Specification 2** (year-over-year; MAPE):

| Weeks | Lag-52 | + salary | + salary + Hijri |
|---|---|---|---|
| All (156) | 10.4% | 10.4% | 9.0% |
| Hijri-affected (34) | 23.0% | 23.1% | **16.7%** |
| Other (122) | 6.9% | 6.9% | 6.9% |

The interval narrowly includes zero.

**False "decline" flags** (actual >15% below expected): lag-52 18, + salary + Hijri 17. **No material reduction.**

**[F] Also visible in the re-run output, and not stated in the decks:**
- With a 2-standard-deviation flag rule, spec 1 produced *more* false flags with Hijri features (16) than without (8), driven by ordinary weeks (14 vs 4).
- At thresholds of >10% and >20%, spec 2 gives 39 vs 37 and 13 vs 13.

The Hijri layer improves average error in event weeks but **does not yet reduce false alerts**. Do not use it as the headline until the per-sector retest passes.

### 3.9 How the data powers the intelligence

| Data | Powers |
|---|---|
| Real national and sector POS | Calendar effect sizes and seasonal shapes (F3), simulator calibration (F2), and the "35% vs 5%" motivating evidence |
| Synthetic ledger | Baselines (F4), detection (F5), diagnosis (F6), agent tools (F7), benchmark (F14), demo |
| Hidden scenario labels | Ground truth for precision/recall, lead time, false alerts in Ramadan, and correct-cause rate |
| (Later) bank data via the adapter | Everything, plus real validation |

### 3.10 Data limitations
- Client-level separability between contraction and migration is **true by construction** in a simulation. Only bank data or bank experts can test that theory.
- POS calibrates retail-facing collections only.
- Weekly resolution blurs Eid, which falls mid-week; no daily public data exists.
- Only five Ramadans are available.


## Added 17 Nov 2026: sector series
- Same KAPSARC dataset and distributor as above. Query used (KAPSARC Explore API v2.1, `/records`): `select=sum(value) as v`, `group_by=starting_date`, `where=city="Total" AND number_value_change_transactions="Value of Transactions (In Thousand SAR)" AND sectors="<sector>"`, `order_by=starting_date`, `limit=300`.
- Read in a browser (the sandbox shell cannot reach KAPSARC) and transcribed. Integrity check: each sector's sum equals the API's own `sum(value)` for that sector; `Total` equals the original file.
- Not pulled: 13 other sectors, the "number of transactions" measure, per-city rows (full dataset 31,262 records). Not checked: licence.


## Added 17 Nov 2026: foreign datasets
| Dataset | Origin | Copy used | Checks | Licence |
|---|---|---|---|---|
| Berka / PKDD'99 Financial | Petr Berka and Marta Sochorova, PKDD'99 Discovery Challenge, https://sorry.vse.cz/~berka/challenge/pkdd1999/berka.htm ; also hosted at https://relational.fel.cvut.cz/dataset/Financial | GitHub mirror `ldaniel/R_Bank_Berka`, commit 06f32ce72b1df85eeff8556e0d9878f126c0e82f (5 Feb 2021), folder `data/`, copied byte-identical | Row counts equal the official counts in every table (trans 1,056,320; account 4,500; client 5,369; disp 5,369; order 6,471; loan 682; card 892; district 77) | **Not stated** by either source |
| UCI Online Retail II | Chen, D. (2012), UCI Machine Learning Repository, https://doi.org/10.24432/C5CG6D | GitHub mirror `Md-ShahNawaj/Retail_Data_Analysis_Dashboard`, commit 932fb16a6234464a4e9bfc0bea31000e136b3608, file `online_retail_II_raw_data.xlsx` (sha256 498a352e...), copied byte-identical | 2 sheets, 525,461 + 541,910 = 1,067,371 rows, dates 2009-12-01 to 2011-12-09, matching UCI's description; not byte-compared with UCI's own file (UCI unreachable from the sandbox) | CC BY 4.0, credit required |

The sandbox cannot reach UCI, Kaggle or the Czech hosts, so both came from public GitHub mirrors. Processed panels are rebuilt with `python3 -I code/external/berka_panel.py data/external/berka_pkdd99/original <out_dir>` and `python3 -I code/external/retail_panel.py data/external/uci_online_retail_ii/original/online_retail_II_raw_data.xlsx <out_dir>`.

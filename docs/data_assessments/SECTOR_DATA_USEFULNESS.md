# Is the sector data useful for WASHEEJ? (assessment, 17 Nov 2026)

Labels: **[F]** verified fact · **[I]** inference · **[U]** unknown.

## What was added
`data/original/pos_selected_sectors_weekly.csv`: weekly card-spending value (thousand SAR), 270 weeks (2020-05-10 to 2025-07-06), for 4 of the 17 SAMA sectors plus the national total: Restaurants & Café, Hotels, Clothing and Footwear, Gas Stations.
- [F] Source: same KAPSARC/SAMA dataset as the original file, `city = Total`, measure "Value of Transactions (In Thousand SAR)", read through the KAPSARC API on 17 Nov 2026.
- [F] Each sector's 270-week sum equals the API's own aggregate for that sector (Restaurants 408,158,604; Hotels 64,057,631; Clothing 217,060,743; Gas 181,175,319). The `Total` column is identical to `pos_total_value_weekly.csv`.
- [F] The API also holds 13 other sectors and the "number of transactions" measure. They were **not** pulled (each sector costs one browser read plus transcription). KAPSARC per-sector sums for reference: Beverage and Food 451,145,272 · Construction 95,029,431 · Education 42,303,261 · Electronics 67,029,214 · Furniture 84,530,660 · Health 197,510,841 · Jewelry 67,963,635 · Misc. Goods 316,484,043 · Other 458,300,658 · Public Utilities 21,771,704 · Recreation 74,822,831 · Telecommunication 26,321,394 · Transportation 164,107,508.

## What the per-sector test shows (same script as the national test, `code/analysis/run_sector_hijri.py`)
Calendar effects, full-sample coefficients (approx. % effect on weekly value):

| Sector | Salary week | Ordinary Ramadan | Last ten nights | Eid al-Fitr week | Hajj/Adha |
|---|---|---|---|---|---|
| National total | +18% | −7% | +29% | −46% | −20% |
| Restaurants & Café | +12% | **−36%** | +38% | −6% | +12% |
| Hotels | +9% | −11% | +7% | −11% | −5% |
| Clothing & Footwear | +25% | **+50%** | **+89%** | **−53%** | +27% |
| Gas Stations | +13% | −18% | −7% | −36% | +1% |

Hijri-aware model vs Gregorian-only model, error in Hijri-event weeks (MAPE): Restaurants 35.5% → 21.2%; Hotels 51.9% → 45.2%; Clothing 52.3% → 27.7%; Gas 79.3% → 62.4%. The paired bootstrap interval for the improvement excludes zero in all four sectors.

## Verdict
**Useful, in three specific ways [I]:**
1. **It supports the core "seasonal effect" argument with sector-level evidence.** The same Ramadan week is about −36% for restaurants and about +50% for clothing. A detector with one generic seasonal rule would raise false alarms in some sectors and miss real declines in others. The calendar check must be sector-specific.
2. **It gives the synthetic ledger a real seasonal profile.** A synthetic client in sector X can follow sector X's measured calendar shape instead of an invented one.
3. **It partly answers the "per-sector retest" requirement.** The Hijri benefit in event weeks holds in all four sectors tested.

**What it does not do [F/I]:**
- It is still aggregate **consumer card spending at merchants**, not a corporate bank client's banking activity. No transfers, balances, products, counterparties or individual clients. It can imitate a merchant client's *sales* rhythm at best; it cannot test the relationship-diagnosis stage.
- Hijri awareness did **not** reduce false "decline" alerts overall: in 3 of 4 sectors the Hijri model raised more alerts in non-event weeks than the Gregorian one (Restaurants 21→48, Hotels 15→20, Gas 56→67; Clothing 5→6). Keep claiming "better in event weeks", not "fewer false alarms".
- **The baseline model in this script is too crude for sector series.** Same-week-last-year ("naive") beats both regression models in most non-event comparisons (e.g. Gas: naive 19.7% vs regression about 58%). The likely cause is the linear log-trend fitted across the 2020 post-COVID rebound [I, not tested]. Before relying on sector numbers, fit from a later start date or use a robust trend, and re-test.
- Only 4 of 17 sectors; salary day (the 27th) is still an assumption; licence not checked.

**Bottom line:** worth keeping as supporting evidence and a seasonality source for the synthetic data. It does not change what is missing: real client-level data from the bank.

# Generator v3 freeze

## Current freeze: v3.1 (26 Nov 2026)

**Decision:** the user, "Fix and refreeze". **Supersedes the v3.0 freeze below** for the generator file and the data.

| Item | v3.1 |
|---|---|
| Change | Surplus cash is paid out steadily to other payees; only a leaking customer moves its buffer to its own account (`cash_model="v31"`). Nothing else changes |
| `washeej/sim/team_generator_v3.py` SHA-256 | `0d8aed4994551a925b13bb8c90163d4299f5fe4ef380cfc82920f9ab706142d6` |
| Other frozen files | unchanged from the table below |
| Realism targets | `08_v31_Realism_Targets.md`, committed before the fix; all met at the first attempt |
| Datasets | `team_v41_{regime}_{split}{n}` |
| Seeds | development 71001-71003 (same population as v3.0), **validation 72011-72013** (new, v3.0's 72001-72003 are retired), sealed test 73011-73014 (not generated) |
| Calendars, regimes, shares, variants | as below |

The v3.0 data can be reproduced at commit `8f24ec3`, or with `cash_model="v30"` (tested).

---

## Superseded freeze: v3.0

**Date:** 26 Nov 2026. **Branch:** `data-intelligence`. **Decision:** the user, "Build, then freeze".
**All data are SYNTHETIC.** No detection engine has been scored on any generator-v3 data at the time of this freeze.

## What is frozen

SHA-256 with line endings normalised to LF for `.py` files. `tests/test_generator_v3_freeze.py` fails if any of them changes.

| File | SHA-256 |
|---|---|
| `washeej/sim/team_generator_v3.py` | `54c9b34e967404e13aec9613958f4ed888fd4e0113722d7e371045007fb4ee2b` |
| `washeej/sim/team_generator_v2.py` (note texts, product names) | `449b7c033bc72a1e9934791bb648672360f2ee890d3ceb90772f5b661347f21c` |
| `washeej/sim/team_generator.py` (constants, workbook writer) | `0c71897f74f44b791c6cfad129a5eb91dd043538b6135d67d5e9ed64ccb8efbd` |
| `washeej/calendar.py` | `3fe9fb35889eab18d94a31895175d6e941f9207257b7818bcd01f9487f061791` |
| `washeej/team/load.py` | `5062d61e2adaa2c61cb6a59fb644147761bf86d7cfb7018583b2739c1c94f220` |
| `washeej/team/fieldmap.py` | `9307228e2f46b67b6c1c300fbaad864719353a22dcc3a1fad254c4acfbcc9eec` |
| `data/team/approved_v1/STC_Bank_Dataset_Template_empty.xlsx` | `eaf46ef062d5c4b9ed74aee70469b38d01881a5aee40ab9705bd0f38e6ab48e4` |

Recorded for reference, not frozen (Phase 4 may extend the reporting): `eval/early_eval.py` `4c4317e5…f36`, `eval/dq_v3.py` `d3d97d64…1a4`.
Environment: numpy 2.4.6, pandas 3.1.1. A different version could change the random draws; compare `meta/source_manifest.json` hashes before trusting a regeneration.

## Splits

| Split | Seeds | Start dates (by seed) | Periods in which declines start | Data end by | Status |
|---|---|---|---|---|---|
| Development | 71001-71003 | 2022-11, 2023-02, 2023-05 | 2024-05 to 2026-09 | 2027-04 | Generated (12 datasets) |
| Validation | 72001-72003 | 2025-04, 2025-05, 2025-06 | 2026-10 to 2028-10 | 2029-05 | Generated after this note was committed |
| Sealed test | 73001-73004 | 2027-05, 2027-06, 2027-07 | 2028-11 to 2030-11 | 2031-06 | **Not generated** until a final candidate is frozen |

- The onset periods do not overlap, so validation and test are out of time with respect to development, and test with respect to validation. The data months themselves do overlap.
- The dates lie in the future only because the data are synthetic.
- Customer onboarding dates move with the calendar, so tenure does not differ by split.
- A seed in the 72xxx or 73xxx block can only produce its own split.

## Populations and regimes

1,000 customers, 48 months per dataset; 8% decliners, 2% distress, 1% recovery, 2% payroll split; 25% carry a second benign pattern. These shares are assumptions.

| Regime | Decliners with no precursor (excluding abrupt) | Precursor lead |
|---|---:|---|
| pessimistic | 45% | 10-60 days |
| central | 30% | 10-120 days |
| optimistic | 15% | 30-180 days |
| favourable | 10% | 60-240 days |

The two always-abrupt pathways (P02, P11) add to the no-precursor share in every regime.

## Test-only variants (on only in the test split; hidden truth column `variant`)

| Variant | What it does |
|---|---|
| `two_phase` | The share loss goes half way, pauses, then finishes (30% of decliners get this or `logistic_late`) |
| `logistic_late` | An S-shaped loss with most of it late |
| `P01+P07` | Payer migration together with a service exit: both sets of components and footprint notes (about half of P01) |
| severity | Every test decliner's final severity is multiplied by 0.9 or 1.1 (not marked per customer) |

Phase 4 reports variant and standard decliners apart. In every split and regime, the share loss stays below 15% until `onset_at` (tested).

## Not in the generator (permanent for this version)

See `04_Data_Quality_Report.md` section 4: no separate account, ticket, company-event or external-credit tables; POS as a daily total; no late feeds; footprint channels do not vary by regime; no masking confounders; no calibration to Berka, UCI or SAMA series.

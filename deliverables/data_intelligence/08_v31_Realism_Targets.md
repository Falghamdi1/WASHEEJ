# Generator v3.1: realism targets, written before the fix

**Date:** 26 Nov 2026. **Status:** committed before any generator code is changed. **SYNTHETIC data** (and one public panel).
**Decision:** the user, "Fix and refreeze".

## Why

On generator v3.0 the original engine warned 21% of healthy customers (`07_Baseline_Development.md`). Part of the cause is a generator flaw: surplus cash leaves for the customer's own account in irregular month-end lumps.

## The risk, and the guard

The fix comes **after** engine results were seen. The guard:
- The targets below use only healthy-customer behaviour in the older generator and in the public Berka panel (`python -m eval.realism_v3`). **No target refers to any engine output.**
- Only the cash-movement model may change. Decline mechanisms, twins, note rates, regimes, splits and variants stay as they are.
- The engine is not run on v3.1 until the targets are checked and v3.1 is frozen. Whatever it then shows is reported beside the v3.0 result, and the generator is not changed again in response.

## Measured on v3.0 (same 24-month window for every source)

| Healthy customers | v3.0 | Older generator | Berka (public, retail, 1990s) |
|---|---:|---:|---:|
| Own-account transfer surge, ever | **51.2%** | 11.3% | 6.5% |
| The same, two months running | **9.1%** | 1.5% | 4.0% |
| Own transfers as a share of money in, median | **8.1%** | 1.9% | not comparable (all other banks) |
| Balance 25% below own level, two months | 41.3% | 47.9% | 41.1% |
| Months with money in 15% below own level | 26.7% | 26.0% | 12.7% |
| Money in 15% below, two months | 70.3% | 69.8% | 29.7% |
| Payroll headcount down, two months | 7.0% | 2.1% | n/a |
| Card sales 15% below, two months | 25.2% | 27.5% | n/a |
| Logins 25% below, two months | 14.0% | 14.3% | n/a |
| Failed transactions high, two months | 16.8% | 12.4% | n/a |
| Financing 15% below, two months | 9.2% | 8.8% | n/a |

## Targets for v3.1

| # | Measure | Target |
|---|---|---|
| T1 | Own-account transfer surge, ever | at most 15% |
| T2 | The same, two months running | at most 4% |
| T3 | Own transfers as a share of money in, median | at most 4% |
| T4 | Balance 25% below own level, two months | between 31% and 58% (Berka and older, ±10 points) |
| T5 | Every other row above | within 3 points of v3.0 (the fix must not move them) |
| T6 | Decliners | realised loss after the move stays close to the labelled severity (median within 0.05); all `04` quality checks still pass |

## Not fixed in this version

- Money-in noise is like the older generator's and far above Berka's. Berka is retail, so this is recorded, not changed.
- Payroll headcount falls are more common than in the older generator (7% against 2%). This comes from the designed twins (restructuring, contraction), so it stays.

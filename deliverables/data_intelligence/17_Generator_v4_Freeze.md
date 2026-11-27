# Generator v4 freeze and acceptance results

**SYNTHETIC DATA ONLY.** No detection engine or model has been scored on any v4 data at the time of this freeze. Branch
`washeej-next-phases`, 27 Nov 2026.

**Decision:** the user approved the design (V-1 to V-4). After seeing the acceptance results below, they chose "Freeze,
record residual".

## 1. What is frozen

SHA-256 with line endings normalised to LF. `tests/test_generator_v4_freeze.py` fails if any of them changes. The v3.1 files
that v4 imports stay frozen by `tests/test_generator_v3_freeze.py`.

| File | SHA-256 |
|---|---|
| `simgen/generator_v4.py` | `a2ef04fcd932b0ff8d404eea8e4323c96dbf37a6e12909012d5c50c96714f039` |
| `simgen/delivery.py` | `ecb1a271f2843eaf67e546310423da22e264e5a8ac409ef2265a0542212e1d10` |
| `simgen/run_v4.py` | `2b032c7e1d8174e5b70bd183e22b1ff76bb99c8cb0789928777917a11cf26068` |

**One change before the freeze:**
- The acceptance check found that removing duplicates by exact match also removed genuine rows that look alike.
- Delivery files now carry each bank's transaction reference (`simgen/delivery.py`).
- The development deliveries were re-rendered from their saved event tables with the frozen file (`render_from_disk`).
- No behaviour was re-simulated.

**Reproduction check:** `p6v4_a_central_dev1` regenerated with the frozen files is identical to the stored dataset (transactions, payroll files, hidden truth, monthly table and delivery file compared). So the freeze covers the development data, which were generated before the fingerprints were taken.

**Disk note (27 Nov 2026, user-approved):** to free disk during Phase 7 scoring, the `delivery/` folders of the v4 datasets were deleted. They are not inputs to detection. They are rebuilt exactly from the saved event tables with `simgen.delivery.render_from_disk` when mapping is tested (bank E arrives only with the sealed test).

## 2. Datasets

| Split | Seeds | Names | Status |
|---|---|---|---|
| Development | 81001-81003 | `p6v4_{a,b,c,d}_{pessimistic,central,favourable}_dev{1,2,3}` (36) | Generated, accepted |
| Validation | 82001-82003 | `..._val{1,2,3}` (36) | Generated after this freeze (27 Nov 2026). Loader: **no failures** in 36 datasets, only the known warnings. Decliners, central, three seeds: A 270, B 360, C 450, D 540. **Not read otherwise:** reserved for scoring frozen Phase 7 candidates |
| Sealed test | 83001-83004, banks A-E | — | **Not generated** until a Phase 7 candidate is frozen (D-5) |

- 1,500 customers per bank and dataset; development data take about 3.2 GB.
- Development decliners per bank, central, three seeds: A 270, B 360, C 450, D 540. Each bank and regime also has 90
  distress, 45 recovery and 90 payroll-split customers.

## 3. Acceptance results on development data

Reproduce: `python -m eval.p6_dq_v4 run`.

| Check (15 §6) | Result |
|---|---|
| Loader | **No failures** in 36 datasets. Warnings: the two known from v3.1, plus "event dates inside the data window" (3 notes in a dataset). That warning is new because late and backfilled feeds can make a note available after the data end. It is a consequence of C7, expected |
| Artifact scan, banks A and C (central) | **No flags**: no event, code or calendar position in one role only, no late-payroll step, no whole-unit flag |
| Artifact scan, bank D (central) | **One flag, recorded as a residual (§4):** P02 payers |
| Static attributes alone (AUC, limit 0.60) | A 0.537, C 0.520 |
| Note text alone before onset (AUC) | A 0.578, C 0.515; no note kind in one role only. Bank D delivers no notes |
| Coverage states | All six occur in every bank (received, genuine zero, late, missing, unavailable, not due) |
| Mapping at scale (central, seed 1) | All four banks map back to the product's money-in figures with **0** customer-months off by more than 1 SAR (about 71,800 each). Duplicates removed equal duplicates injected: A 31,943; C 31,547; D 31,594; B none. **No** auto-mapped field wrong; **no** critical field auto-mapped |
| Volatility (V-2, target 0.35-0.50) | Median sd of the monthly log change in money in: A 0.456, B 0.453, C 0.452, D 0.459 |
| `first_observable_at` | Never before the footprint (0 of 1,620 decliners in each regime) |

**The mapping result is partly by construction:** every critical field goes to a person, and the bank headers are in the
catalogue's name lists (`15` §7).

## 4. Recorded residual: payers still leave whole more often in decliners

Of payers that lose 20% or more, the share that leave **entirely**:

| | Healthy | Decliners, highest pathways |
|---|---:|---|
| v3.1 (central development) | 0.32 | 0.82-0.95 (P01, P07, P08, P09, P11, P12) |
| v4 bank A | 0.21 | 0.42-0.48 (P07, P11, P08, P02) |
| v4 bank C | 0.22 | 0.46-0.47 (P08, P11, P09, P07) |
| v4 bank D | 0.21 | 0.45-0.54 (P07, P12, P11, **P02 0.54: flagged**, gap 0.32 > 0.30) |

- **Why:** when a decline is severe, most payers end up moving entirely. That is a consequence of severity, not a fixed
  rule.
- **v4 roughly halves the gap but does not remove it.** Anything that reads "a payer stopped entirely" carries some
  generator-specific information about decliners.
- Phase 7 must report results with and without whole-payer indicators.
- The scan threshold was **not** changed, and the generator was not tuned to pass it.

## 5. What this freeze does not establish

- **Realism:** no banking expert has reviewed the data (D-6). The review pack is ready (`p6_review_pack/`) but not used.
- **Real lead times, base rates or outcomes:** none are available (D-7).
- **Other shortcuts:** passing the scan is partly by construction (`15` §6), so it shows the five v3.1 artifacts are gone,
  not that no other shortcut exists.

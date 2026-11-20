# Detection loop: protocol (preregistered; committed before any result on the loop's datasets)

**Data:** SYNTHETIC. Nothing here measures real banking accuracy. Branch: `detection-loop` (from `phase3`). Nothing is pushed.

## Goal and rule
Make WASHEEJ better at flagging relationship deterioration early, with very few false warnings. **Maximum three iterations.** One focused change per iteration. **Evaluation definitions below are not changed after results are seen.**

## Metric definitions (monthly data; a warning for data month m is available at the end of month m)
| Metric | Definition |
|---|---|
| **Valid window** | Data months onset−6 to onset+2. A warning before onset−6 is noise on that customer: counted as `too_early`, never as a prediction |
| **pre90** (predictive) | A valid warning in data months onset−3 to onset−1 (fixed 90-day horizon) |
| pre6 | A valid warning in onset−6 to onset−1 |
| **w30** | A valid warning through the **onset month** (within about 30 days of onset) |
| **w60** | through onset+1 (within about 60 days) |
| **w90** | through onset+2 (within about 90 days) |
| legacy_3m | through onset+3. This is Phase A's "by onset +3 months" window. For reconciliation only |
| Cumulative | Every window includes the earlier ones: a warning before onset counts in pre6, w30, w60 and w90 |
| **False-positive rate** | Share of healthy customers with a warning at any time in 24 months |
| **Empirical precision** | Flagged customers who are in the declining group, over all flagged customers, on the dataset's own 8% declining share |
| **Estimated precision at 5% prevalence** | `R·p / (R·p + F·(1−p))`, p = 0.05, R = w90 recall, F = false-positive rate. **Hypothetical.** Not an STC Bank figure |
| Lead time | Months from the first valid warning to onset (positive = before) |
| Timing | Before onset, at onset, after onset, not detected within the window, and "late = after 90 days or never" |
| First visible change to first warning | Months, using the Stage 2 definition (S01–S08) |

**Groups.** *Declining:* S01–S08, S15, S16 (v2 data); S01–S08 (Phase A data). *Healthy:* S10–S13, L01–L15 (v2 data); S10–S13 (Phase A data). *Reported apart:* S09 distress, S14 recovery.

**Systems on identical data and windows:** WASHEEJ warning (early warning or high priority; the primary operating point), WASHEEJ any RM case (monitor and above), WASHEEJ high priority only, the money-in −20% rule, all four simple rules combined, and the detector alone against each customer's previous six months.

## Targets (from the brief)
w30 ≥ 60%; w60 ≥ 70%; w90 ≥ 80%; false-positive rate ≤ 1%; estimated precision at 5% prevalence ≥ 80% **only if** the recall and false-positive targets are met at the same operating point; pre90 has no target until its baseline is known; median detection timing must not regress.

## Datasets
| Role | Names | Notes |
|---|---|---|
| Original benchmark (preserved) | `team_bench_s1001` to `s1010` | Phase A. 1,480 customers: 640 declining, 680 healthy, 160 distress or recovery. Reproduced with the original code first |
| **Tuning (development)** | `team_v2x_dev1`, `dev2` (moderate noise), `dev3` (high noise) | Generator v2 **with the extended healthy look-alikes** (L12 facility renewal, L13 payer change, L14 payroll-frequency change, L15 supplier change). Seeds 2101–2103 |
| **Final holdout (untouched until the end)** | `team_v2x_h5001`, `h5002`, `h5003` (moderate), `h5004` (high) | Seeds 5001–5004. Generated before iteration 1. **Scored once, at the end** |
| Seen earlier, reported but not used for decisions | `team_v2_dev`, `team_v2_dev_high`, holdout3 (`h3001`–`h3004`), fresh4 (`h4001`–`h4004`) | Already looked at in Phases C and D, so they cannot be a clean test |

## Decision rule for keeping a change (fixed now)
A change is kept only if all hold on the tuning set (pooled), and the regression check:
1. w90 recall improves by at least 2 points, **or** pre90 improves by at least 2 points, **or** the false-positive rate falls by at least 0.3 points.
2. No other of {w90 recall, pre90, false-positive rate} worsens by more than 2 points (recall) or 0.2 points (false-positive rate).
3. Phase A regression (3 original seeds): w90 recall not worse by more than 2 points; false-positive rate not worse by more than 0.2 points.
4. All tests pass.

A rejected change is reverted, and the same idea is not retried with a different threshold.

## Protection
No change to the UI, the Qwen model, or the AI investigation agent. No new dependencies. No thresholds lowered across the board. The original Phase A files stay in `baseline_original/`.

## Final-evaluation freeze (added before the holdout was scored; no definition above was changed)
- **Final code:** branch `detection-loop` at commit `6575402`. Detection-side hash (21 files, line endings normalised): `82beb9b0461871de7c0a8dc8ded1304507489b56ec657c09cc4919a2de451306`. It is rechecked after the run.
- **Holdout:** `team_v2x_h5001` to `h5004`, generated before iteration 1, never scored before this run. Scored **once with the final code**, and **once with the pre-loop code** (commit `ed0ad40`, in a separate worktree) for a paired comparison on the same unseen data. Neither run tunes anything.
- **Phase A data (10 seeds):** the final code is scored once for the reconciled comparison with the original baseline.
- **Not run:** the earlier seen sets (`team_v2_dev`, holdout3, fresh4). They are not needed for any decision.

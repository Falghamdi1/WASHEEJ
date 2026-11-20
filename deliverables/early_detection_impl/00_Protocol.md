# Early detection, candidates A and B: protocol (preregistered; committed before any new dataset is generated or scored)

**Data:** SYNTHETIC. Nothing here measures real banking accuracy. Branch: `early-detection-impl` (from `localization`). Nothing is pushed.
**Source of the plan:** `deliverables/early_detection_research/01_Research_Report.md` §8, approved by the user ("continue, a and b").
**Rule:** the definitions, datasets, variants and pass/fail lines below are not changed after any result on the new datasets is seen. Each candidate gets one attempt.

## What is being decided
- **A. A separate REVIEW tier** raised by one high-specificity sign. The research report supports it on the existing benchmark but names two things that make it unproven: the notes signal owes its 0% healthy rate to the generator (E1), and the benchmark has no healthy sustained contraction (E2). A is implemented **only if E1 and E2 pass** (rule below). A REVIEW is never a warning and never changes warning recall or false-positive figures.
- **B. Reassess a customer inside the 3-month suppression window when a new high-specificity sign appears.** Measured on development data first, with the detection loop's own decision rule.

## Signs (walk-forward: month t uses only data up to month t; a month whose feed was not received is unknown, never zero)
Baseline for a measure = median of months t-9..t-4 (at least 4 of those months present); "now" = mean of months t-2..t. Notes are read by WASHEEJ's own Arabic rule reader (the `intent` field), counted in the 90 days up to the end of month t.

| Sign | Definition |
|---|---|
| **X1** payroll headcount | baseline headcount at least 3, now at most 0.85 × baseline, and baseline minus now at least 2 people |
| **X2** complaints | 2 or more notes with intent `service_failure` or `complaint` |
| **X3** risk or price note | 1 or more notes with intent `exit_signal`, `external_offer` or `price_negotiation` |

**Variants of A (fixed now):** X4 = X1 or X2 or X3 (the research candidate); X5 = X1 or X2 (no notes); X1 alone; X3 alone and X2 alone are reported for reference and cannot be chosen.
The exact X definitions were not saved by the research scripts, so they are reconstructed here. **Reproduction check first:** on the research's discovery sets (`team_v2x_dev1`-`dev3`) and confirmation sets (`r7001`, `r7002`) the reconstructed X4 should give about 45% / 44% pre-onset coverage and about 2.2% / 2.1% healthy customers flagged (research §3c). If it differs by more than 3 points the difference is reported; the reconstructed definitions are still the ones used.

## New datasets (generated now, from the generator with new flags; the existing generator output is unchanged when the flags are off, which a test checks)
`python -m washeej.sim.team_generator_v2 <name> --seed <seed> --extended --stress [--noise high]`, 1,000 customers, 8% declining (assumption).

| Role | Names | Seeds | Noise |
|---|---|---|---|
| Stress development | `team_v2s_dev1`, `team_v2s_dev2` | 8101, 8102 | moderate, high |
| **Stress confirmation (scored once)** | `team_v2s_c1`, `c2`, `c3` | 8501, 8502, 8503 | moderate, moderate, high |
| **B confirmation (scored once)** | `team_v2x_n1`, `n2` | 8701, 8702 | moderate (standard extended generator, no stress) |

**The `--stress` flag adds, to every customer that is not declining (E1, assumptions, not STC Bank figures):** notes at these base rates per customer-year, using the same Arabic texts as the declining customers so a note carries no wording advantage: fee or price negotiation or an outside-offer mention 12%, deposit-rate request 5%, a payroll-transfer-to-another-party mention 2.4%, a single service complaint 14%, a cluster of two service complaints in consecutive months 6%.
**It adds two healthy look-alikes (E2):** **L16** a shrinking business without distress (money in and payments fall 30-55% together over about 4 months, headcount falls 15-35% in about 70% of cases, no arrears, no extra transfers to other banks, a cost-cutting or project-gap note sometimes); **L17** payroll split across banks (headcount and payroll amount fall 20-40% in one or two months, money in unchanged). L16 and L17 each get weight 2.0 in the look-alike mix.
**Declined limitations:** the new notes and look-alikes are written by the same team as the detector. The research asked for a note pool written by people outside the team (E1) and for independent labels (E6): that is **not** done here, so E1/E2 pass only means "robust to these stated base rates and shapes".
**L17 is a judgement:** a payroll split is a partial move that a bank may want reviewed. It is reported as its own group and **excluded from the healthy denominator**; a sensitivity run includes it.

## Metrics (same windows as the detection loop, `eval/loop_eval.py`)
pre90, w30, w60, w90, healthy flagged, precision as defined there. For a REVIEW variant:
- **Extra pre-onset coverage** = (declining customers with a valid pre90 hit from the warning tier **or** the variant) minus (those from the warning tier alone), in points of all declining customers.
- **Review volume** = healthy customers flagged by the variant at any time in 24 months and **not** by the warning tier, as a share of healthy customers (L17 excluded).
- **Payroll-sign false reviews** = healthy customers flagged by X1 at any time, share of healthy (L17 excluded).

## Decision rule for A (fixed now; applied once, to the pooled stress confirmation sets c1-c3)
A variant **passes** only if **all** hold:
1. **E1:** extra pre-onset coverage at least **10 points**, and review volume at most **3%** pooled and at most **4%** in each of c1, c2, c3.
2. **E2:** payroll-sign false reviews at most **2%** pooled (for variants without X1 this is 0 by construction).
3. The warning tier's own figures on the same data are unchanged (A does not touch them; checked, not assumed).
If one or more variants among {X4, X5, X1} pass, **implement the passing variant with the largest extra coverage**, as a separate REVIEW tier behind a flag, with its own reported volume. If none passes, **A is not implemented** and the report says why. No variant is retuned after the result.

## Decision rule for B (fixed now)
**Change:** in `detect_monthly`, a candidate month that falls inside the suppression window for the same customer and tier is **allowed** when a high-specificity sign (X1, X2 or X3) is true in that month and was not true in the month of the last alert for that key. Default off (`reassess_on_specific=False`).
**Evaluated** with the detection loop's rule on the tuning set (pooled `team_v2x_dev1`-`dev3`), warning tier:
1. w90 recall improves by at least 2 points, **or** pre90 improves by at least 2 points, **or** the false-positive rate falls by at least 0.3 points;
2. no other of {w90, pre90} worsens by more than 2 points, and the false-positive rate does not rise by more than 0.2 points;
3. Phase A regression (`team_bench_s1001`-`s1003`): w90 not worse by more than 2 points, false-positive rate not worse by more than 0.2 points;
4. the same false-positive guard on the stress development sets (`team_v2s_dev1`, `dev2`): rise of at most 0.2 points;
5. all tests pass.
If kept, it is then scored **once** on `team_v2x_n1`, `n2` and `team_v2s_c1`-`c3`: it must not raise the false-positive rate by more than 0.2 points or lower w90/pre90 by more than 2 points there; if it does, it is reverted.
The REVIEW tier (A) is evaluated with B off, and B is evaluated without the REVIEW tier, so neither flatters the other.

## Protection
No change to thresholds, the warning tier, the diagnosis, the evidence gate, the agent or the model. No new dependencies. The earlier datasets, results and reports are unchanged. Heavy jobs run one at a time.

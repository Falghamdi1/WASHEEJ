# Program Phase 8b: a rule so a missing source cannot create a verdict (design)

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Design only: nothing under `washeej/` changes. Follows
`30_Phase8b_Build.md` (switch D). Candidates and measures were written and committed before any of them was run.

## 1. What the rule must do

**A source has created a verdict** when, on the same alert, the verdict without the source is neither the verdict with
all sources nor inconclusive. The target is **zero**. Today with switch D the audit shows such cases: some become
seasonal, contraction or deterioration because the evidence against them disappeared with the source.

**Costs reported with it:** verdicts reached with all sources that become inconclusive when one is missing (by role);
how often the rule fires on complete data (must be none, apart from months already marked not received); gate result of
the inconclusive report.

**Trigger:** only a source that did **not arrive**. "Short history", "too few peers" and "no baseline" must not trigger
it. A build would mark this with a field (for example `missing_source: dpd_days`), not by matching sentences, and would
have the three tools that today say "short history" for a missing feed (money in versus out, own transfers, failed
transactions) say "not received". The simulation takes as missing every item that is unavailable without the source and
was not so with it.

## 2. Candidates (fixed before the run)

All act only when the case has a missing item, and can only change a verdict to inconclusive (A through the scores).

| | Rule | Basis |
|---|---|---|
| A. Blunt | 0.5 against every hypothesis, as `data_coverage_check` does for a missing month | Existing constant |
| B. Veto | Missing arrears blocks contraction; missing own transfers, outflows or failed transactions blocks deterioration; a missing alert measure (calendar and sector not received) blocks seasonal | A short table, **written knowing what the audit found** |
| C. Worst case | Subtract from the verdict's hypothesis the most the missing check could have counted against it; if the verdict no longer holds, inconclusive | The tools' existing strength limits (table in `eval/p8b_rule_sim.py`) |

No threshold or strength is new or tuned. C looks only at lost counter-evidence, not at lost support for a rival verdict;
the measure of section 1 counts both. **At most one revision** of a candidate, recorded here.

## 3. Method and limits

`python -m eval.p8b_rule_sim`: the audit's 752 `dev1` cases and 27 removals, switch D on, one run saving each case's
support and against sums and its missing items; every candidate is then computed from those, and a control checks the
recomputation reproduces the product's own verdicts. These are **design figures on the data the problem was found on**:
not evidence of how the rule would do on new data. Whole feeds only, one source at a time.

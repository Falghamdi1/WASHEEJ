# Deck audit and corrected copy v3

**SYNTHETIC DATA ONLY.** Program Stage 8, B1 (plan `docs/program/25_Stage8_Plan.md`, S8-D2 and S8-D4 approved 19 Dec 2026). The register of
figures is `figures.json`. Every figure in v3 is on the final commit `13c433f` (engine code hash `1ede64bccd12ff2e`): the sealed-test
comparisons from 8 Dec were reproduced on it on 19 Dec (§4). Nothing here is a production-readiness or compliance claim.

## 1. What was audited

- **The submitted Arabic deck**, corrected copy `final_submission/WASHEEJ_Final_Submission_v2.pptx` (P1 of 5 Dec fixed slide 4
  only). The corrected copy **v3** is made from it (§2).
- **The earlier hackathon decks** `deliverables/presentation/WASHEEJ_Presentation_EN.pptx` and `_AR.pptx` (17 Nov). Audit only, as
  S8-D4 decided (§3).

The files in `final_submission/` are outside git. v1 and v2 are not edited; v3 sits beside them.

## 2. Corrections in v3 (Arabic submission deck)

| Where | Was | Now | Why |
|---|---|---|---|
| Slide 7 | "الإنذار المبكر خلال 90 يومًا" with 59.7%, read as "decline cases warned in advance" | "الرصد بعد بدء التراجع، خلال 60 يومًا": **+8.38** points more decliners detected, in an independent sealed test, by an evaluated model that is **not switched on** in the product | 59.7% (`03_Improvement_Results.md` §8, "G2 seen holdout", commit `3ab5320`, 27 Nov) is recall within about 90 days with a **median lead of 0 days**; the same row's 60-day early recall is 6.9%. Older data and engine. The new figure is from Stage 2's sealed test of 8 Dec; see §4 |
| Slide 7 | 1.7% "false alerts on stable customers" | **+0.41** points: the largest rise in warnings on non-decliners in any bank | Same old row as above. The sealed test's rule 2 reports the rise per bank; bank C is the largest |
| Slide 7 | A sample of companies with months and sectors, and an independent test set of customers | **2,160** decliners and **20,880** healthy or recovering customers in the sealed test, across 4 synthetic banks | The old sample-size figures could not be traced to a result file. The new ones are the sealed test's populations |
| Slide 7 | A test count from the 20 Nov review | **1,060** tests passed on the final code, 19 Dec 2026 | Stage 7 B1 (`s7_b1_suite.log`) |
| Slide 7 | Footnote: all metrics from synthetic experiments | Adds: early warning before onset **177 against 176**, no gain; today's engine warns **39%** of healthy and recovering customers at least once | Both from the sealed test (§4 of its report). Shown so the detection figure is not read as early warning, and its cost is visible |
| Slide 7 | Two bars drawn as proportions of the old percentages | Removed | With figures in points, the bars would mislead. **The only non-text change in v3**; approved by the user, 19 Dec 2026 (beyond the text-only edits of S8-D4) |
| Slide 3 | "ترصد مبكرًا" and "تجمع بين نماذج التنبؤ والذكاء الاصطناعي الوكيلي" (detects early; combines prediction models and agentic AI) | Detects unusual changes; combines statistical baselines, fixed rules and one investigation agent on a local model | The product runs a statistical baseline and rules. V2-G (LightGBM) is off and label-only. Nothing shows early warning |
| Slide 4 | "محركات التنبؤ", "محرك التنبؤ" (prediction engines) | "محرك الرصد" (detection engine) | Same reason |
| Slide 4 | "8 فرضيات" (hypotheses) | "8 تفسيرات" (explanations) | The code has 8 explanations rolled up into 3 verdicts; slide 6 already said explanations. The 11 evidence checks are the 11 tools used on the demo data |
| Slide 4 | "LightGBM/LR planned" | "LightGBM (off)" | V2-G is built behind an off switch (Stage 7); logistic regression is not in the product |
| Slide 2 | Two market figures cited to Greenwich 2025 and McKinsey 2026 | Two statements without figures: decline starts gradually; it may be noticed only after part of the business is lost | S8-D3: no outside figures in the STC Bank material. The statements repeat what slide 2 already says |
| Slide 2 | "نافذة الإنذار المبكر" (early-warning window), en-dash range | "نافذة الرصد أثناء التراجع" (detection window during decline), «من 1 إلى 3» | Early warning is not shown; CLAUDE.md Arabic style |
| Slide 1 | "يرصد التحوّل مبكرًا" (detects the shift early) | "يرصد التحوّل في نشاط الشركة" | Same reason |
| Slide 8 | "رؤية أبكر" (an earlier view), twice | "رؤية أوضح" (a clearer view) | Earlier than what is not measured |

**Left as they were, for the user to judge:** the tagline "افهم العلاقة قبل أن تضعف" (understand the relationship before it weakens)
is an aim, not a measured claim. Slide 2's chart point "here the bank detects decline today" is marked illustrative, but no result
supports it. Slides 1 and 9 spelled a team member's name two ways (رندة, رندا); the user chose رندا (S8-D6, 19 Dec 2026), so v3's slide 1
now matches slide 9.

**How v3 was made.** `deck_v3/build_v3.ps1` opens a copy of v2 in PowerPoint, replaces exactly the runs listed in
`deck_v3/v3_text_map.json` (every run found exactly once, or nothing is saved), removes the two bars, and saves v3 and its PDF. Fonts and
layout are PowerPoint's own. Checked by eye on every changed slide.

| File | SHA-256 |
|---|---|
| v2 source | `8d52f2678ee0571e04486887bf9b4e2d4946c1656497b56f4455af5542d82e3c` |
| `WASHEEJ_Final_Submission_v3.pptx` | `89f84953a71b4d28057af1f91b23c998a4a7d2d16c1ccc19957a1f2c9a5e86af` |
| `WASHEEJ_Final_Submission_v3.pdf` | `14a4014999ee5fc3e99aafc970a3f6115a282d7cb225a7bf5d698b7fed76bda1` |

## 3. Earlier hackathon decks (17 Nov; audit only)

These describe the first prototype on the weekly ledger. They must not be shown to STC Bank without the corrections below.

- **Slide 2:** an outside survey figure (McKinsey). Drop it (S8-D3).
- **Slides 5 to 7:** "seven evidence tools". True for the weekly ledger; the demo data now use 11.
- **Slide 7:** data-foundation sizes for the weekly ledger. Not the data shown in today's demo.
- **Slide 9:** four headline figures from the 17 Nov holdout of the weekly ledger: false alerts, recall, verdict accuracy, model
  reports passing the gate. Older engine and data; none is on the final commit. Its "median delay" figure itself says detection
  comes after onset.
- **Slide 10:** "All eight phases complete; validated on synthetic data". These were the hackathon phases; it reads as a
  completeness claim. Replace with what Stages 2 to 7 found.
- **Slide 12** and slide 1 keep the tagline (see §2).
- **The team slide** spells the name رندة (in `deliverables/presentation/build/build.js`); the user chose رندا (S8-D6). Not
  changed here: these decks are audit only.

## 4. Figures in v3 and where they come from

| Figure | Source (tracked in git) |
|---|---|
| +8.38 points; 2,160 decliners; within 60 days after onset | `docs/program/15_Stage2_E2_V2_Sealed_Test_Results.md` §1 rule 1 |
| +0.41 points (bank C), largest rise on non-decliners | same, §1 rule 2 |
| 20,880 healthy or recovering customers; 39% warned at least once by today's engine | same, §4 |
| 177 against 176 early warnings | same, §4 table |
| 4 synthetic banks | same, §1 (banks A to D) |
| 1,060 tests passed | `data/processed/analysis_results/stage7/s7_b1_suite.log` |
| 11 evidence checks, 8 explanations | `washeej/team/tools.py` (`TEAM_TOOLS`), `washeej/team/concern.py` (`EXPLANATIONS`) |

**Provenance of the sealed-test figures (corrected 19 Dec, then reproduced 19 Dec).** They come from the Stage 2 sealed test of
8 Dec (commit `b55e667`, engine code hash `c16d776a4916d3e2`). Stage 7 A5 reproduced V2-G's own warning sets exactly on the final
code, on the 48 sealed datasets and the 36 validation datasets. A5 did not re-score today's engine (S0) on the sealed data, so on
19 Dec Stage 8 re-scored S0 on the final code (engine code hash `1ede64bccd12ff2e`) on the same 48 sealed datasets: cases, flags
and warning sets are identical on every dataset (`data/processed/analysis_results/stage8/s0_sealed_reproduction.json`). So the
figures that compare with S0 (+8.38, +0.41, 177 against 176, 39%) hold on the final code. The population counts (2,160 and 20,880)
do not depend on the engine. An earlier draft of this audit said these figures were reproduced on the final commit before that
re-score was run; that was premature.

Old figures (59.7%, 6.9%, median lead 0 days) appear only in §2 above, as what was corrected.

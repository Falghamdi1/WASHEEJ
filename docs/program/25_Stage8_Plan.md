# Program Stage 8: STC Bank preparation, plan (APPROVED 19 Dec 2026, CLOSED 19 Dec 2026)

**SYNTHETIC DATA ONLY.** Written 19 Dec 2026 on branch `post-hackathon` (local, not pushed), after the user said "Start Stage 8".
Nothing here is a production-readiness or compliance claim.
**Closed 19 Dec 2026:** the user answered "Close Stage 8" after checks C1 to C5 were met (§3).  
**Approved 19 Dec 2026:** the user answered "Approve as recommended", which approves S8-D1 to S8-D5, S8-D7 and S8-D8 as
recommended in §5. S8-D6 (the team member's name) had no recommendation; the user chose رندا on 19 Dec 2026, and v3's slide 1 now matches
slide 9.

## 0. What Stage 8 is

The roadmap (`01_Roadmap.md` §2, Stage 8) proposes "demo script, architecture diagram, technical document, discovery questions
(data, integration, segments, frequency, risk definitions, false-alert tolerance, RM workflow, hosting and security, pilot
success), and a pilot proposal written as a proposal, not an agreement". It is accepted "when every figure in the material traces
to a result file on the final commit; nothing claims production readiness or compliance".

**Final commit** here means the code at `13c433f` (engine code hash `1ede64bccd12ff2e`, the code Stage 7 Part B tested). Stage 8
plans **no change under `washeej/`, `web/` or `eval/`**, so every Stage 7 result stays valid. If a change becomes necessary, Part B
of Stage 7 must be rerun (4.5 h or more) and the user asked first.

## 1. Facts found before drafting (19 Dec)

1. **The deck still overstates after P1.** P1 (5 Dec) corrected slide 4 only, in `final_submission/WASHEEJ_Final_Submission_v2.pptx`.
   Remaining findings on that copy:

   | Slide | Text | Finding |
   |---|---|---|
   | 7 | "الإنذار المبكر خلال 90 يومًا 59.7%" (early warning within 90 days) | Source row: `deliverables/data_intelligence/03_Improvement_Results.md` §8, "G2 seen holdout". 59.7% is **recall within about 90 days with a median lead of 0 days**; the same row's 60-day early recall is 6.9%. Old G2 data and an old engine, not the final commit. Phase 7 closed with no early-warning gain. **The largest overstatement left.** |
   | 7 | "1.7%" false alerts on stable customers | Same row ("healthy warned"); same provenance problem |
   | 7 | "622" tests passed, review of 20 Nov | Out of date: B1 on the final code gave 1060 passed, 5 skipped (`24_Stage7_Changelog.md`) |
   | 7 | 3,000 companies, 24 months, 9 sectors; 4,000 in an independent test set | Not traced yet |
   | 3 | "تجمع بين نماذج التنبؤ والذكاء الاصطناعي الوكيلي" (combines prediction models and agentic AI) | The product runs a statistical baseline and rules. V2-G is off, label-only, and outside the domain of the demo data |
   | 2 | 46%; 12–13% (Greenwich 2025, McKinsey 2026) | External figures, not result files. They fail a strict reading of the acceptance rule. Not checked against the sources |
   | 2 | "1–3", "12–13%" | En-dash ranges break the Arabic style rule (CLAUDE.md) |
   | 4, 6 | "11 فحصًا للأدلة · 8 فرضيات" (11 evidence checks, 8 hypotheses) | Not traced yet to the code at `13c433f` |
   | 1, 9 | رندة on slide 1, رندا on slide 9 | Name spelled two ways; the user must say which is right |

2. **The demo script is stale.** `deliverables/mentor_demo/Mentor_Demo_Script.md` (20 Nov) targets branch `localization` at
   `93fdc92` and port 8600, before Stages 3 to 7.
3. **Two builds exist.** `WASHEEJ_PLATFORM` (branch `demo-ui` = `main` on GitHub) has none of Stages 3 to 7: no PostgreSQL, no
   reviewer role, no Stage 5 workflow, no Parts G and E. `post-hackathon` (`13c433f`) has all of them and runs locally or in Docker
   (the `washeej-f` stack is still on this machine). Running it needs no push.
4. **An open agent bug affects a live demo.** On 28 Nov the Arabic local-model report stated the wrong direction ("improving" on a
   deterioration case). The gate fix (rule 8, repeated statements) is merged. *Corrected 19 Dec:* an earlier draft said wrong-direction
   wording is still not caught; with Stage 4 Part G on (the deploy configuration), the gate also rejects verdict-contrary wording and
   checks each statement's direction, but the 28 Nov case has not been re-run. The demo script avoids live Arabic local-model reports.
5. **Tools.** The deck was built with Node (`deliverables/presentation/build/build.js`); its `node_modules` would need a download.
   `python-pptx` and `python-docx` are not installed. A corrected deck copy can be made by editing the slide XML text with the
   standard library (no install), as long as only text changes.
6. **Source files.** 144 files under `data/processed/analysis_results/` are tracked in git; many others are not. The Stage 2 sealed
   result (`15_Stage2_E2_V2_Sealed_Test_Results.md`) and the Stage 7 changelog are tracked. Stage 7 A5 reproduced V2-G's warning
   sets exactly on the final code on the 48 sealed and 36 validation datasets (corrected 19 Dec: an earlier draft said all 120;
   the other 36 are development datasets, checked for features and scores). A5 did not re-score today's engine (S0) on the
   sealed data; Stage 8 did so on 19 Dec on the final code, identical on all 48 (`stage8/s0_sealed_reproduction.json`), so the
   Stage 2 sealed figures are reproduced on the final code.
7. **Videos.** `deliverables/launch_video` (brag video) and `WASHEEJ_PLATFORM/deliverables/rm_product_demo` show figures and
   claims that have not been inventoried.

## 2. What Stage 8 delivers

All new material goes under `deliverables/stc_bank_prep/` (new, tracked). Files in `final_submission/` are never edited; a corrected
deck is a new versioned copy, as P1 did with v2.

**Part A, figure register and checks (tests first).**
- **A1 Figure register** `deliverables/stc_bank_prep/figures.json`: for each figure, its value, the sentence it supports, the source
  file and the key or line in it, whether the source is tracked in git, and its provenance:
  - `final`: produced or reproduced on the final commit (`13c433f`, hash `1ede64bccd12ff2e`);
  - `historical`: produced on an older commit; the material must name the commit and date beside the figure (only if S8-D2 allows);
  - `external`: a cited outside source (only if S8-D3 allows).
- **A2 Test** `tests/test_s8_material.py`, written before the material:
  - every number in the Stage 8 material appears in the register (years, dates, section numbers and version strings excepted by an
    explicit list in the test);
  - every register source is tracked in git and contains the value;
  - each document carries the visible "synthetic" label;
  - no banned claim: production-ready, compliant or compliance, ROI, accuracy on real customers, a probability or percentage risk
    score on the RM screen;
  - Arabic text: no en-dash ranges; "%" stored after the number.
  - The engine code hash is still `1ede64bccd12ff2e`.

**Part B, the material.**
- **B1 Deck audit and corrected copy** (`WASHEEJ_Final_Submission_v3.pptx` and `.pdf`, only if S8-D4 is yes): text-only edits to the
  findings in §1.1. Slide 7 uses final-commit figures with their real meaning. The audit table is kept as `01_Deck_Audit.md`.
- **B2 Demo script** `02_Demo_Script.md`: the RM journey on the build chosen in S8-D1, a 10-minute and a 3-minute path, with traps
  (the Arabic local-model button, existing decisions in the demo log), and the "synthetic" sentence first.
- **B3 Architecture diagram** `03_Architecture.svg` with its Mermaid source: what runs at `13c433f`, each off switch drawn as off
  (V2-G, F1, P8), the local model, PostgreSQL for workflow, Parquet and DuckDB for analytics, no outbound connection.
- **B4 Technical document** `04_Technical_Document.md`: components, data flow, the evidence gate, human decision and the fixed
  playbook, model governance (V2-G domain, D-2 and D-3: no probability on screen), what is tested and how, limits and open items.
  Design positions (local model only, no probability on screen) are stated as positions; bank hosting is a pilot question (P3).
- **B5 Discovery questions** `05_Discovery_Questions.md`, in Arabic and English: data, integration, segments, frequency, risk
  definitions, false-alert tolerance, RM workflow, hosting and security, pilot success. Regulatory topics are questions, never claims.
- **B6 Pilot proposal** `06_Pilot_Proposal.md`, in Arabic and English, headed "Proposal, not an agreement": shadow mode on bank-hosted
  data, no client contact, RM decisions recorded, success measures to be agreed with the bank (none promised), stop conditions, what
  WASHEEJ needs from the bank. No timeline or cost commitments.
- **B7 Video inventory** `07_Video_Inventory.md`: every figure and claim in the two videos, checked against the register. Nothing is
  re-rendered unless the user asks.

## 3. Checks before Stage 8 closes

| # | Check | Pass rule |
|---|---|---|
| C1 | `tests/test_s8_material.py` | Passes |
| C2 | Engine code hash | `1ede64bccd12ff2e` (no product change) |
| C3 | Demo script dry run on the chosen build | Every step works as written; screenshots saved |
| C4 | Corrected deck (if made) | Opens; text-only diff against v2 lists only the planned edits |
| C5 | Full suite | Not rerun: no product code changes. If C2 fails, Stage 7 Part B is rerun first |

## 4. Out of scope

No change to product code, thresholds or models. No push or merge (a separate ask). Nothing is sent to STC Bank or anyone else:
sending is the user's step. No new data, downloads or installs. No re-rendered video.

## 5. Decisions for the user

| # | Question | Recommendation |
|---|---|---|
| S8-D1 | Which build does the meeting demo run? | `post-hackathon` at `13c433f`, run locally (G and E on as in the deploy configuration, V2-G off). It is the tested code and needs no push. `demo-ui` lacks Stages 3 to 7 |
| S8-D2 | Figures from older engines (for example 59.7%) | Use final-commit figures only in the main material. Older figures appear only in the deck audit, as the thing corrected. No re-runs |
| S8-D3 | External market figures (Greenwich, McKinsey) | Drop them from the STC Bank material. Keeping them would need the sources checked and an "external" class in the register |
| S8-D4 | Corrected deck | Make `v3` (Arabic, text-only XML edits, no install) from v2, plus the audit table. The English deck in `deliverables/presentation/` gets the audit only |
| S8-D5 | Languages | Discovery questions and pilot proposal in Arabic and English; demo script and technical document in English with Arabic screen names |
| S8-D6 | Team member's name: رندة or رندا? | No recommendation; the user knows. **Decided 19 Dec 2026: رندا** |
| S8-D7 | Formats | Markdown and SVG in the repository; PDF copies printed with the installed Edge browser if wanted (no download) |
| S8-D8 | Arabic local-model button in the demo | Not used live; the bug is disclosed in the technical document's limits |

**Amendment S8-A1 (approved by the user, 19 Dec 2026):** v3 slide 7 also removes the two bars (four shapes) that drew the old
percentages as proportions. This is the one non-text change to the deck, beyond the text-only edits of S8-D4 (`01_Deck_Audit.md`).

**Decision S8-D9 (the user, 19 Dec 2026):** slide 7 keeps V2-G's +8.38 points as its headline, labelled as an evaluated model
that is not switched on; today's engine's own detection stays in the technical document and the footnote.

## 6. Order and effort

A1 and A2 first (about half a day), then B1 to B7 (complexity M in the roadmap), then C1 to C4. Each document is
shown to the user before Stage 8 is closed. Push or merge stays a separate ask.
## 7. Post-close amendment (20 Dec 2026)

The user answered "Fix it here" to fixing a migration bug found when the demo was started on its existing `dev.db`: on
SQLite, migration 0002 could not rebuild the `users` table while other rows pointed at users. Migrations on SQLite now run with
foreign keys off and check every link afterwards; the application's connections keep them on. Only `washeej/ops/db.py` and
`washeej/ops/migrations/env.py` change. This changes the engine code hash, so check C2 is replaced by
`test_engine_code_unchanged_since_final_commit`: the hashed code may differ from `13c433f` only in those two files, which no
scoring code uses (`make_engine`'s default is unchanged; the V2-G recording command uses it only to write prediction logs, and
`env.py` runs only during migrations). The figures stay as verified on `13c433f` (hash `1ede64bccd12ff2e`). Per C5, the full suite and the
PostgreSQL tests were rerun after the fix (full suite 1074 passed, 5 skipped, 0 failed; PostgreSQL 271 passed on 19 files, against
269 in Stage 7, the difference being the new test on two databases); the other Stage 7 Part B checks were not, because the scoring code did
not change.


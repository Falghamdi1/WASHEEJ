# End-to-end validation (Phase 7, 17 Nov 2026)

Everything here is measured on SYNTHETIC data, except the real SAMA sector series noted in `docs/DETECTION.md`. None of it is real banking accuracy.

## 1. Holdout benchmark (run once)
- **Setup:** the `holdout` dataset (seed 202, shifted scenario ranges, 400 fictional customers) was generated on 17 Nov and not used for any tuning.
- **Freeze record:** the configuration was frozen at commit `a78439c` before the run. Input checksums are in `data/processed/analysis_results/holdout_frozen_inputs.sha256`.
- **Raw outputs:** `synthetic_detection_holdout.json.txt`, `synthetic_diagnosis_holdout.txt`, `synthetic_workflow_holdout.json`.

**Detection** (118 customers who should be flagged, 282 who should not):

| Method | Precision | Recall | False-alert rate | Median delay (weeks) | Dev (tuned) for comparison |
|---|---|---|---|---|---|
| **WASHEEJ alert tier** (both baselines agree) | **0.907** | **0.831** | **3.5%** | 10.1 | 0.938 / 0.898 / 2.5% |
| WASHEEJ alert or watch | 0.730 | 0.915 | 14.2% | 9.5 | 0.783 / 0.949 / 11.0% |
| Same-week-last-year (lag52) alone | 0.829 | 0.864 | 7.4% | 10.3 | 0.877 / 0.907 / 5.3% |
| Calendar-aware (pooled Hijri) alone | 0.772 | 0.890 | 11.0% | 9.6 | 0.822 / 0.941 / 8.5% |
| Gregorian-only | 0.658 | 0.898 | 19.5% | 9.1 | 0.620 / 0.966 / 24.8% |

- **Lowest false-alert rate:** the alert tier keeps the lowest rate on unseen data.
- **Recall:** the alert tier misses more declines than lag52 alone (0.831 vs 0.864), and the "alert or watch" view recovers them at a higher false-alert rate.
- **Weakest scenario:** partial migration, recall 0.47.
- **Prevalence:** the set has 29.5% declining customers. At a real-world rate near 8% (the Berka base rate), the same recall and false-alert rate would give a precision of roughly 0.7, not 0.9.

**Diagnosis** (first corroborated alert per customer, n = 108):

| Measure | Holdout | Dev |
|---|---|---|
| Correct verdict | 56.5% | 64.6% |
| Correct verdict, true positives | 59.2% | 67% |
| Template reports passing the gate | 100% | 100% |

- **Most frequent errors:**
  - ambiguous cases called deterioration (9 of 11);
  - product declines split across verdicts: 8 deterioration, 7 inconclusive, 4 contraction;
  - normal customers called contraction (4 of 7).
- **Why the RM decides:** about 23% of corroborated alerts on holdout get a confident wrong verdict (dev: about 20%), which is why the RM always decides and sees evidence for and against.

**Workload:** the median is 1 queue item per RM-week and the maximum 6. The budget of 5 was exceeded in 1 of 190 RM-weeks; that sixth item is shown as over budget.

## 2. Offline end-to-end runs (`eval/offline_e2e.py`)
- **Network guard:** before any project code loads, a socket guard refuses every connection except loopback.
- **Path tested:**
  - load the data, fit baselines and run detection;
  - take the busiest RM week and rank its queue;
  - investigate each case with the template;
  - check the gate and build the recommendation context;
  - log a decision and run outcome tracking;
  - run the first cases with the local model (qwen3:8b on loopback Ollama);
  - run the workstation script headless (Streamlit `AppTest`).

| Run | Queue | Template gate | Local model gate | Workstation headless | Non-loopback connections | Template report digest |
|---|---|---|---|---|---|---|
| dev run 1 | 5 | 5/5 | 2/2 (first try) | no exceptions | 0 | `27c2336552e792df` |
| dev run 2 | 5 | 5/5 | 2/2 (first try) | no exceptions | 0 | `27c2336552e792df` (identical) |
| holdout | 6 | 6/6 | 5/6; 1 downgraded to INCONCLUSIVE after two failed attempts | no exceptions | 0 | — |

| dev final (after the review fixes) | 5 | 5/5 | 1/1 (first try) | no exceptions | 0 | `fb673e02e1a7e1d3` (differs from runs 1 and 2 because the contraction template sentence was reworded) |

**Result:** the demo runs fully offline, and the template path is deterministic. The local model took 12 to 20 s per case.

## 3. Red-team review
A separate reviewer with fresh context read the docs, decks, video copy and code with read-only access. Its must-fix findings and what was done:

| Finding | Fix |
|---|---|
| Gate matched numbers by absolute value: "rose 25%" passed against −25 | Percentages next to a direction word are now sign-checked. Other-bank mentions need transfer evidence in all text (headline, assumptions, next step), not only in facts. More forbidden phrases (rival, is leaving, churn…). 5 new tests |
| Slide 9 compared only with the weakest (Gregorian-only) baseline | The slide now shows holdout results with same-week-last-year alongside |
| Real-data finding overstated ("no longer raises more false alerts") | Corrected: equal or fewer over all weeks; slightly more in non-event weeks in 2 of 5 series; two changes were made together |
| Arithmetic slip in DETECTION.md (three vs five true positives) | Fixed |
| README and status file stale; AGENT.md and other docs still described the cloud API | Rewritten or marked as superseded |
| Video hook "Every Ramadan, collections fall" contradicts the real data; chart unlabelled for 0–7.6 s | Hook rewritten; synthetic tag from 0 s; video re-rendered |
| Share copy overclaimed ("actually moving away", "data stays in the bank") | Reworded |
| McKinsey figure missing "up to" and the article title | Fixed on slide 2 in both languages |
| Proxy routing of local-model traffic (nice-to-fix) | Backends now ignore HTTP(S)_PROXY |

## 4. Known limits that remain
- **Synthetic by construction:** the simulator plants "sweeps to own accounts at other banks", which is exactly what one evidence tool detects. Migration accuracy is therefore partly by construction.
- **Own-account transfers:** the transfer tool assumes the bank can tell which outgoing transfers go to the customer's own accounts elsewhere, for example by matching the beneficiary name or a registered account. This is unverified for STC Bank.
- **Lead time:** the median detection delay is about 10 weeks after the simulated change starts. No comparison with balance-based alerting exists, so "earlier" is a design goal, not a measured result.
- **Gate limits:**
  - It matches a number against any value in the cited evidence, so small integers can match by coincidence.
  - Numbers written as words are not checked.
  - The forbidden-phrase list is a list, not semantic understanding.
- **The local-model comparison covered 4 models,** but qwen3:4b (thinking-only) ran 2 cases before it was stopped.
- **The music bed in the launch video is a bundled third-party track.** Its licence terms are not recorded in the repo, so check them before public use.

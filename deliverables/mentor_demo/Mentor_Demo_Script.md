# WASHEEJ: 10-minute mentor demonstration (for Saurabh)

**Data:** everything shown is SYNTHETIC. Say it in the first sentence. Nothing here measures performance on STC Bank or any real customer.
**Prepared:** 20 Nov 2026, from the repository (branch `localization`, last commit `93fdc92`) and a read-only run of the current app. No code or data was changed to prepare this. Every number below comes from a file or a run listed in its source; where I could not verify something it says so.
**Rule used:** completed = built, tested and visible in the app today. Planned = proposed in a report, not built.

---

## 0. Before you start (5 minutes, not part of the 10)

```bash
cd WASHEEJ_HANDOVER
git branch --show-current          # expect: localization (has the full Arabic/English work; not merged, not pushed)
set WASHEEJ_PRERUN=2026-01-02      # Windows cmd; in PowerShell use $env:WASHEEJ_PRERUN="2026-01-02"
set WASHEEJ_OFFLINE=1              # makes the "Where this runs" page count blocked outside connections
.venv\Scripts\uvicorn washeej.api.server:app --port 8600
```
Open `http://127.0.0.1:8600`. The pre-run takes about 10 to 20 seconds. The clock shows **3 Jan 2026** (the day after the last processed day). The built web app is already in `web/dist`.
Have Ollama running (it is installed with `qwen3:8b`; port 11434). Open the case once before the call and press the local-model button once, so the model is warm.

**Traps found while preparing (read these):**

| # | Trap | What to do |
|---|---|---|
| 1 | **The decision log already holds approvals** for `ALM-00046` and `ALM-00033` (`data/processed/synthetic/live_runs/team_v1_decisions.jsonl`, 17 lines; most likely written by the automated API tests, which reload the simulation and so write to this real log). They show as "Approved" and drop out of the Overview queue. | Record your live decision on **`ALM-00026`**, which is undecided. Use `ALM-00046` only to show an existing decision record. If you want a clean slate, rename that file yourself first (I did not touch it). |
| 2 | **The Scenario lab page is a cached run from before the detection-loop changes.** I recomputed it with the current code: all 11 summary rates are identical, but 9 of 120 customers have a later case at a different level (`CL-00006, 33, 36, 38, 40, 65, 101, 114, 118`). | Quote only the per-scenario rates. Do not read out the case paths of those 9 customers. (Regenerating the cache would write a data file, so ask first.) |
| 3 | **The Evaluation page shows the Phase 3 snapshot** (20 Nov, 05:49), before the detection loop. The newer numbers are in `deliverables/detection_loop/01_Final_Report.md`. | Say "this page is the Phase 3 snapshot; the latest measurements are in the loop report" and use the loop numbers in section 7. |
| 4 | "Where this runs" still lists "pseudonymous customer ID" as sent to the model. Prompt v2 (the default since Phase E4) no longer sends it (`washeej/agent.py:case_brief`). | Say what is true: the model gets sector, size band, diagnosis scores and evidence sentences. The page text is conservative and out of date. |
| 5 | The Arabic interface and Arabic PDF were localized today. The Arabic wording was written by me and checked only by tests and scans, not by a native banking reviewer. | Do not call the Arabic "professionally reviewed". Offer to have it reviewed. |
| 6 | The guard on "Where this runs" shows "off" unless the server started with `WASHEEJ_OFFLINE=1`. | Use the command above. |

---

## 1. The product in simple language (for the opening)

> "WASHEEJ answers one question for a relationship manager: **why is this business customer's banking activity dropping, and does it matter?** A drop can be seasonal, a shrinking business, or the customer quietly moving its business to another bank. Each needs a different response. WASHEEJ gives the RM one of those answers, with the evidence for and against, what we do not know, and a suggested next step. The RM decides. Nothing contacts the customer."

Value in one line: **fewer false alarms and an answer the RM can check**, not a score to trust.
How it works in four steps (README, verified in code):
1. **Learn normal:** for each customer, an expected range from its own recent level, sector peers in the same months, and the same months last year, with Hijri-calendar awareness.
2. **Spot a real change:** a core measure below range in 2 of 3 months and down 15% or more, on both baselines (`washeej/team/` detectors; research report section 1).
3. **Investigate:** 11 fixed evidence tools, then 8 competing explanations, with INCONCLUSIVE as a valid answer.
4. **Evidence gate, then a human:** deterministic checks; every number must trace to a tool result.

---

## 2. The dataset (verified from the files)

The app runs on **`team_v1`**: the team's approved workbook (`STC_Bank_Dataset_populated.xlsx`, hash in `meta/source_manifest.json`), loaded read-only.

| Item | Value | Source |
|---|---|---|
| Customers | **120** fictional companies, 8 RMs, 9 sectors (food and restaurants 24, retail 19, healthcare 17, construction 17, manufacturing 14, wholesale 8, technology 7, logistics 7, real estate 7) | `customers.parquet` |
| Sizes | micro 22, small 50, medium 32, large 16 | same |
| Period | **24 months**, Nov 2024 to Oct 2026 | `monthly.parquet` |
| Monthly records | **2,880 rows** (120 × 24), 23 fields: balances, money in/out, transfers to own accounts at other banks, payroll headcount and amount, POS and e-commerce, terminals, loan and credit use, days past due, products, digital logins, failed transactions, bank revenue | same |
| Products | 542 product records | `products.parquet` |
| RM notes and messages | **535 events, in Arabic**, 13 event types, 6 channels, **only 28 distinct texts** | `events.parquet` |
| Hidden answer key | Scenario and onset month per customer, kept in `hidden/`. The engine never reads it; only `eval/` joins it, after the run | `tests/test_simulator_and_separation.py` |

**Scenarios in `team_v1`** (from the Lab run; 6 customers each): S01 payroll migration, S02 liquidity leakage, S03 collections diversion, S04 refinancing elsewhere, S05 service dissatisfaction, S06 price sensitivity, S07 silent withdrawal, S08 management change (all declining, 48), S09 financial distress (6), plus **14 seasonal** and **52 stable**.

**Validation done:** 34 checks, 0 failures, 6 warnings (`meta/validation_report.json`). The warnings are real limits, say them:
- no data-coverage table, so a missing feed cannot be told from a true zero;
- 14 customers have more payroll employees than their recorded headcount;
- 28 distinct texts each carry one fixed sentiment, so WASHEEJ recomputes sentiment itself;
- the workbook's own simulated alerts agree with the true scenario 80% of the time, so they are UI examples only.

**Limitations to state plainly:**
1. **Monthly totals, not transactions.** The live engine says so on screen ("monthly totals, not daily activity"). An earlier weekly, transaction-level ledger with a counterparty tool exists in the repo (phases 0 to 7), but **the current app does not use it**. The research report lists the missing data: no payer-level transactions, no daily or weekly data, no feed delays.
2. **Self-made.** The generator, the scenarios and the Arabic notes were written by the team that built the detector.
3. **Benchmarks use bigger generated data.** The headline measurements use generated sets (148 customers for Phase 3; 1,000 customers each for the later benchmarks, 8% declining by assumption, plus harmless look-alikes). The 8% is an assumption, not an STC Bank figure.
4. **Realism is not proven.** The generator v1 was 5 to 8 times calmer than two real foreign datasets (Berka, UCI); v2 is closer but the realism test was **inconclusive** (`deliverables/phase_c/01_Realism.md`). The blind review pack by outsiders is ready and **not done**.

---

## 3. Running order at a glance

| # | Section | Page | Time | Clock |
|---|---|---|---|---|
| 1 | Hook and value | Overview | 0:45 | 0:00 |
| 2 | The data | Customers | 1:00 | 0:45 |
| 3 | Live processing | Live monitoring | 1:30 | 1:45 |
| 4 | One case, end to end (detection vs investigation, evidence, uncertainty, action) | Cases → `ALM-00026` | 2:30 | 3:15 |
| 5 | It knows when not to warn | `ALM-00036`, `ALM-00005` | 0:45 | 5:45 |
| 6 | RM workspace and Arabic/English report | same case, then PDF | 1:15 | 6:30 |
| 7 | Honest evaluation | Scenario lab, Evaluation | 1:00 | 7:45 |
| 8 | Local AI and its limits | Where this runs | 0:45 | 8:45 |
| 9 | Close: your feedback, our progress, the ask | none | 0:30 | 9:30 |

Switch the app language to Arabic only in section 6 (one click, top right: **EN | عربي**).

---

## 4. Speaker script

### Section 1: Hook and value (0:45) · page **Overview**
**Navigate:** the app opens on **Overview** (left rail, "Relationship manager" group).
**Say:**
- "This is a synthetic simulation. Every company is fictional. The amber label on every screen says so."
- "The headline reads **14 customers need your review: 5 high priority and 9 early warning**, as of 3 January, simulated. Everything on this page was computed by the engine from data delivered up to that date, nothing later."
- Point at the ranked list: "Most urgent first. The top case is `CL-00072`; the next is `CL-00011`."
- "WASHEEJ is not a churn score. It tells an RM **why** activity dropped and what is **not known**."
**Numbers on screen (verified at this date):** 120 customers, 46 cases so far (5 high priority, 13 early warning, 11 monitor, 13 inconclusive, 4 contextual change).

### Section 2: The data (1:00) · page **Customers**
**Navigate:** rail → **Customers**. Scroll briefly; open **`CL-00011`** (شركة المنارة للأغذية), show the five charts and the product chips.
**Say:**
- "120 fictional customers, 24 months, 2,880 monthly records, 535 Arabic RM notes. It is the team's approved workbook, validated by 34 checks with 6 warnings I can show you."
- "It is **monthly aggregates**, not raw transactions. That limits how early we can see things, and I will show you the effect."
- "The answer key is hidden. The engine never sees it. Only the evaluation joins it, after the run, and a test enforces that."
- On the customer page: "Products are shown as known on the date. A closure is not visible before it happens."
**If asked "why synthetic?":** no bank data is available to us; the headline risk is that we generated the data ourselves, which is why we measured its realism and prepared an outside blind review (not done yet).

### Section 3: Live processing (1:30) · page **Live monitoring**
**Navigate:** rail → **Live monitoring** (group "How we know"). Set speed **Normal** (4 days/s). Press **Play**. After about 7 seconds the clock reaches 1 Feb 2026. Press **Pause**. Click filter **Cases only**.
**Say:**
- "This is a replay of synthetic records in time order, the way a feed would arrive: **customer messages on their own dates, monthly figures on the 1st of the next month**. It is not a connection to a bank."
- While it plays: "Arabic customer messages arrive on their own dates (14 in this window) and the Arabic reader classifies each one."
- On 1 February: "The January figures land. Watch the strip at the top: records in, checks run, changes spotted, investigated, evidence checked, level set, cases." Expected: **17 changes spotted, 15 cases opened for the RM, 2 listed as not enough evidence** (verified by running the engine from 2 Jan to 2 Feb).
- "Every line here is a real engine event, including the ones that say **no case needed**."
- *Optional, 20 s:* rail → **Timeline**, click **1 Jan 2026**: the December snapshot (120 rows, clearly labelled as a monthly aggregate), 12 changes spotted, 9 cases opened, 3 not needed.
**Speed facts (Phase 3 report, 20 Nov):** an ordinary day takes about 1.8 ms; the heaviest snapshot day about 3.6 s; a full 24-month replay 42 s on this laptop (120 to 148 customers; I have not measured a bank-size portfolio, so do not claim scale).

### Section 4: One case, end to end (2:30) · page **Cases → ALM-00026**
**Navigate:** rail → **Cases** (tab **Needs review**) → open the **شركة المنارة للأغذية** row (`ALM-00026`, high priority).
**Case facts (verified):** small food company, 14 employees, RM-008. High-priority investigation, rule **R3**. Data month Nov 2025; case window Sep to Nov 2025; opened 1 Dec 2025.

**4a. Detection (0:40).** Click the **Technical details** tab.
- "Detection is **code**: `persistent_breach_monthly_v1[level6_sector]`, alert tier, confirmed by a second baseline. The trigger is **payroll**: below its expected range in 3 of the last 3 months."
- "**Money in is steady, up about 4%.** A simple money-in rule would never have fired on this customer. That is the point of looking at several signal families."
- Say this sentence on purpose: "Detection says **something changed**. It cannot say **why**."

**4b. Investigation (0:50).** Back to the top of the page, then **All evidence**.
- "The investigation runs **11 fixed evidence tools** and scores **8 explanations**. In this default mode **no AI model is involved**: the tools, the scoring and the report are deterministic code. The report says so on this line: **'Written by: Fixed template, no AI model'**."
- Read three evidence lines (all in the case):
  1. "Transfers to the customer's **own accounts at other banks** average **SAR 228,503 a month, 5.69 times the usual SAR 40,141**."
  2. "Payroll through this bank now covers **9 employees against a usual 13** (−30.8%), while the company's recorded headcount is 14."
  3. "The customer is **−18.6%** against its own level while its **sector median is +0.3%** (19 peers): a customer-specific change."
- Also a note: "A management and signatory change was recorded; on 23 November the new CFO asked for **two years of statements and a list of all products and fees**" (Customer messages tab, original Arabic: «المدير المالي الجديد طلب كشوف حساب لآخر سنتين وقائمة بكل المنتجات والرسوم»).
- "Three independent signal families agree: **payroll, liquidity, interactions**. That is what makes it high priority (rule R3: breadth of 3, alert tier, high confidence)."

**4c. Uncertainty and the action (0:50).**
- Column **Not known**: "We state what we cannot see: the customer's activity at other banks, the reason for the change, and **that the receiving accounts belong to the customer is asserted by the data but never verified**. We also say that a missing feed cannot be told from a true zero."
- Tab **All 8 explanations**: "Moving to another provider is strong. Seasonality, contraction and disruption are unlikely. It is a **balance of evidence, not a probability**."
- Bottom bar: "Suggested next step: **RM relationship review** (PB-DET-01): call the customer, review service and pricing internally first, check the package fits, record the customer's reasons. And the **Never** list: no automatic contact, no discounts without an eligibility check, never tell the customer we think they are moving to a competitor."
- **The gate:** "Technical details → 'Evidence gate passed: every number traces to an evidence item.' Seven deterministic checks: numbers traceable, facts cite evidence, verdict equals the diagnosis, action from the fixed playbook, no raw identifiers, no forbidden claims such as 'competitor' or 'probability', and the right customer. A second check covers the ten questions every case answers."

### Section 5: It knows when not to warn (0:45)
**Navigate:** in **Cases**, open **`ALM-00036`** (شركة اليسر للصناعات), then tab **No action needed** and open **`ALM-00005`** (شركة الرؤية للمقاولات).
- **`ALM-00036` (distress):** "Money in is −48%. A simple rule says 'losing the customer'. WASHEEJ finds **repayments 83 days late and the credit limit 99% used** and says **business contraction with financial distress**: early warning for a **business-health check-in** with the credit team, and the playbook says **'Do not treat as a retention case'**." Level rule **R5**.
- **`ALM-00005` (seasonal):** "Money in is −19.4% against the customer's own level but **−4.3% after allowing for its sector in the same months, with Eid al-Adha and Hajj in the window**. WASHEEJ labels it **contextual change** and opens **no RM case**. The reason is logged."

### Section 6: RM workspace and the Arabic/English report (1:15)
**Navigate:** go back to **`ALM-00026`**. Show the bar at the bottom: **Approve step / Different step / Not an issue**, reason, note.
- Press **Approve step** (reason "The evidence is convincing"), then **Record decision**. "A toast confirms the decision; the **hash of the approved report** is under Technical details. The log is append-only. Nothing is sent to anyone."
- Click **RM report (PDF)** (top of the page; opens in a new tab). "A4 report for the RM: what changed, timeline with charts, evidence, the 8 explanations, findings, uncertainty, recommended actions, the decision record, and the method with a SHA-256 fingerprint."
- Click **Download PDF**. Then click **النسخة الإنجليزية / Arabic version** and download the Arabic one. "Same facts, **fully Arabic and right-to-left**: headings, tables, evidence, rules, chart labels, even the page footer. Company names and the customers' original notes stay as written."
- If you want the report to show a decision already recorded, open `ALM-00046` instead (already approved).
**Verified today:** the PDF is produced by the Chrome already on the machine, headless, against 127.0.0.1 only; I downloaded English and Arabic PDFs for two cases and scanned the text: no Arabic in the English PDF except the wordmark, company name and original notes; no English in the Arabic one except case and evidence references. A full simulation test checks that every engine sentence has an Arabic rendering with the same numbers.
**Do not claim:** that the Arabic has been reviewed by a native banking reviewer.

### Section 7: Honest evaluation (1:00) · pages **Scenario lab**, **Evaluation**
**Navigate:** rail → **Scenario lab** → dataset **Approved team dataset, v1** → read the table → rail → **Evaluation**.
- Lab (verified): "Expected scenario against what WASHEEJ concluded. Evaluation only; the answer key is joined after the run. Warned by the onset month: **S02 6 of 6, S08 6 of 6, S03 5 of 6, S04 3 of 6, S05 2 of 6, S06 1 of 6, S01 0 of 6, S07 0 of 6**. Distress (S09) classed as contraction, never as a move: 6 of 6. Seasonal and stable: **no RM case for all 66**. That is on 6 customers per scenario, so one customer is 17 points."
- Honest miss: `CL-00033` (S07, silent withdrawal): "money fell 17%, transfers did not rise, no strain. WASHEEJ says **inconclusive**, correctly refusing to guess. The first warning came **four months after the labelled onset**. A simple money-in rule would have seen it."
- The latest measurements (loop report, 4,000-customer untouched holdout, scored once, synthetic):

| | WASHEEJ warning tier | Simple money-in rule (−20%) |
|---|---:|---:|
| Healthy customers flagged | **1.7%** (61 of 3,560) | 70% |
| Share of flags that are real, at 8% declining | **54.5%** | 9.4% |
| Declining caught within 90 days | 59.7% | 75.3% |
| Caught 1 to 3 months before onset | 33.1% | not reported |
| Median lead (first warning to onset) | 1 month | |

  "**WASHEEJ is about 5 to 6 times more precise. It catches fewer decliners than the simple rules, and it misses quiet exits (S05, S06, S07: 25%, 34%, 16%).** Our targets were 80% recall and 1% false alarms; **neither was met**."
- Process proof: "We reproduced our own first benchmark exactly (0 differences in 1,976 values), found it flattered us because the data was too calm, and measured again. Of three improvements, one was **rejected by a rule we wrote before scoring**."
- Evaluation page: "This page is the Phase 3 snapshot with Stage 2 and Phase 3 side by side, and the lag-12 and no-calendar baselines, including where they win."

### Section 8: Local AI and its limits (0:45) · page **Where this runs**
**Navigate:** rail → **Where this runs**.
- "Model **qwen3:8b**, 8.2B parameters, Q4_K_M, Apache-2.0, on **Ollama at 127.0.0.1:11434**, weights fingerprint **`500a1f067a9f`**, on an 8 GB laptop GPU. The page shows the blocked-connection count: with `WASHEEJ_OFFLINE=1` any non-local connection is blocked and counted."
- "A test runs the whole product under that guard: replay, a case, the report, the local model and the Arabic reader. **20 connections checked, the only one blocked was our deliberate test to example.com.**"
- Back on a case → **Written report** tab: press **In English** or **In Arabic**. It takes about 17 to 40 seconds. "The model **rewords** the report. It cannot add a number: the gate checks the draft. If it fails the gate, the template replaces it. That fallback is a feature."
- **State the limits:** "Today the model adds wording, not analysis. On our team data it passed the gate **78%** of the time (14 of 18), **Arabic 1 of 3**; with prompt v2 it is 72% pooled over 36 cases, Arabic 3 of 3. It asks for almost every tool, so tool choice is weak. This is 18 cases and one run, with no confidence interval."
- "The guard covers this Python process only. It does not audit the operating system or Ollama itself; installation needs the internet once. **We do not claim compliance or approval.**"

### Section 9: Close (0:30)
**Say:** "Since your feedback: a validated synthetic dataset and an honest benchmark, an investigation that explains itself and says what it does not know, a fully local model with a gate, an RM workspace with Arabic and English reports, and a measured result that is **precise but not yet early or sensitive enough**. The most valuable next step is outside validation. I have four questions."
Then ask questions 1 and 2 from section 6 below (keep the rest for the discussion).

---

## 5. How this answers your mentor's earlier feedback

| His point | Where we are (completed) | Still open |
|---|---|---|
| **Synthetic data quality and validation** | 34 validation checks, hidden answer key kept apart by test; realism compared with two real foreign datasets (generator v1 was 5 to 8 times too calm; v2 added noise, look-alikes, 65 note templates); several holdouts, each scored once with the code frozen | Realism test **inconclusive**; blind review by outsiders **not done**; Arabic labels written by us |
| **AI agents that investigate transaction patterns** | One bounded agent: 11 evidence tools, 8 explanations, INCONCLUSIVE allowed; deterministic by default; optional local model | **Monthly aggregates only**, no payer-level transactions in the app; the model adds wording, not analysis |
| **Proactive customer intelligence** | Live replay, concern levels, RM queue, playbook of 5 fixed actions, decision log | Early signal is modest: **33% warned before onset**, median lead **1 month**; monthly data confirms about 2 to 3 months after the first visible change |
| **Sovereign AI and local deployment** | Local qwen3:8b, loopback-only, egress guard and test, "Where this runs" page, 4 models benchmarked | Not a bank deployment; installation needs internet once; no compliance claim |
| **Benchmarking and honest evaluation** | Baselines always shown (lag-12, no-calendar, simple RM rules), intervals, preregistered rules, a rejected iteration, failures published | No target met; no real data; no calibrated risk score |

**Local model benchmark (18 cases, temperature 0; `docs/LOCAL_MODELS.md`):** only `qwen3:8b` met the four hard requirements fixed in advance (weights on GPU, valid JSON ≥90%, gate pass ≥90%, ≤60 s per case): gate pass 100% after one re-ask on the older weekly data; `qwen3.5:4b` 83%; `phi4-mini` 56% and never used tools; `qwen3:4b` (thinking-only) 0% valid JSON in the budget. Not tested for disk reasons: Ministral 3 8B, Granite 4, Gemma 4 E4B, Qwen3.5-9B.

---

## 6. Four questions for him

1. **Validation:** "Our benchmark is self-made, and the realism test was inconclusive. For a bank to take this seriously, what is the minimum credible outside evidence: expert-labelled cases, a retrospective test on real churned accounts, or a shadow-mode pilot, and what sample size would you expect?"
2. **Operating point:** "Our warning tier flags 1.7% of healthy customers but catches about 60% of decliners within 90 days. The highest tier flags 0.1% but catches 14%. Would you lead with that funnel, or would investors and banks want one headline recall?"
3. **Role of the model:** "In our tests the local model mostly rewords, and the one place it adds recall, reading Arabic notes, doubles the false warnings. Where would you test a local model next: few-shot or fine-tuned note reading, a larger model on a bank GPU, or leave the analysis deterministic?"
4. **Data first:** "The biggest limit is monthly aggregates. If we could get only one extra data source into a pilot, payer-level collections, settlement timestamps, or RM notes with timestamps, which would you push for, and how early do banks usually share it?"

---

## 7. Claims to avoid (not supported by evidence)

| Do not say | Why | Say instead |
|---|---|---|
| "WASHEEJ predicts attrition" or "catches customers before they leave" | 33% warned 1 to 3 months before onset on synthetic data; first warning is usually after the first visible change | "Explains a drop and flags it with evidence; early detection is modest and measured on synthetic data" |
| "It beats simple rules" | Simple rules catch more decliners (59.7% vs 75% to 89% at 90 days), at 66% to 73% false alarms | "About 5 to 6 times more precise; lower recall" |
| "It meets 80% recall / 1% false alarms" | 59.7% and 1.7%; targets not met | State both numbers |
| "Zero false alarms" | The 0 of 680 came from a generator too calm (no healthy product closures) | "1.7% on realistic look-alikes" |
| Any figure for STC Bank, ROI, revenue saved | No real data; CLAUDE.md forbids ROI claims | "Synthetic, illustrative" |
| "AI agent investigates autonomously" | Default is deterministic code with no model; one agent, wording only | "Deterministic investigation; optional local model rewords under a gate" |
| "The model never makes mistakes" / "accurate" | 78% gate pass on 18 cases; the gate catches the rest | "The gate stops unsupported numbers" |
| "Arabic understanding is 96%" | Rules were tuned on those 48 phrases; blind first pass was 0.69; the local model 0.77 | "0.69 blind, 0.96 after tuning; labels written by us" |
| "The data is realistic" | Realism test inconclusive; blind review not done | "Closer to real than v1; not proven" |
| "PDPL-compliant", "certified", "approved", "fully offline" | Guard covers one process; install needs internet | "Built to run on the bank's side; compliance is the bank's decision" |
| "Live bank feed", "integrates with STC" | It is a replay of synthetic records | "Replay in time order" |
| "Novel worldwide" | Other vendors exist (CLAUDE.md rule 8) | Do not mention |
| "Scales to a bank portfolio" | Measured on 120 to 148 customers live; 1,000-customer sets offline | "Not yet tested at bank scale" |
| "The Arabic report was reviewed by bankers" | It was not | "Needs native review" |

---

## 8. Technical answers for likely questions

| Question | Answer (verified source) |
|---|---|
| **What is the baseline?** | The customer's own level over the previous 6 months (2-month gap), a sector-adjusted version (peers in the same months), and same-months-last-year. Nothing is trained. Research report §1. |
| **What triggers an alert?** | A core measure (money in, payroll, card sales) below range in 2 of 3 months, down 15%+, on both baselines; balance and logins need −25% and can only raise a watch. Interaction, product-dormancy and service signals can open watch cases. |
| **Can the AI invent a number?** | No. Numbers come from tools. The gate checks every number and date in a report against the cited evidence (7 checks). A draft that fails twice is replaced by the template. |
| **Detection vs agent?** | Detection = rules on monthly series (why: *something changed*). Investigation = evidence tools + scoring (why: *what explains it*). The optional local agent selects tools and writes the report under a JSON schema and the gate. |
| **How do you avoid label leakage?** | The answer key lives in `hidden/`; only `eval/` reads it, after the engine finishes. The engine sees only delivered records. Holdouts were generated after the code was frozen and scored once; code hashes were rechecked. |
| **Why monthly, why a lag?** | That is the data we have. Monthly snapshots cap lead time: first warning is a median 2 to 3 months after the first visible change. |
| **Why one agent?** | Simplicity and auditability (CLAUDE.md rule 3). |
| **Why qwen3:8b?** | It was the only model that met the hard requirements on 8 GB. Apache-2.0. Thinking mode is too slow (about 3 minutes per case). |
| **How are quiet exits handled?** | Poorly. Money falls with no corroborating signal; WASHEEJ says inconclusive. A "REVIEW" from one specific sign (payroll −15%, 2+ complaints, a risk note) lifted pre-onset coverage from about 29% to about 53% at about 2% extra review volume **on the benchmark**, but it was then **tested with realistic note base rates and healthy contraction and failed** (extra coverage 20 points but 27% of healthy customers reviewed; the payroll sign flags healthy shrinking firms), so it is **not built** (`deliverables/early_detection_impl/01_Results.md`). |
| **Why does WASHEEJ warn less than before?** | One declining metric alone no longer warns (single-signal cases start as Monitor). Phase 3: false warnings 1.5% → 0% on that holdout, warning by onset 56% → 45%. |
| **How does it treat Ramadan, Eid, Hajj?** | A Hijri calendar overlap is evidence for seasonality; the sector-adjusted expectation removes what peers did in the same months. On real SAMA POS series the calendar helps in event weeks in 4 of 5 series but does not reduce false alarms overall. |
| **Tests?** | **268 tests pass** (run 20 Nov), including no-egress, hidden-label separation, gate, report and localization tests. |
| **Hardware and speed?** | RTX 3070 Laptop 8 GB; model about 6.4 GB; about 17 s per local report; template report is instant. |

---

## 9. Completed work vs planned (the closing summary)

**Completed and visible today**
- Synthetic ledger and validation; monthly team-format engine replaying 24 months; chronological live processing over SSE.
- Detection (persistent breach, product dormancy, interaction and service signals); 11 evidence tools; 8 explanations; 6 concern levels; evidence gate; ten-question check; fixed playbook; decision log with report hash.
- Web app: Overview, Cases, Customers (RM area); Live monitoring, Timeline, Scenario lab, Evaluation, Where this runs.
- RM report as A4 PDF in English and Arabic; the whole interface in Arabic with right-to-left layout (today).
- Local qwen3:8b with egress guard and an offline end-to-end run; 4-model benchmark.
- Honest evaluation trail: Phase A benchmark, harder generator, loop with a preregistered rejection, early-detection research.

**Planned, not built**
- Done since: experiments E1/E2 were run and **failed** (no REVIEW tier built); candidate B was measured and **rejected** by its preregistered rule (false warnings +0.4 points on realistic-notes data). Both are reported in `deliverables/early_detection_impl/`.
- **Blind review by people outside the team** (pack ready); independent Arabic labels.
- A "sustained unexplained collapse" rule for quiet exits, designed to stay within the false-alarm limit; a payer-level generator.
- Refresh the cached Lab and Evaluation pages so they match the current code.
- Native review of the Arabic wording; merge of the unmerged branches.

**Next priorities, in order:** (1) outside validation and independent Arabic labels; (2) E1/E2 before any new detection rule; (3) richer data (payer-level, timestamps) if a pilot is possible; (4) refresh the demo pages and review the Arabic.

---

## 10. If something goes wrong in the demo

| Problem | Do this |
|---|---|
| The page shows nothing | Check the server window; reload; confirm port 8600 |
| The local model is slow or blocked | Say "the gate blocked it and the template took over; that is the design"; move on |
| PDF download fails | The page falls back to the print dialog; choose Save as PDF |
| A number on screen differs from this script | Trust the screen; cases are deterministic but the decision log changes the queue |
| He asks for something we do not have | "Not built yet. It is in the plan as…" (section 9) |

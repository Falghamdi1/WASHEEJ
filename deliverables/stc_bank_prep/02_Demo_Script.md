# Demo script: the relationship manager's journey

**SYNTHETIC DATA ONLY.** Fictional customers, not STC Bank data. Program Stage 8, B2. Build: branch `post-hackathon` at the final
commit `13c433f`, run locally (`S8-D1`). English, with the Arabic screen names where the presenter switches language (`S8-D5`).

**Dry run (C3), 19 Dec 2026:** every step below was done in the app on the final code, on a scratch database, in this order. The
case figures quoted here are read from the case answer saved during the dry run
(`data/processed/analysis_results/stage8/c3_case_ALM-00026.json`).

## 1. Before the meeting

1. Check the engine: `python -m pytest tests/test_s8_material.py -q` must pass. It checks that the engine code is the final
   commit's, apart from the database-migration fix approved on 20 Dec 2026, which no scoring code uses. (The code hash also
   depends on line endings, so it is not compared by hand.)
2. Rebuild the screens from the final source: `cd web` then `npm run build` (offline; uses the installed packages). The built
   folder is not in git and can be older than the source.
3. Start the app on a **fresh database file**, so the demo data you use every day is not touched and nothing needs resetting:

   ```powershell
   $env:PYTHONPATH = "."
   $env:DATABASE_URL = "sqlite:///C:/temp/washeej_meeting.db"
   $env:WASHEEJ_AGENT_S4 = "GE"
   Remove-Item Env:WASHEEJ_MODEL_E2, Env:WASHEEJ_AGENT_P8 -ErrorAction SilentlyContinue
   ..\WASHEEJ_PLATFORM\.venv\Scripts\python.exe deploy\run_local.py
   ```

   Open `http://127.0.0.1:8611`. Use a new file name for each rehearsal, or delete your own rehearsal file first.
4. Do not use the Arabic local-model report button live (`S8-D8`). The screens and reports shown below come from the engine and
   templates, not from the language model.
5. Have the deck open on slide 5 (the recorded Arabic video) as a fallback if the laptop or app fails.

## 2. Full path (10 minutes)

Say first: "Everything you will see is synthetic: fictional customers and a simulated bank. Nothing here is STC Bank data."

| Step | Do | Say |
|---|---|---|
| Entry | Sign-in screen → **Enter the demo** → **Junior team member** | "Perspective entry is a demo feature, on this machine only. A real deployment signs people in." |
| Junior review | Overview → open شركة المنارة للأغذية → **Start review** → **Escalate to the manager** → reason "The evidence needs the manager's judgement" → **Confirm** | "A junior colleague reviews first and passes it up. They cannot decide for the manager." |
| Switch | **Switch perspective** → **Relationship manager** | |
| Overview | Read the headline and **Most urgent first** | "Ordered by level, then by how far below expected. Each row says what dropped and the leading explanation." |
| Case | Open the same case | "What happened, why the bank should care, what next, and whether it passed the evidence check." |
| Figures | Point at the payroll panel | "Payroll through the bank is 19.1% below what this customer's own history and its sector led us to expect: SAR 225k against 278k. It now covers 9 employees instead of the usual 13; the company's recorded headcount is 14." |
| Explanations | Scroll to **Possible explanations** | "The same evidence is weighed for each explanation. Activity moving to another provider is supported: transfers to the customer's own accounts at other banks are 5.69 times usual. Seasonality, contraction and a temporary dip are weakened, each with the evidence against it. This is a balance of evidence, not a probability." |
| Unknowns | **What we do not know yet** | "We say what we cannot see, including that the receiving accounts are not verified as the customer's." |
| Decide | **Accept the case** → **Approve** → reason → **Record decision** | "The manager decides. The system only suggests a step from a fixed playbook." |
| Act | **Add an action…** → **Contact the customer** → follow-up date → **Confirm** | "A task with an owner and a date. Nothing is sent to the customer; the system only records the task." |
| Timeline | Point at the case timeline: decision Approved, action Planned, customer contact Pending | "Recorded, not completed." |
| Report | **Full report**, then switch to **عربي** | "The full investigation report, in English and Arabic, labelled synthetic and internal." |

**Optional, if there is time: closing needs a supervisor.** Cancel the contact task (**Cancel action** → **No longer needed**) →
**Close the case** → choose an outcome and a reason → **Confirm**. The screen says the case waits for the supervisor. **Switch
perspective** → **Team supervisor** → open the case → **Approve the request** → **Confirm**. The outcome is recorded. Closing a case
at the two highest levels, and any referral to another department, always waits for a supervisor (`washeej/ops/service.py`,
`needs_approval`).

Close with: "The relationship manager decides. Every number on these screens is checked against the evidence before anyone sees it."

## 3. Short path (3 minutes)

Enter as **Relationship manager** directly. Overview → open شركة المنارة للأغذية → the payroll figures → **Possible explanations**
(supported and weakened) → **What we do not know yet** → **Approve** → **Record decision** → **Contact the customer** → the timeline.
Skip the junior step: the case then shows "not started" for the review, which is true and does not need explaining.

## 4. Traps

| Trap | What to do |
|---|---|
| Someone asks for a probability or a risk score | There is none on screen by design (`D-2`, `D-3`): with synthetic data only, nothing is calibrated on real outcomes |
| Someone asks how accurate it is on real data | It has not been tested on real data. All results are on synthetic banks; the deck says so |
| Someone asks whether it contacts the customer | It never does. Contact is a task a person records and completes |
| The Overview headline reads `1 are high priority` | A known wording slip in the product, left unchanged in Stage 8 |
| The Arabic report says «الرواتب عبر البنك انخفض» | A known grammar slip (the verb should agree); left unchanged in Stage 8 |
| The Arabic local-model button | Not used live (`S8-D8`); if asked, say the gate checks model drafts and the demo uses the template reports |
| The app does not start | Show slide 5 (the recorded video). It was recorded on an earlier build; its Overview footer shows a miscount fixed since |
| A second rehearsal on the same database | Steps already taken stay recorded. Start each rehearsal on a new database file |

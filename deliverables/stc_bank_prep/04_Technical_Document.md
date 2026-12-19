# WASHEEJ technical document

**SYNTHETIC DATA ONLY.** Every customer, case and result below is from fictional, generated data, not STC Bank data. WASHEEJ is a
working prototype: it is not production ready, and nothing here is a compliance claim. Program Stage 8, B4. It describes the code at
the program's final commit (`13c433f`, branch `post-hackathon`, not yet merged or published). Figures are listed with their sources
in `figures.json`.

## 1. What it does

WASHEEJ watches the monthly activity of corporate customers against each customer's own history, its sector and the Hijri and
Gregorian calendar. When a shortfall persists, it opens a case, checks the evidence for and against competing explanations, and
says what it found: seasonal, business contraction, relationship deterioration, or INCONCLUSIVE when the evidence is thin. It
proposes one step from a fixed playbook. The relationship manager (RM) decides; nothing contacts a customer automatically.

## 2. Components

The diagram is `03_Architecture.svg` (source `03_Architecture.mmd`).

| Part | What it is | Where in the code |
|---|---|---|
| Data | Customer activity held as Parquet files, read with DuckDB and pandas. Bad rows are quarantined, never repaired | `washeej/ingest`, `washeej/team` |
| Detection | Customer-specific baselines with calendar and sector context; a persistence rule turns a lasting shortfall into a warning | `washeej/team/monthly.py`, `washeej/detect.py` |
| Evidence tools | 11 deterministic checks on the demo data (data coverage, calendar, sector, money in against money out, transfers, products, distress, engagement, interactions, persistence, service quality). Each finding has an id and a strength | `washeej/team/tools.py` |
| Diagnosis | 8 competing explanations, rolled up into 3 verdicts, or INCONCLUSIVE | `washeej/team/concern.py`, `washeej/schemas.py` |
| Evidence gate | Blocks a report that states any figure not in the evidence, changes the verdict, or makes a forbidden claim. With Part G on, it also checks the direction and measure of each statement, near-repeats, and wording that contradicts the verdict | `washeej/gate.py`, `washeej/gate_s4.py` |
| Evidence types (Part E) | Each evidence item carries a type; an unreliable month carries no figure and supports no claim | `washeej/evidence_types.py` |
| Investigation agent | One agent. Reports come from a fixed template by default; on request a local language model drafts one, and the draft must pass the same gate | `washeej/agent.py`, `washeej/llm` |
| Workflow | Case and recommendation records, supervisor approval, closing outcome, full history and audit log, in PostgreSQL (or SQLite for a single machine) | `washeej/ops` |
| Web app | React, Arabic and English, for the RM, supervisor, analyst, junior, read-only reviewer and administrator | `web/` |
| Live lab | Replays a synthetic dataset record by record through the unchanged detector, for analysts and supervisors | `washeej/live` |

**Switches.** Gate Part G and evidence types Part E are off in the code and on in the deploy configuration (the user's decision of
16 Dec). The V2-G model and the agent fixes F1 to F6 are off.

## 3. What a case holds

Every recommendation has the same 7 fields: reason, evidence, owner, priority, status, time and outcome. Owner, status and outcome
are read from the linked workflow rows, never typed in twice.

- **Roles:** 6 (administrator, RM, supervisor, analyst, junior, read-only reviewer). Scope is enforced on every data route; a junior
  sees no contact details.
- **Playbook:** 5 fixed steps, one per verdict or scope, each with what must never be done. RM tasks come from a closed list of 7
  kinds; `contact_customer` only records that the RM made contact.
- **Approval:** closing a case at one of the two highest concern levels, or referring it to another department, waits for a different supervisor of the RM's
  team; a refusal needs a note.
- **Closing:** every close needs one outcome from a closed list of 7, stored with the closing event.
- **No probability on screen.** The screen shows a level, the evidence and how much data there is. A probability would need
  calibration on real outcomes, and only synthetic data exist (decisions D-2 and D-3).

## 4. The models, and what they do not do

- **Today's engine (S0)** is statistical baselines plus rules. It is what runs in the demo.
- **V2-G** is a set of LightGBM models, one per synthetic bank, trained offline on historical outcomes with a strict as-of date. It
  passed a pre-registered, sealed test on synthetic data (§6). It is built behind an off switch, and when switched on it only adds
  a label in the live lab, on the synthetic data it was validated on. The demo data are outside that domain.
- **The language model** (a local open-weight model run through Ollama on the same machine) only words the report. It never
  produces a figure, a verdict or an action.
- **No model is evidence of cause.** The investigation, gate and agent never read a model output as evidence.

## 5. Data WASHEEJ needs

Monthly, per corporate customer: money in and out by channel, transfers to the customer's own accounts at other banks, card and point-of-sale sales, payroll count and amount, balances, product holdings, RM interactions,
and the sector. Only pseudonymous ids and aggregates reach the language model. What a bank actually holds, and how often, is the
first discovery topic (`05_Discovery_Questions.md`).

## 6. What has been tested

On the final code:

| Check | Result |
|---|---|
| Automated tests (SQLite) | 1,060 passed |
| Database-backed tests on PostgreSQL | 269 passed |
| Live-lab scenarios | 12 of 12 passed every check, equal to the recorded run |
| Docker | fresh build, sign-in, a recorded decision and action, restart: all kept |

**Sealed test on synthetic data** (Stage 2; independent seeds, frozen rules, banks A to D, 4 synthetic banks):

| Measure | Today's engine | With V2-G |
|---|---|---|
| Decliners detected within 60 days after onset, of 2,160 | 702 | 883 |
| Early warning (before onset) | 176 | 177 |
| Healthy or recovering customers warned at least once, of 20,880 | 39% | about the same |

Detection improves after onset; **early warning does not**. Today's engine warns a large share of healthy customers at least once;
the sealed rules limit any rise in that share, not its level. These are synthetic results and say nothing about accuracy on a
bank's customers. The test was run on 8 Dec and reproduced exactly on the final code on 19 Dec, for both today's engine and V2-G.

## 7. Security and deployment as built

- Runs on one machine, or as three Docker services (database, one-shot setup, app). The database has no published port; the app
  listens on the loopback address only.
- Passwords and the sign-in secret come from a local settings file, never from the code.
- Every read of a company representative's details is audited; administrator screens show users, roles, grants and the audit log.
- **Not done:** TLS, single sign-on, a penetration test, a bank security or model-risk review, or any certification. These are
  questions for a pilot, not claims.

## 8. Limits and open items

- **Synthetic data only.** No real banking result exists.
- **No early-warning gain** in any pre-registered test.
- **A missing data feed can still read as zero** in some checks (the Stage 4 part meant to fix this failed validation).
- **Arabic model drafts** are blocked by the gate more often than English ones; the template report is used by default. In the demo
  the Arabic local-model button is not used live (S8-D8).
- **The V2-G label** cannot be seen on the demo data, which are outside its domain.
- **Merge and publication** of this code to the main branch have not been done.

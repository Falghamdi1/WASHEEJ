# Business demo refinement

30 Nov 2026, branch `demo-ui` (off `live-simulation`). Local commits only; not pushed, not merged.
**All data are SYNTHETIC.** No customer outcome, bank result or improvement shown here is real.

## 1. Changed

| What | Where |
|---|---|
| Navigation: exactly Overview, Cases, Customers, Settings, for every role | `web/src/v3/AppV3.tsx` |
| "My work" removed. Next step and owner are on Cases; notifications and team activity are on Overview | `CasesV3.tsx`, `OverviewExtras.tsx` |
| Monitoring and analytics (including the live simulation lab) open from Overview; Users and access is a Settings tab | `pages/Overview.tsx`, `Settings.tsx` |
| Cases: needs attention first, then in progress or watched, no action, decided; **approved last**; one plain status per case | `CasesV3.tsx` |
| Case page: "Why it matters" is the first block (what happened / why the bank should care / what next) | `CaseStory.tsx`, `CaseV3.tsx` |
| One chart per case, tied to the headline figures (and the employee count for payroll customers); the separate chart panel is gone | `CaseStory.tsx`, `washeej/api/story.py` |
| Competing explanations as cards: plain meaning, status, supporting and contradicting evidence; one "what we do not know" list. The score bars are gone | `CaseStory.tsx` |
| The headline is the customer; the leading explanation is labelled "not established" | `CaseV3.tsx`, `CasesV3.tsx` |
| Wording follows the strength of the evidence: a close call says "two explanations fit about equally" | `story.py`, `CaseStory.tsx` |
| Customers page: renamed in the navigation; its content is unchanged | `AppV3.tsx` |
| Six demonstration scenarios on Overview and a switcher on the case page, picked by rule from the current cases | `washeej/api/story.py`, `Scenarios.tsx` |

The classic interface (`?ui=v1`) is unchanged. Detection, investigation, evidence gate and playbook are unchanged.

## 2. Already working before this pass
Detection and investigation, the evidence gate, approve / change / dismiss, the case workflow and history, full report and PDF
download, roles and scope, Arabic and English, the live simulation lab.

## 3. Same figures everywhere
`tests/test_demo_story.py` checks that, in the case months, the chart's actual and expected values add up to the alert's own
totals for every case, that the employee
count equals the figure in the payroll evidence, and that scenarios are chosen from current cases only. The headline difference
compares the three case months with what was expected for them; the employee count compares the last of those months with the
six months before them. Both periods are written on screen. In four cases (including the seasonal scenario) today's re-estimate
of "expected" differs from what was expected when the case was raised; there the case months show the alert's own monthly
average and the screen says so.

## 4. Demonstration scenarios (manager RM-008, replay date 3 Jan 2026)
| Story | Rule | Case today |
|---|---|---|
| Payroll decline with evidence | payroll down 10% or more, early warning or higher, leading explanation "moving to another provider" | ALM-00026 |
| Possible financing strain | leading explanation "financial distress", warning level | ALM-00036 |
| A change with a normal reason (seasonal) | suppressed case with a benign leading explanation | ALM-00005 |
| Conflicting evidence | two live explanations within 0.15 of each other | ALM-00039 |
| Not enough evidence | inconclusive | an inconclusive case |
| Changes across several products | two or more measures down | another warning case |

They are not separate records: they are the engine's own cases on `team_v1`. Other roles see the stories their scope covers.
**Switching datasets** happens in the live simulation lab (analyst and supervisor); the rest of the product stays on `team_v1`,
as decided for the lab.

## 5. Simulated
- All data, the replay date, and the customers' representatives.
- "Contact the customer" records a task. Nothing is sent to anyone.

## 6. Still needs backend work
- Explanations the framework does not have: financing or credit restructuring, treasury and liquidity management, movement
  between the customer's own accounts. Adding them changes investigation logic and needs your approval.
- Switching the whole product (not only the lab) to another dataset.
- Missing information is listed per case, not per explanation.
- Real customer contact, e-mail or bank actions.

## 7. Tests
30 Nov, after the last code commit (`a2c3560`):
- Full suite: **622 passed, 4 skipped, 1 failed**. The failure was a memory allocation error in
  `tests/test_p6_artifact_scan.py`; that file run alone: 3 passed.
- Two earlier full runs, made while the live matrix was running, crashed with a memory access error and gave no count.
- Seen in the built-in browser: Overview, Cases, case pages (payroll decline, financing, conflicting, seasonal) in English;
  case, explanations and Cases in Arabic; case and Cases at phone width; administrator and analyst views. English and
  Arabic PDF reports downloaded as PDF files (not read page by page).
- Not seen by eye: junior and supervisor views, tablet width, Customers and Settings at phone width after this change.

## 8. Limits
- The administrator sees Overview, Cases and Customers as an empty state with a link to Users and access.
- User notes and recorded outcomes keep the language they were written in.
- The "Chart beside the explanations": the current interface had score bars next to the explanation names and a separate chart
  panel; both are replaced. If another chart was meant, say which screen.
- No skill named "Frontend Design" is installed. The closest listed are `taste-skill` and `ui-ux-pro-max`; they were not used.
  The Impeccable guidance and a manual review were.
- Before and after screenshots: `docs/platform/screens/`.

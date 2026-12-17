# Program Stage 5: RM workflow and case management, results

**SYNTHETIC DATA ONLY. Fictional customers, not STC Bank data. A prototype, not production ready.**
17 Dec 2026, branch `post-hackathon` (local, not pushed). Plan `19_Stage5_Plan.md` (approved 16 Dec, "Approve all":
slices a to g, S5-1 to S5-6 as recommended; S5-3 amendment approved 16 Dec). Step-by-step record: `01_Roadmap.md`,
Stage 5 entries 16-17 Dec.

## 1. Result

The roadmap's three acceptance conditions for Stage 5 are met on synthetic data:

| Condition | Result | Where shown |
|---|---|---|
| Every recommendation has the seven fields (reason, evidence, owner, priority, status, time, outcome) | Met. `team_v1`: 164 of 164 stored cases; `team_gen_dev`: 213 of 213 (replayed to 1 Nov 2026). Existing Docker database: 29 of 29 old cases filled by the hash-checked backfill | slice b; slice g |
| Full history survives restarts | Met. On the Docker stack, a recommendation, an approval request, a refusal, a second request, an approval and a resolution were recorded; after `docker compose down` (volume kept) and `up -d`, an ordered dump of every history table and the app's answers for three cases were identical | slice g |
| No automatic contact | Met within the stated scope. `contact_customer` only records an action (tripwires on mail, HTTP, sockets, subprocess and browser: none fired); a scan of `washeej/` finds ways out in four named files only, none in `washeej/ops/` | slice f |

Full suite after all slices (Docker stopped, guarded): **SQLite 993 passed, 5 skipped, 0 failed**; **PostgreSQL 16, 19
database-backed files: 269 passed**.

Engine, detector, diagnosis, evidence gate, agent and playbook code are unchanged in Stage 5: the only code changes are in
`washeej/api`, `washeej/ops` (three migrations, `recommendations.py`, workflow service and routes), the web app, and one
approved fix to `eval/guarded_run.py` (§6). Thresholds, risk definitions and the Stage 4 switches are as decided (G and E
on through deploy config; code default off).

## 2. Slices

| Slice | What it added | Accept-when test | Commits |
|---|---|---|---|
| a | Every refusal carries a stable code (48 at this slice; later slices added theirs) with English and Arabic text; the Overview footer counts "Top N of M" from one list ("Top 5 of 4" became "Top 5 of 5") | `test_s5_refusals.py` 7 passed | f3a4a77 |
| b | One recommendation record per case (migration 0005); owner, status and outcome read from linked rows, never written back; hash-checked backfill command | `test_s5_recommendations.py` 24 passed on SQLite and PostgreSQL | 410d16c, a109f2e |
| c | Supervisor approval (migration 0006): closing at `early_warning` or `high_priority`, and `refer_department`, wait for a different supervisor of the RM's team; refusal needs a note | `test_s5_approvals.py` 20 passed | feac871, 1be131c |
| d | Every close needs one outcome from a closed list of seven (migration 0007), stored on the closing event; shown in case, customer and team views with no amounts | `test_s5_resolutions.py` 14 passed | 7a3e6a8, baefec2 |
| e | Customer view shows each case's scope (single product, several products, relationship-wide), the playbook step that scope chose, and the stored trail of decisions, actions and outcomes; nothing recalculated | `test_s5_scope.py` 6 passed | 3164b30, 5b0b4ba |
| f | No automatic contact: route test with tripwires, AST scan, playbook check (test only; no product code changed) | `test_s5_no_contact.py` 7 passed | 44a97a3, 4fbebf9 |
| g | Upgrade of an existing database (Docker volume from 14 Dec, schema 0004 to 0007), backfill, approval flow, restart check, gate check with G and E (no code changed) | run record in the roadmap | c83d8c3, 7a4a28c, d82ea11 |

## 3. Where the seven fields come from (S5-1, S5-2)

| Field | Source |
|---|---|
| Reason | Verdict, scope and the playbook rule that chose the action, kept apart from the rule that set the verdict |
| Evidence | The case's evidence ids for and against; missing, unreliable and tool-error items listed apart and never used for a claim |
| Owner | The owner of the latest open action, else the case's RM (on both datasets every case read `manager`) |
| Priority | Only from the concern level: `high_priority` high, `early_warning` medium, everything else low. Not a new score; the RM cannot change it |
| Status | One function of case status, actions, the RM's latest decision and any waiting approval (closed list of eight, including `awaiting_approval`) |
| Time | When the case was created (for backfilled rows, the case's own creation time) |
| Outcome | "open" until the case closes; then the person's explanation and the outcome from the closed list |

`recommendations` stays add-only for the application role (update and delete revoked); approval requests and decisions,
and the outcome column on case events, are add-only too. Each migration re-applies the revoke on an already-provisioned
PostgreSQL database and refuses to go down while it holds recorded history.

## 4. Upgrade of an existing database (slice g)

- **Stack:** the Docker stack built on 14 Dec (29 cases, 32 case events, 1 action, 3 decisions, schema 0004). The image
  was rebuilt from 4fbebf9; a `pg_dump` was taken first and kept outside the repository (it holds password hashes).
- **Migration:** 0004 to 0007 applied by `setup`; every row count unchanged.
- **Backfill (S5-3 amendment):** with the deploy setting G and E, the dry run refused: 27 of 29 stored reports matched,
  ALM-00013 and ALM-00024 did not, so nothing was written. Replaying each setting against the stored hashes: off 0
  differ, G alone 0, E alone 2, G and E 2. Part E (not G) causes it. The only change in those two reports is one line,
  "Tool baseline_calendar_check failed.", which Part E words as "could not run (a tool error, not missing data)"; action,
  verdict and confidence are the same. The 14 Dec cases were made with Stage 4 off, so the user chose to backfill with
  Stage 4 off for that one command: 29 filled, 1 action linked, 0 problems; the audit line records the switch value and
  the engine code hash.
- **History across a restart:** on ALM-00028 the RM asked to close, the supervisor refused with a note, the RM asked
  again, the supervisor approved, and the case closed with outcome `customer_explained`. After `down` and `up` the
  history tables and the app's answers were identical (apart from 3 audit lines from the check's own logins).
- **Gate:** with G and E on, all 46 cases listed by the app pass the evidence gate.

## 5. Changes people will notice

- **The demo has one supervisor.** Since the approver must be someone else, the supervisor perspective can no longer close
  an `early_warning` or `high_priority` case or refer one; both are refused with `no_supervisor_to_approve`.
- **Closing needs an outcome.** Closes recorded before 0007 show "no outcome from the list recorded"; nothing is inferred.
- **Existing tests changed** (each listed in the roadmap entry of its slice):
  - Slice b: `test_s3_tables.py` inserts carry the new required columns, and its 0003 up/down/up test empties
    `recommendations` first (0005 refuses to go down over recorded history).
  - Slice c: three tests that close the `early_warning` case ALM-00020 gain the approval step and its two events
    (`test_ops_workflow.py` 2, `test_ops_refinement.py` 1). `test_s3_decisions.py`'s pre-0004 role script also drops the
    two 0006 tables. Slice b's "0005 will not go down" test steps down to 0005 first.
  - Slice d: close calls pass an outcome (`test_ops_workflow.py` 2, `test_ops_refinement.py` 1, `test_s5_approvals.py`
    12). Slice b's view test expects the new `resolution` key. Slice c's 0006 migration test fills its database at head,
    then steps down, using a referral.
  - Slice e: slice d's exact-keys test for the customer-cases route now checks its own keys as a subset, because slice e
    adds keys to the same answer. **This makes that test weaker:** extra keys no longer fail it.
  - Full-suite fix: `test_s2_harness`'s allowed seeds also include the Stage 4 held-out seeds
    (`eval.s4_agent.HELD_OUT_SEEDS`), as it already did for the V2 seeds.
- **API snapshot:** retaken after slices a to e; each changed answer differs only by the added fields (`code`,
  `attention_total`, `recommendation`, `rm_decision`, `approval`, `resolution`, `scope` and their Arabic labels). With
  those removed, every hash equals the reference before the slice.

## 6. Deviations and amendments

| Item | What and why |
|---|---|
| S5-3 amendment (approved 16 Dec) | The stored case rows do not hold everything an investigation row needs, so a backfill "from the stored rows" would have invented fields. Old cases are filled only by re-deriving them and matching the stored report hash, all or nothing. Stricter than the plan |
| S5-4 storage | The approval wait is its own add-only record, not a new case status: adding a status rebuilds `cases`, which SQLite refuses once other tables point at it. Behaviour as decided |
| Backfill with Stage 4 off | Chosen by the user on 17 Dec for the one backfill command, because the old cases were made with Stage 4 off; the app runs with G and E |
| How "the app reports GE" was checked | No endpoint returns the Stage 4 switch (`/api/runtime` and `/api/meta` do not). It was checked inside the running app container by importing `washeej.s4`: G and E on, M and X off. The engine's behaviour with G and E on is shown by the gate check (46 of 46 pass) |
| `eval/guarded_run.py` (Stage 2 frozen file) | Edited with the user's approval ("Yes, edit it", 17 Dec): the start snapshot is taken before the child starts, so a short child no longer reports placeholder minima. The first change to a Stage 2 frozen file since tag `stage2-final`, which keeps the frozen version |
| Seed test | `test_s2_harness` now also allows the Stage 4 held-out seeds (72020 to 72026) instead of editing the hash-frozen seed list |
| Environment | Before the final suite the Python packages were reinstalled (a disk cleanup had deleted the shared package folder by mistake). Libraries in the Stage 2 and Stage 4 freeze records are pinned to the same versions; web and test libraries are newer (fastapi 0.168.1, pytest 9.2.0). One new warning (Starlette's test client prefers `httpx2`); no test affected |

## 7. Limits

- Synthetic data only; nothing here measures real banking work, accuracy or value.
- **Not checked:**
  - Relationship-wide scope: the synthetic data has no such case, so its label is checked only through the catalogue.
  - The case view in the classic layout and in engine-only mode.
  - A refusal shown on screen through the case panel.
  - A new case created by the app on the upgraded Docker volume with G and E on. Writing a recommendation when a case
    is created was tested on the PostgreSQL test server, not there.
- **The no-contact scan** covers `washeej/` (the plan's scope), not `web/` or the operating system. It misses an aliased
  `import os as o; o.system(...)`. The local model does receive pseudonymous case data by design, on the approved host.
- **Known gap from 0006 to 0007:** a close request left waiting under 0006 has no outcome, so after 0007 it can only be
  refused. No database here holds one.
- **Outcome counts** are recorded outcomes only, never revenue or retention.

## 8. Open items for the user

- **PB-DET-01 title (done 17 Dec, approved by the user):** it said "(relationship-wide)" but the engine also gives it
  for several-product changes. It now reads "RM relationship review"; the scope shows beside it. The Arabic is
  unchanged. Recommendation records saved before keep the old title (history is add-only).
- **`baseline_calendar_check` fails** for ALM-00013 and ALM-00024 (investigated 17 Dec, after this report was first
  written). It is the known card-sales `KeyError` (report 18 §11, item 6). `team/tools.py` reads a `card_sales` column
  that the monthly table does not have; the fix (F1) builds it from POS and e-commerce, but only under the Phase 8
  switch, which stays off (D2). On `team_v1` to 2 Jan 2026 it hits all 3 card-sales alerts of 46 (ALM-00013, ALM-00024,
  ALM-00027) and no other. With the Phase 8 switch on (all of F1 to F6, with G and E), the check runs and gives evidence
  against a seasonal cause on all three, plus a last-year comparison on ALM-00027. Verdict, confidence, scope and gate
  result stay the same on all three. **Decided by the user on 17 Dec: leave it off** (D2 stands; F1 stays behind the Phase 8 switch).
- **The `httpx2` deprecation warning:** fixed 17 Dec, approved by the user: `httpx2` installed for the test client; 258 related tests pass with no warning (roadmap).
- **Nothing is pushed.** Branch `post-hackathon` is local; `main` and `WASHEEJ_PLATFORM` are untouched.

## 9. Sources

- Plan: `docs/program/19_Stage5_Plan.md`. Record: `docs/program/01_Roadmap.md` (Stage 5 entries).
- Tests: `tests/test_s5_refusals.py`, `test_s5_recommendations.py`, `test_s5_approvals.py`, `test_s5_resolutions.py`,
  `test_s5_scope.py`, `test_s5_no_contact.py`.
- Logs (`data/processed/analysis_results/`): `s5b_datasets.json`, `s5d_suite.log`, `s5d_pg_all.log`, `s5f_related.log`,
  `s5f_pg.log`, `s5g_suite.log`, `s5g_pg_all.log`.
- Migrations: `washeej/ops/migrations/versions/0005_recommendation_records.py`, `0006_approvals.py`, `0007_resolutions.py`.

# Phase E results: local AI where it pays

**Data:** SYNTHETIC. All model runs used qwen3:8b on this machine (Ollama on 127.0.0.1, weights fingerprint `500a1f067a9f`). Nothing ran in the cloud.

## E1. Runtime evidence of what runs where (adopted)

- **`washeej/runtime.py`.** An optional guard: start the server with `WASHEEJ_OFFLINE=1` and it blocks and counts every connection to a host that is neither this machine nor an internal host the bank approved.
- **`/api/runtime` and the "Where this runs" page** show:
  - the model and its weights fingerprint, read from the local server;
  - the address it runs at;
  - what is and is not sent to the model;
  - the blocked-connection count.
- **Tests:** `tests/test_runtime.py`, 8 tests.
- **Limit:** the guard covers this Python process only. It does not audit the operating system, the Ollama program or package installs, and the page says so.

## E2. Hybrid Arabic note reader (built, measured, NOT adopted as the default)

**How it works:** the rules read every note. The local model is asked only when the rules read a risk (an exit or an offer), a mention of another bank, or found no cue at all. Only that note's text is sent. If the model fails, the rules' reading stands.

**On the 48 validation phrases** (the rules were tuned on these, so their score is flattering):

| Reader | Intent correct |
|---|---:|
| Rules | **0.958** |
| qwen3:8b alone | 0.771 |
| Hybrid (risk or no cue) | 0.854 |
| Hybrid (risk only) | 0.896 |

**On 165 look-alike notes** (written by the team, so this shows behaviour, not accuracy):

| Reader | Move notes found (36) | Benign notes read as a move (129) |
|---|---:|---:|
| Rules | 33% | 0% |
| Hybrid (risk or no cue) | **69%** | 6.2% |

The model misread "he denied it" notes (4) and "uses another bank only for financing" notes (3).

**In the detection pipeline (dev data, warning tier, against the Phase D rules):**

| | Rules (fixed) | Hybrid |
|---|---:|---:|
| Declining caught by onset | 42.5% | **48.8%** |
| Caught by +3 months | 56.2% | 62.5% |
| Healthy customers flagged | **3.8%** | 7.6% |
| Precision at 8% declining | **43.7%** | 35.6% |

**Decision: not adopted as the default.**
- It finds more real moves, but doubles the false warnings, and precision falls.
- Under the Phase E rules it also fails on the 48 phrases.
- It is available with `WASHEEJ_ARABIC_READER=hybrid` for a bank that values recall over false alarms.
- **Next step:** give the model a few denial and benign-mention examples, then measure again on notes written by people other than the team (E3).

**Cost:** reading 1,240 distinct dev notes took 10 minutes (906 model calls, 0 failures). Each distinct note is read once and cached.

## E3. Independent Arabic labels (not done)

- **The problem:** every Arabic set so far was written by the team that wrote the rules.
- **The fix:** the blind-review pack from Phase C, plus labels from people outside the team.
- **This is the single most useful thing a teammate can do** for the AI claim.

## E4. Report-writing prompt v2

**What changed:** the model no longer sees the pseudonymous customer ID, and two citation rules are added: never cite the case itself, and never quote numbers from the case brief. The evidence gate is untouched.

**Comparison** (18 cases each; same cases for both prompts):

| | Fresh dataset (`team_v2_h3002`) v1 → v2 | Dev dataset v1 → v2 |
|---|---:|---:|
| Passed the gate | 72% → **83%** | 67% → 61% |
| Arabic drafts passed | 2/3 → **3/3** | 2/3 → **3/3** |
| Drafts quoting ID digits or citing "alert" | 3 → **0** | 2 → **0** |
| States what is unknown | 11% → **39%** | 11% → **28%** |
| Cites evidence against the conclusion | 39% → 44% | 22% → 17% |

- **Pooled over 36 cases:** 69% → 72% passed, which is too close to call.
- **What remains in v2:** single numbers that are not in the cited evidence (for example 36, 65, 91). The gate blocks all of them, and the fixed template replaces the draft.
- **Default:** v2 **is now the default**, switched after the Phase D fresh check so the frozen code was not touched during it. Reasons:
  - it removes one whole failure class;
  - every Arabic draft passed the gate;
  - it sends the model less (no customer ID);
  - it is not worse overall.

  It is **not** a claim of better accuracy.

## E5. Network-off demo (passed)

- **Command:** `python -m eval.offline_demo`. Result: `offline_demo_result.json`.
- **Under the guard, these all ran:** replay, open a high-priority case, build its report, the local model rewording it (passed the gate, 27 s), and the hybrid reader on 3 notes.
- **20 connections were checked.** The only one blocked was the deliberate test connection to `example.com`. Nothing else tried to leave.
- **Not covered:** PDF printing, a separate browser process with its own offline flags (`tests/test_case_report.py`).

## What changes in the data-protection description

- **Default** (template report, rule-based Arabic reader): nothing changes. No note text reaches any model.
- **Local model asked to reword a case:** pseudonymised aggregates and evidence sentences reach the model. With prompt v2, the customer ID no longer does.
- **Hybrid reader switched on:** **one Arabic note's text at a time reaches the local model.** Real RM notes can contain names. A bank would need to decide whether that is acceptable, even on its own hardware.
- **Still true:** no claim of legal compliance.

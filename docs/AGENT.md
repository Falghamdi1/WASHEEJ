# Investigation agent (Phase 4, 17 Nov 2026)

Code: `washeej/agent.py`, CLI `washeej/investigate.py`, live check `eval/agent_smoke.py`. Tests: `tests/test_agent.py` (scripted mock client, no network). 66 tests pass.

## Design
**One LLM agent** (decision [D]). The master prompt's specialist roles are implemented as components, not separate LLMs:

| Responsibility | Implemented by |
|---|---|
| Lead orchestrator | `agent.investigate()`: runs tools, diagnosis, agent, gate, fallback |
| Detection and analytics | `baselines.py`, `detect.py` (deterministic) |
| Seasonal and sector analysis | `baseline_calendar_check`, `sector_compare` tools; seasonal verdicts close without an LLM call |
| Relationship investigation | the LLM: reads evidence through tools, weighs hypotheses, writes the explanation |
| Recommendation | fixed playbook; the LLM picks among the IDs allowed for the verdict |
| Evidence validation | `gate.py` (deterministic) |

A second LLM agent would add cost and agent-to-agent failure modes. Nothing measured so far shows it would improve accuracy; the verdict is decided deterministically either way.

**What the LLM can and cannot do**
- It can call the 7 evidence tools in any order. They return the cached deterministic evidence, so every evidence ID the model sees exists for the gate.
- It submits through a `submit_report` tool with a JSON schema: verdict, headline, statements (fact / assumption / unknown + evidence IDs), action ID, next step.
- It may keep the deterministic verdict or abstain (INCONCLUSIVE). The schema allows only those two, and the gate rejects any other verdict.
- It cannot introduce numbers or dates: the gate checks each one against the cited evidence values.
- It receives only pseudonymous customer IDs, sector, size band and aggregated evidence values. It never sees account, transaction or counterparty IDs (tested).

**Control flow**
1. Run the evidence tools, then the deterministic diagnosis.
2. If the verdict is seasonal, write a template report; no LLM call.
3. Otherwise the LLM investigates, up to 10 turns, and submits a report.
4. The gate checks it. On failure the model gets the gate's findings once and resubmits. A second failure downgrades the report to INCONCLUSIVE and logs the failures.
5. Any API error (no key, model not found, timeout, malformed output, no submission) falls back to the template report. The error is recorded on the investigation.

## Configuration
| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODE` | `template` | `template` = deterministic, offline (demo default); `anthropic` = LLM agent |
| `WASHEEJ_MODEL` | `claude-opus-5-5` | Model ID. The installed SDK (anthropic 2.9.0) lists `claude-opus-5-5` and `claude-fable-5-2`. Availability on your API key has **not** been verified; an unavailable model falls back to template mode |
| `ANTHROPIC_API_KEY` | — | Not set in this environment |

The system prompt is cached (`cache_control: ephemeral`).

## Verified vs not verified
- **Verified with a scripted mock client:**
  - a faithful report passes;
  - a fabricated number is rejected, fed back, and fixed on the second attempt;
  - a persistent fabricator is downgraded;
  - escalating to a different verdict is blocked;
  - abstaining is allowed;
  - an API error or a missing submission falls back to template;
  - template mode makes no API call;
  - no identifiers are sent.
- **Not verified:** real model behaviour, gate pass rate with a real model, latency and cost. To check them, run:
  ```bash
  python -m eval.agent_smoke dev --n 10
  ```

## Try it
```bash
python -m washeej.investigate dev                     # list corroborated alerts
python -m washeej.investigate dev AL-00021            # template report
LLM_MODE=anthropic python -m washeej.investigate dev AL-00021
```

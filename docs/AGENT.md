# Investigation agent (Phase 4; rebuilt 17 Nov 2026 for local open-weight models)

Code: `washeej/agent.py`, `washeej/llm/backends.py`, CLI `washeej/investigate.py`, model evaluation `eval/llm_eval.py`. Tests: `tests/test_agent.py` (scripted mock backend, no network). Model selection and results: `docs/LOCAL_MODELS.md`.

> The first Phase 4 build used the Anthropic API. On 17 Nov 2026 it was replaced: WASHEEJ uses only locally executed open-weight models. No cloud model API, API key or SDK remains; the test suite passes with the `anthropic` package uninstalled.

## Design
**One LLM agent with bounded roles.** The master prompt's specialist responsibilities are components, not extra LLMs:

| Responsibility | Implemented by |
|---|---|
| Orchestration | `agent.investigate()`: evidence tools, diagnosis, model, gate, fallback |
| Detection and analytics | `baselines.py`, `detect.py` (deterministic) |
| Seasonal and sector analysis | `baseline_calendar_check`, `sector_compare`; seasonal verdicts close without a model call |
| Relationship investigation | the local model: picks evidence to read, writes the explanation |
| Recommendation | fixed playbook; the action follows from verdict and scope in code |
| Evidence validation | `gate.py` (deterministic) |

**Two bounded steps, chosen for small models:**
1. **Tool selection.** Native tool calls over the seven evidence tools; the tools return the cached deterministic evidence. Output is capped at 512 tokens. If the model calls no tool, it receives all evidence and the fallback is recorded.
2. **Report.** JSON constrained to a schema by the runtime's grammar decoding, capped at 1,500 tokens. The fields are verdict, headline, 3 to 7 statements (fact / assumption / unknown, each with evidence IDs) and a next step.

**What the model can and cannot do**
- Keep the deterministic verdict, or **abstain to INCONCLUSIVE**. The schema enum allows only these two, and the gate rejects anything else. Abstaining also switches the playbook action to PB-INC-01. The weekly queue still ranks on the deterministic diagnosis.
- It cannot choose the playbook action, change confidence, or introduce numbers or dates that are not in the evidence it cites; the gate checks these.
- It sees pseudonymous customer IDs, sector, size band and aggregated evidence values only.

**Control flow:** evidence, then diagnosis, then (unless the verdict is seasonal) tool selection and the report, then the gate. On a gate failure the model gets one re-ask with the failures; a second failure downgrades the report to INCONCLUSIVE. Any backend error (server down, model missing, refused endpoint, invalid output) falls back to the deterministic template report and records the error.

## Local backends (`washeej/llm/backends.py`)
- **`OllamaBackend`:** the native `/api/chat` endpoint with tools, JSON-schema `format` and the `think` switch. For `qwen3:*` it uses the `/no_think` soft switch, because `think=false` is ignored when tools are passed.
- **`OpenAICompatBackend`:** an OpenAI-compatible endpoint served locally by llama.cpp `llama-server`, vLLM or SGLang.
- **Rails, enforced in code and tested:**
  - Loopback hosts only, unless a host is listed in `WASHEEJ_LLM_ALLOWED_HOSTS` (an internal server).
  - Ollama `:cloud` / `-cloud` model tags are refused.
  - No API key is read or sent.
  - HTTP(S) proxy settings are ignored, so evidence is never routed through a proxy.
  - Standard-library HTTP only.

## Configuration
| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODE` | `template` | `template` (deterministic, offline) or `local` |
| `WASHEEJ_LLM_BACKEND` | `ollama` | `ollama` or `openai_compat` |
| `WASHEEJ_LLM_MODEL` | `qwen3:8b` | selected by `eval/llm_eval.py` |
| `WASHEEJ_LLM_URL` | `http://127.0.0.1:11434` | inference server |
| `WASHEEJ_LLM_NUM_CTX` | `8192` | context window |
| `WASHEEJ_LLM_THINK` | `0` | thinking mode (not viable on 8 GB within 60 s) |

## Verified
- **Mock-backend tests:**
  - tool selection and fallback;
  - gate re-ask, then fix;
  - invalid JSON leading to a downgrade;
  - no escalation;
  - abstention allowed;
  - Arabic digits and claims checked;
  - non-local endpoints and cloud tags refused;
  - unreachable server falling back to the template;
  - template mode making no model call.
- **Real model:** qwen3:8b passed the gate on 18 of 18 frozen cases, with at most one re-ask (`docs/LOCAL_MODELS.md`). In Phase 7 it ran live in the offline end-to-end runs: 4 of 4 dev cases and 5 of 6 holdout cases passed; the sixth was correctly downgraded to INCONCLUSIVE (`docs/VALIDATION.md`).

## Try it
```bash
python -m washeej.investigate dev                         # list corroborated alerts
python -m washeej.investigate dev AL-00021                # template report
LLM_MODE=local python -m washeej.investigate dev AL-00021 --lang ar
```

# Local open-weight models for the WASHEEJ investigation agent

Status: 17 Nov 2026. **All runtime LLM reasoning runs on a locally executed open-weight model. WASHEEJ has no proprietary or cloud model dependency.** The `anthropic` SDK was removed from `pyproject.toml` and uninstalled from the dev environment, and the full test suite passes without it.

## 1. What changed from the earlier Phase 4
| Before | Now |
|---|---|
| `washeej/agent.py` called the Anthropic API (`anthropic.Anthropic`, model `claude-opus-5-5`) | `washeej/llm/backends.py`: `OllamaBackend` (native `/api/chat`) and `OpenAICompatBackend` (llama.cpp `llama-server`, vLLM, SGLang served **locally**). Standard-library HTTP only; no API key is read or sent |
| `LLM_MODE=anthropic`, `ANTHROPIC_API_KEY` | `LLM_MODE=local`; `WASHEEJ_LLM_BACKEND`, `WASHEEJ_LLM_URL`, `WASHEEJ_LLM_MODEL`, `WASHEEJ_LLM_NUM_CTX`, `WASHEEJ_LLM_THINK` |
| Free multi-turn tool loop | Two bounded steps suited to small models: (1) tool selection by native tool calls, (2) report as JSON constrained to a schema by the runtime's grammar decoding |
| Model picked the playbook action | Action follows deterministically from verdict and scope. A small model paired a verdict with the wrong action in testing |

**Kept unchanged:**
- deterministic evidence, diagnosis and verdict;
- the model may only keep the verdict or abstain to INCONCLUSIVE;
- the evidence gate, with one re-ask, then downgrade;
- template mode as default and fallback;
- seasonal verdicts skip the LLM;
- only pseudonymous IDs and aggregated evidence values reach the model.

**Enforced in code and tested:**
- The endpoint host must be loopback, or listed in `WASHEEJ_LLM_ALLOWED_HOSTS` (an approved internal inference server).
- Ollama `:cloud` / `-cloud` model tags are refused, because they run inference remotely.
- If the inference server is unreachable or the model is missing, the agent falls back to the deterministic template report.

**Arabic support in the gate:** it normalises Arabic-Indic digits and Arabic decimal and thousands separators before checking numbers. It catches numbers glued to Arabic letters (e.g. «و12»), and it blocks Arabic forbidden claims (منافس، احتمال، سيغادر…).

## 2. Development hardware (measured)
| Item | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 3070 **Laptop** GPU, 8,192 MiB (nvidia-smi; the brief says 3070 Ti, same 8 GB budget), driver 595.97 |
| CPU / RAM | Intel i7-12700H / 15.7 GB |
| Disk | C: 16 GB free after model downloads (95%+ used). **Disk is the binding constraint on how many models can be compared** |
| Runtime | Ollama 0.40.16, server bound to 127.0.0.1:11434, `OLLAMA_NO_CLOUD=1` set as a user environment variable |

## 3. Candidate shortlist, licences and memory
Licence facts are from the official model cards and the LICENSE text Ollama ships inside each package. **Open weights are not fully open source:** none of these releases the full training data, so they are "open-weight" models under permissive licences.

| Model (Ollama tag) | Exact release | Licence | Commercial use / redistribution | Params | Q4_K_M weights | KV cache at 8k ctx (f16, est.) | Thinking | Tools | Arabic | Tested |
|---|---|---|---|---|---|---|---|---|---|---|
| `qwen3:4b` | Qwen3-4B **2507 thinking** release (Ollama reports thinking-only, 256K ctx) | Apache-2.0 | Yes / yes, keep licence and NOTICE | 4.0B | 2.5 GB | ~1.15 GB | **always on** | yes | multilingual (100+ languages; Arabic not named) | yes |
| `qwen3:8b` | Qwen3-8B (May 2025, hybrid think) | Apache-2.0 | Yes / yes | 8.2B | 5.2 GB | ~1.15 GB | on/off | yes | multilingual (Arabic not named) | yes |
| `qwen3.5:4b` | Qwen3.5-4B (Feb 2026), hybrid Gated DeltaNet + attention, includes a 334M vision encoder | Apache-2.0 | Yes / yes | 4.2B (+0.33B vision) | 3.3 GB | small (1 in 4 layers is full attention) | on/off | yes | 201 languages (Arabic not named) | yes |
| `phi4-mini` | Phi-4-mini-instruct (Feb 2025) | MIT | Yes / yes, keep notice | 3.8B | 2.5 GB | ~1.0 GB | no | yes (card warns it may hallucinate function names) | **Arabic explicitly listed** | yes |
| `qwen3.5:9b` | Qwen3.5-9B | Apache-2.0 | Yes / yes | 9B | 6.6 GB | small | on/off | yes | 201 languages | not downloaded: 6.6 GB weights leave little headroom on 8 GB with a display attached |
| `ministral-3:8b` | Mistral Ministral 3 8B | Apache-2.0 | Yes / yes | 8B | 6.0 GB | — | — | yes | — | not downloaded (disk) |
| `mistral:7b` | Mistral 7B Instruct v0.3 (2024) | Apache-2.0 | Yes / yes | 7.2B | 4.4 GB | ~1.0 GB | no | yes (older) | weak | not downloaded (disk; superseded by Ministral 3) |
| `gemma4:e4b` | Gemma 4 E4B (Apr 2026) | Apache-2.0 (Gemma 4 dropped Google's custom terms) | Yes / yes | ~4B effective | 6.6–9.5 GB package (audio + vision) | — | yes | yes | 35+ languages | not downloaded (package size) |
| `granite4:3b` | IBM Granite 4 micro | Apache-2.0 | Yes / yes | 3B | 2.1 GB | — | no | yes | multilingual | not downloaded |

Vendor tool-calling benchmarks (BFCL, TAU2) are vendor-reported and were **not** used for selection.

## 4. Inference runtime recommendation
| Runtime | Licence | Role in WASHEEJ | Notes |
|---|---|---|---|
| **Ollama** | MIT | **Development and demo** (chosen) | Built on llama.cpp. One-command model management, native tool calls, JSON-schema constrained output (`format`), `think` switch, `/api/ps` for VRAM. Binds to 127.0.0.1 by default. Needs internet only to pull weights; GGUF files can be side-loaded offline. Set `OLLAMA_NO_CLOUD=1`, and disable the desktop app's update checks for air-gapped use |
| **llama.cpp `llama-server`** | MIT | Lean production option on CPU or small GPU | Single binary, OpenAI-compatible API, GBNF / JSON-schema grammars. Supported via `OpenAICompatBackend` |
| **vLLM / SGLang** | Apache-2.0 | Production on a bank GPU server | Higher throughput, same OpenAI-compatible adapter. Not suited to an 8 GB laptop |

## 5. Data flow (local-first)
```
bank data (inside environment) -> validation -> detection -> evidence tools -> diagnosis      [Python/DuckDB, no network]
                                                                   | aggregated evidence + pseudonymous IDs
                                                                   v
                               local inference server (Ollama / llama-server) on loopback or approved internal host
                                                                   | draft report JSON
                                                                   v
                                                  evidence gate -> RM workspace -> human decision
```
Nothing leaves the machine at runtime. The only internet use is a one-time `ollama pull` (weights) and `pip install` (packages) at installation.

## 6. WASHEEJ-specific evaluation method
- **Cases:** `eval/cases/llm_cases_v1.json` holds 18 frozen SYNTHETIC cases, byte-identical for every model:
  - 12 corroborated dev-set alerts across contraction, gradual, abrupt and partial migration, product decline, ambiguous and normal customers;
  - 3 hand fixtures: contraction, deterioration, mixed or insufficient evidence;
  - 3 Arabic-output variants.
- **Labels:** `key_tools` are derived from the deterministic evidence. Hidden scenario labels are stored for reference only and are never shown to a model.
- **Harness:** `eval/llm_eval.py` runs the production agent code (`local_investigate`) against the local server. Settings: temperature 0, seed 7, num_ctx 8192, same prompts for every model.
- **Measures:**
  - JSON validity;
  - gate pass on the first try and after one re-ask;
  - downgrades;
  - ungrounded numbers or dates;
  - forbidden claims;
  - key-tool recall;
  - selected-tool yield;
  - invented tool names;
  - cases with no tool call;
  - abstentions;
  - citing counter-evidence;
  - stating unknowns;
  - Arabic share and Arabic gate pass;
  - median seconds per case;
  - tokens/s;
  - peak GPU memory;
  - weights on GPU vs total.
- **Selection rule, fixed before running:**
  1. Hard requirements: weights fully on GPU at num_ctx 8192, schema-valid ≥ 90%, final gate pass ≥ 90%, median ≤ 60 s per case.
  2. Then rank by final gate pass, then first-try gate pass, then key-tool recall, then counter-evidence rate, then speed.

## 7. Results: 18 SYNTHETIC cases, num_ctx 8192, temperature 0
Raw per-case results: `data/processed/analysis_results/local_llm_eval/*.json`; run log `run_log2.txt`.

| | **qwen3:8b** (no think) | qwen3.5:4b (no think) | phi4-mini | qwen3:4b (2507, thinking only) |
|---|---|---|---|---|
| Cases run | 18 | 18 | 18 | 2 of 6 (stopped) |
| Schema-valid JSON, first try | 100% | 100% | 100% | **0%** (reasoning used up the token budget) |
| Gate pass, first try | **94.4%** | 66.7% | 33.3% | 0% |
| Gate pass after one re-ask | **100%** | 83.3% | 55.6% | 0% |
| Downgraded to INCONCLUSIVE | **0** | 3 | 8 | 2 |
| Ungrounded numbers/dates (first try) | **0** | 2 | 36 | n/a |
| Forbidden claims (first try) | 1 | 5 | 7 | n/a |
| Called evidence tools | 18/18 | 18/18 | **0/18** (never used tools) | 1/2 |
| Key-tool recall | 1.00 | 1.00 | 0.00 | n/a |
| Share of selected tools that returned evidence | 0.70 | 0.69 | n/a | n/a |
| Report cites evidence against its own verdict | 50% | 50% | 44% | n/a |
| Arabic reports passing the gate | **3/3** | 2/3 | 0/3 | n/a |
| Arabic letter share in Arabic reports | 99.8% | 98.0% | n/a | n/a |
| Median seconds per case (2 or 3 model calls) | 16.6 | 22.8 | 14.2 | 170 to 190 |
| Output tokens/s | 38.8 | 24.3 | 89.3 | ~90 |
| Weights on GPU / total | 5,908 / 5,908 MiB | 3,209 / 3,209 MiB | 3,553 / 3,553 MiB | 3,698 / 3,698 MiB |
| Peak GPU memory (whole card, incl. display) | 6,425 MiB | 4,276 MiB | 3,894 MiB | ~3,900 MiB |

**Hard requirements:**
- Weights fully on GPU.
- Schema-valid ≥ 90%.
- Final gate pass ≥ 90%.
- Median ≤ 60 s.

**Only qwen3:8b passes all four.** qwen3.5:4b fails on gate pass (83%), phi4-mini on gate pass and tool use, and qwen3:4b-thinking on JSON validity and latency.

**Selected: `qwen3:8b` (Qwen3-8B, Apache-2.0, Q4_K_M) in non-thinking mode, on Ollama, num_ctx 8192.** It is the default in `backend_from_env()`.

**Later (27 Nov 2026):** on 49 synthetic v3 cases `qwen3:8b` passed 86%, below this bar. Two fixes were tried and neither was adopted (an extra evidence value, reverted; a prompt rule, removed); the gate is unchanged and the problem is open. See `deliverables/data_intelligence/12_Agent_Evaluation.md` §6.5, §6.8 and §6.9.

### Failure cases worth knowing
- **qwen3:8b:** one Arabic report used «منافس» (competitor) in its next-step text. The gate blocked it and the model fixed it on the re-ask.
- **qwen3.5:4b:**
  - It said "competitor" (EN and AR) in 4 cases.
  - It invented a number twice ("4", "5992").
  - It downgraded 3 reports.
  - Its Ollama package carries a 334M-parameter vision encoder that WASHEEJ does not need.
- **phi4-mini:**
  - It never issued a tool call through Ollama's tool interface, so the agent fell back to giving it all evidence.
  - Its headlines restated the alert window dates. The gate at the time accepted only dates found in evidence, so it blocked them; that was a gate false positive, and the alert's own dates are now accepted (`tests/test_diagnosis_gate.py::test_gate_accepts_alert_window_dates`). phi4-mini's scores above were measured before that fix, so its first-try pass rate is understated. Its 36 ungrounded numbers and 0/3 Arabic pass rate are not affected.
- **qwen3:4b:**
  - Ollama's `qwen3:4b` tag is the 2507 thinking release. It cannot turn thinking off: `think=false` and `/no_think` are both ignored, and it writes about 2,700 reasoning tokens even for tool selection.
  - In thinking mode it took 3 minutes per case and ran out of the 4,096-token budget before finishing the JSON.
  - The thinking runs for qwen3:8b and qwen3.5:4b were stopped for the same latency reason before they produced results. **Thinking mode is not viable on this hardware within a 60 s budget.**
- **All models:** fewer than 6% of reports add an "unknown" statement of their own. The UI shows the deterministic missing-evidence list separately, so this does not hide uncertainty from the RM.
- **Tool selection:** both Qwen models ask for nearly every tool (70% of selected tools return evidence). "Select appropriate tools" is satisfied only in the weak sense: nothing important is missed, but there is little discrimination. Because evidence is computed deterministically anyway, this costs prompt tokens, not correctness.

### What this does and does not show
- These are 18 SYNTHETIC cases with one prompt version and a single run per model at temperature 0 and a fixed seed. There are no confidence intervals: 1 case is 5.6 percentage points.
- The gate, not the model, checks that every number and date is traceable to cited evidence (with the limits listed in docs/VALIDATION.md). The model choice affects how often a report survives the gate, the wording quality, and Arabic support.
- Qwen3-8B's Arabic is not named in its model card; it was measured here on 3 cases only.
- **Not tested** because of disk space: Ministral 3 8B, Granite 4, Gemma 4 E4B, Qwen3.5-9B, and the non-thinking `qwen3:4b-instruct-2507` tag. These are the next candidates if more disk becomes available.

## 8. Known limitations and trade-offs
- **Memory headroom:** an 8B model at 4-bit uses about 6.4 GB of 8 GB with the display attached. Raising num_ctx much above 8192 risks spilling to CPU and becoming several times slower. The measured tool-selection prompt is 773 tokens; the report prompt adds the evidence JSON and every case fitted within 8192 (no truncation errors in 54 runs).
- **Latency:** about 17 s per investigation means the agent runs ahead of time for the weekly queue, not live while the RM waits. The template report is instant and always available.
- **A laptop demo is not a banking deployment.** Production still needs the bank's model-approval, security, infrastructure and governance review, an approved internal inference server (`WASHEEJ_LLM_ALLOWED_HOSTS`), and its own evaluation on real data.
- **Licences:** Apache-2.0 and MIT allow commercial use and redistribution, provided the licence and notices are kept. The weights are open; the training data is not.

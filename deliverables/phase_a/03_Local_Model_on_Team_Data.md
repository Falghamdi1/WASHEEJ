# Phase A: qwen3:8b on the team dataset

**Data:** SYNTHETIC.
- **Cases:** `eval/cases/llm_cases_team_v1.json`. 18 cases picked by rule from `team_gen_holdout2`: 15 in English and 3 with Arabic output.
- **Model:** qwen3:8b, run locally through Ollama on 127.0.0.1. Temperature 0, seed 7, context 8,192 tokens.
- **Reproduce:**
  - `python -m eval.build_team_llm_cases`
  - `python -m eval.llm_eval qwen3:8b --cases-file eval/cases/llm_cases_team_v1.json`

**Why this was needed:** the earlier model evaluation used the old weekly ledger. The product now runs on monthly team-format data, which had never been tested with the model.

## Results

| Measure | Old weekly data (Nov 17) | **Team data (this run)** |
|---|---:|---:|
| Valid JSON on first try | 100% | 100% |
| Passed the evidence gate | 100% (94% on first try) | **78%** (14 of 18) |
| Reports replaced by the template | 0 | **4** |
| Arabic reports passing the gate | 100% | **33%** (1 of 3) |
| Reports citing evidence that points the other way | 50% | 22% |
| Reports stating what is unknown | 6% | 0% |
| Recall of the key evidence checks | 100% | 84% |
| Share of selected checks that returned evidence | 70% | 55% |
| Median seconds per case | 16.6 | 17.9 |
| GPU memory peak | 6.4 GB | 6.3 GB, weights fully on GPU |

## What failed, and what that means

- **The gate did its job:** no unsupported figure reached the RM. The 4 failing drafts were blocked, and WASHEEJ fell back to the template report. The template reports pass the gate 100% of the time.
- **Two English drafts quoted numbers that are not in the cited evidence** (89 and 96).
- **Both failing Arabic drafts:**
  - wrote the digits of the customer ID (for example 97064) as if they were a figure;
  - cited the alert itself as evidence;
  - one also reversed the direction of a 4.7% change. That is a real mistake, and the gate caught it.
- **Choosing which checks to run is formulaic.** The model picks almost the same 7 checks for every case, and in practice all the evidence has already been gathered beforehand.

## Conclusion

On team data, the local model's role today is **wording**, not analysis.
- The rule-based report is complete and always passes the gate.
- The model's version is shorter and fails the gate in about 1 case in 5, or 2 in 3 for Arabic.

So, for the hackathon:
- **Keep the template as the default.**
- **Present the local model as optional:** a wording layer that runs on this machine and can never get an unsupported number past the gate. The 4 blocked drafts are evidence for the gate. Show them; don't hide them.
- **Spend AI effort where Phase A shows value:** reading Arabic RM notes (Phase E). Removing that evidence cut warnings by onset from 49% to 34% in the ablation, and the model already beat the rules on blind Arabic phrases in Stage 2 (0.77 against 0.69, on 48 phrases).
- **Possible prompt fixes, not applied here:**
  - never write identifier digits;
  - cite evidence IDs only;
  - add one Arabic example.

  Changing prompts after seeing these 18 cases would need a fresh case set to measure the effect fairly.

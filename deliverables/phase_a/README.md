# Phase A: proof harness (SYNTHETIC DATA)

| File | Contents |
|---|---|
| `00_Protocol.md` | Definitions fixed before scoring, frozen at commit `da803da` |
| `01_Benchmark_Results.md` | WASHEEJ against the simple rules an RM already has, over 10 new seeds: confidence intervals, precision when declining customers are rare, Precision@K, ablation |
| `02_Sovereignty.md` | What runs locally, the automated no-outside-connections test, and how to demonstrate it |
| `03_Local_Model_on_Team_Data.md` | qwen3:8b re-evaluated on the monthly team data |

**Code:**
- `eval/benchmark.py`
- `eval/build_team_llm_cases.py`
- `eval/llm_eval.py`, which gains `--cases-file`
- `tests/test_benchmark.py`
- `tests/test_no_egress.py`

**Results:**
- `data/processed/analysis_results/phase_a/`
- `data/processed/analysis_results/local_llm_eval/qwen3_8b_team_v1.json`

No detection, diagnosis, concern or generator code was changed in Phase A.

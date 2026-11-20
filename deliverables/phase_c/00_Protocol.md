# Phase C: protocol (written and committed before the holdout was generated)

**Data:** SYNTHETIC. Nothing here measures real banking accuracy.

## What Phase C tests

The Phase A benchmark showed 0 false warnings out of 680 healthy customers. But the v1 generator was unrealistically calm, so that number was flattering. Phase C builds a harder generator (v2) and runs the **unchanged** WASHEEJ on it.

**No WASHEEJ rule, threshold or weight is changed in Phase C.** Fixes come later (Phase D), tuned on development data and checked on this holdout.

## Frozen code (SHA-256, line endings normalised)

| Part | Hash |
|---|---|
| Detection, diagnosis, evidence tools, gate, concern layer, agent, report, workflow, playbook, schemas (20 files) | `32e03b7ac926e52bc40ebf99fe2bc8a2bd29a571f378c377b4b204e606b396c3` |
| `washeej/sim/team_generator_v2.py` | `d11f1e1833781cc88ee0ea94610c9788c9cbaebfefd7b329b805f7ad159fd01f` |
| `eval/benchmark.py` | `d6e2aa30e0856730156617ccdd7ccfdacf8b5cae8d814ca80e2c970a0c290a7c` |
| `eval/benchmark_v2.py` | `9101324817da8643981dbb9d13708da6171d3baccb79f265ef9cc502a8124d88` |
| `washeej/sim/team_generator.py` (v1, unchanged) | `0c71897f74f44b791c6cfad129a5eb91dd043538b6135d67d5e9ed64ccb8efbd` |

The hash of the 20 detection-side files is rechecked after the holdout run. It must be identical.

## Datasets

| Name | Seed | Customers | Declining | Noise regime | Role |
|---|---:|---:|---:|---|---|
| `team_v2_dev` | 2001 | 1,000 | 8% | moderate | development; already looked at |
| `team_v2_dev_high` | 2002 | 1,000 | 8% | high | development; already looked at |
| `team_v2_h3001` | 3001 | 1,000 | 8% | moderate | **holdout, scored once** |
| `team_v2_h3002` | 3002 | 1,000 | 8% | moderate | **holdout, scored once** |
| `team_v2_h3003` | 3003 | 1,000 | 8% | moderate | **holdout, scored once** |
| `team_v2_h3004` | 3004 | 1,000 | 8% | high | **holdout, scored once** |

The 8% rate is an assumption taken from the Berka base rate. It is not an STC Bank figure.

Generate with `python -m washeej.sim.team_generator_v2 <name> --seed <seed> [--noise high]`.
Score once with `python -m eval.benchmark_v2 run --datasets team_v2_h3001 team_v2_h3002 team_v2_h3003 team_v2_h3004 --tag holdout3`.

## Scoring (the Phase A definitions, with v2 groups)

- **Declining:** S01 to S08, S15, S16, in three strengths. **Not declining:** S10 to S13, S11 and look-alikes L01 to L11. **Reported apart:** S09 distress and S14 recovery.
- **Caught by onset:** the first flag from 6 months before onset up to the onset month. **+3 months** extends the window.
- **False alarm:** a non-declining customer flagged at any time in 24 months.
- **Precision:** measured at the dataset's own 8% declining share, not re-weighted.
- **Systems:** WASHEEJ warning, WASHEEJ any RM case, the RM rules, and the detector-only baselines, exactly as in Phase A.

## What the results will not be used for

- No rule will be tuned on the holdout.
- The dev results are reported next to the holdout results, so the gap is visible.

# Phase D fresh check: protocol (committed before scoring)

**Data:** SYNTHETIC. Nothing here measures real banking accuracy.

## What this tests

The final detection code, after the Phase D Arabic classifier fix, scored **once** on four datasets that did not exist when the fix was made. The comparison is with the unchanged code's Phase C holdout (`team_v2_h3001` to `h3004`).

**It is an unpaired comparison.** The two sets of four datasets are different draws from the same generator, so a difference smaller than the spread between datasets (about 3 to 6 points) is not evidence.

## Frozen

| Part | SHA-256 (line endings normalised) |
|---|---|
| Detection, diagnosis, tools, gate, concern layer, agent, report, workflow, playbook, schemas, hybrid reader (21 files) | `57e625240e66a7b07be7db3fd574bd9ffe941d4755b2ffbc41d3e732fbc83bfb` |
| `washeej/sim/team_generator_v2.py` | `d11f1e1833781cc88ee0ea94610c9788c9cbaebfefd7b329b805f7ad159fd01f` |
| `eval/benchmark.py` | `d6e2aa30e0856730156617ccdd7ccfdacf8b5cae8d814ca80e2c970a0c290a7c` |
| `eval/benchmark_v2.py` | `9101324817da8643981dbb9d13708da6171d3baccb79f265ef9cc502a8124d88` |

The generator and benchmark hashes are the same as in Phase C. The 21-file hash is rechecked after the run and must be identical.

## Settings

- **Template mode, no model. Rules reader** (the default). The hybrid Arabic reader and prompt v2 are off.
- **Datasets:** `team_v2_h4001`, `h4002`, `h4003` (moderate noise), `h4004` (high noise). 1,000 customers each, 8% declining. Seeds 4001 to 4004.
- **Command:** `python -m eval.benchmark_v2 run --datasets team_v2_h4001 team_v2_h4002 team_v2_h4003 team_v2_h4004 --tag fresh4`

## What counts as a result

- The same measures as Phase C: caught by onset and +3 months, healthy customers flagged, measured precision, by scenario and by strength.
- **No code change follows from this run.** If the numbers are worse than the holdout, that is reported as it is.
- **Not repeated.** A second run would no longer be a fresh check.

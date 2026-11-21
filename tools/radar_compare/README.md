# Corporate Radar comparison tools (evaluation only; SYNTHETIC data)

These scripts run Corporate Radar (Ahmad's app, kept OUTSIDE this repository) and WASHEEJ on the same synthetic customers and score both with `eval/loop_eval.py`.
Nothing here is imported by the product. Paths such as the scratch folder are passed as arguments; edit them for your machine.

| Script | Environment | Does |
|---|---|---|
| `strip.py` | WASHEEJ venv | copies a Radar workbook without the non-team columns (`pricing_index`, text labels, `scenario_variant`) so WASHEEJ's strict loader accepts it |
| `to_radar.py` | WASHEEJ venv | converts a WASHEEJ synthetic dataset to Radar's workbook format with the same information WASHEEJ sees (months not received absent, close reasons withheld, no text annotations) |
| `wscore.py`, `wscore2.py` | WASHEEJ venv | unchanged WASHEEJ detection + loop_eval scoring on a dataset folder |
| `radar_fires.py` | Radar venv, run from the Radar folder | exports Radar's alert episodes (alert and watch tiers) and first scored month from a finished run |
| `compare.py`, `compare2.py` | WASHEEJ venv | scores both on identical customers, truth and definitions; the windows are fixed in the file header before scoring |
| `nlp_*.py` | both | cross-tests each Arabic classifier on the other's validation set |

Run Radar on its own port with its own data directory (`RADAR_DATA=<dir> PORT=8123 python run.py --no-browser`) so its database and pickles never touch WASHEEJ's data.

## Final set used by `deliverables/radar_integration/03_Comparison_Results.md`
`strip.py` and `to_radar.py` (inputs), `wscore.py` (WASHEEJ cases), `baselines.py` (WASHEEJ naive baselines), `radar_fires.py` (Radar alert/watch/fixed-rule episodes), `radar_transfer.py` (Radar model trained on its own file, scored on another file without labels), `compare_all.py <scratch> radar|wj` (all tables), `breakdown.py` (earlier per-scenario helper, superseded by `compare_all.py`), `nlp_*.py` (Arabic cross-test). Earlier interim scripts `compare.py`, `compare2.py` were removed: they counted customers with an unknown onset as misses.

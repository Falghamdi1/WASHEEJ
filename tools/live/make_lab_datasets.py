"""Generate the new SYNTHETIC datasets used by the live-simulation test matrix (docs/platform/05_Live_Simulation.md).

  python tools/live/make_lab_datasets.py            # writes data/processed/synthetic/lab_* (never overwrites an existing folder)

Uses the existing v3 generator unchanged, with fresh development seeds no earlier run has used:
  lab_new_s91003        default population mix, 300 customers, 36 months     (a dataset WASHEEJ has never seen)
  lab_healthy_s91001    no decline, distress, recovery or split customers     (healthy only: stable, seasonal, benign look-alikes)
  lab_recovery_s91002   many distress and recovery customers, a few decliners
  lab_steady_s92001     v2 generator, no decliners, no distress, no recovery, no look-alikes: steady customers only
  lab_stable_seasonal   lab_healthy_s91001 restricted to its stable (H00) and seasonal (T_season) customers.
                        This one is a FIXTURE built with the answer key: the customers are chosen from hidden/truth_hidden,
                        which is copied unchanged into its own hidden/ folder. The public tables hold no label.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from washeej import config  # noqa: E402
from washeej.sim.team_generator_v2 import V2Config, build_dataset, generate_v2  # noqa: E402
from washeej.sim.team_generator_v3 import V3Config, generate_v3  # noqa: E402

RUNS = {
    "lab_new_s91003": (91003, dict()),
    "lab_healthy_s91001": (91001, dict(decline_share=0.0, distress_share=0.0, recovery_share=0.0, apart_share=0.0)),
    "lab_recovery_s91002": (91002, dict(decline_share=0.06, distress_share=0.15, recovery_share=0.15)),
}


def subset(src: str, dst: str, keep: set[str]) -> None:
    s, d = config.SYNTH / src, config.SYNTH / dst
    truth = pd.read_parquet(s / "hidden" / "truth_hidden.parquet")
    ids = set(truth[truth.scenario_id.isin(keep)].customer_id)
    for sub in ("public", "events", "hidden"):
        if not (s / sub).exists():
            continue
        (d / sub).mkdir(parents=True, exist_ok=True)
        for f in (s / sub).glob("*.parquet"):
            t = pd.read_parquet(f)
            (t[t.customer_id.isin(ids)] if "customer_id" in t else t).to_parquet(d / sub / f.name, index=False)
    (d / "meta").mkdir(exist_ok=True)
    (d / "meta" / "README.txt").write_text(f"SYNTHETIC fixture: {src} restricted to scenarios {sorted(keep)} using its answer key.\n",
                                           encoding="utf-8")


def main() -> None:
    for name, (seed, extra) in RUNS.items():
        if (config.SYNTH / name).exists():
            print(name, "exists, kept")
            continue
        generate_v3(name, seed, V3Config(n_customers=300, months=36, **extra))
        shutil.rmtree(config.SYNTH / name / "_work", ignore_errors=True)
        print(name, "generated")
    if not (config.SYNTH / "lab_steady_s92001").exists():
        cfg = V2Config(n_customers=200, decline_share=0.0, distress_share=0.0, recovery_share=0.0, lookalike_share=0.0)
        build_dataset("lab_steady_s92001", generate_v2("lab_steady_s92001", 92001, cfg))
        print("lab_steady_s92001 generated")
    if not (config.SYNTH / "lab_stable_seasonal").exists():
        subset("lab_healthy_s91001", "lab_stable_seasonal", {"H00", "T_season"})
        print("lab_stable_seasonal built")


if __name__ == "__main__":
    main()

"""Generate the v4 datasets (Program Phase 6). SYNTHETIC DATA ONLY.

  python -m simgen.run_v4 dev  [--workers 2]     development: seeds 81001-81003
  python -m simgen.run_v4 val  [--workers 2]     validation:  seeds 82001-82003 (only after the freeze, 17_Generator_v4_Freeze.md)
The sealed test (seeds 83001-83004, banks A-E) is NOT generated here; it waits for a frozen Phase 7 candidate (D-5).
Names: p6v4_{bank}_{regime}_{split}{i}. Bank-format delivery files are written for the central regime only (disk).
Existing datasets are never overwritten.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor

from washeej import config

SEEDS = {"dev": (81001, 81002, 81003), "val": (82001, 82002, 82003)}
BANKS = ("a", "b", "c", "d")


def jobs(split: str) -> list[tuple]:
    from simgen.generator_v4 import REGIMES_V4
    return [(f"p6v4_{b}_{r}_{split}{i}", s, b, r, split) for b in BANKS for r in REGIMES_V4 for i, s in enumerate(SEEDS[split], 1)]


def one(job: tuple) -> str:
    name, seed, bank, regime, split = job
    from simgen.generator_v4 import V4Config, generate_v4
    if (config.SYNTH / name / "meta" / "v3_config.json").exists():
        return f"{name} exists, kept"
    man = generate_v4(name, seed, V4Config(bank=bank, regime=regime, split=split), delivery=(regime == "central"))
    return f"{name} {man['status']}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("split", choices=sorted(SEEDS))
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    with ProcessPoolExecutor(a.workers) as ex:
        for msg in ex.map(one, jobs(a.split)):
            print(msg, flush=True)

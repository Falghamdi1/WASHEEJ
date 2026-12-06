"""Program Stage 2 E2 V2: fresh validation seeds and the generation runner. SYNTHETIC DATA ONLY.
V1's seeds 82004-82006 are consumed. V2 validation would use 82007-82009 (unused; the frozen generator maps the 82xxx block to the validation split).
`generate` is REFUSED unless (1) the V2 frozen file exists and (2) the user's explicit approval marker exists. Neither is created by code.
The V1-hashed files (s2_seeds, s2_validate, ...) are untouched; this file calls the frozen `generate_v4` unchanged.

  python -m eval.s2_v2_seeds list
  python -m eval.s2_v2_seeds generate [--workers 1]     (only after approval; use eval.guarded_run, 1 worker, --min-disk-gb 2.5)
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor

from eval import s2_seeds as S1
from washeej import config

DOC = config.ROOT / "deliverables" / "program_stage2"
FROZEN_V2 = DOC / "frozen_candidates_v2.json"
APPROVAL = DOC / "V2_VALIDATION_APPROVED.txt"          # written only after the user's explicit approval, quoting it
USED2 = S1.USED | frozenset(S1.FRESH["val"])           # V1 validation seeds are consumed
FRESH_V2 = (82007, 82008, 82009)
BANKS = ("a", "b", "c", "d")


def guard(seed: int) -> int:
    if seed in USED2:
        raise ValueError(f"seed {seed} was used (V1 validation or an earlier split)")
    return seed


def jobs() -> list[tuple]:
    from simgen.generator_v4 import REGIMES_V4
    return [(f"p6v4_{b}_{r}_val{7 + k}", guard(s), b, r, "val") for b in BANKS for r in REGIMES_V4 for k, s in enumerate(FRESH_V2)]


def one(job: tuple) -> str:
    name, seed, bank, regime, split = job
    from simgen.generator_v4 import V4Config, generate_v4
    if (config.SYNTH / name / "meta" / "v3_config.json").exists():
        return f"{name} exists, kept"
    man = generate_v4(name, seed, V4Config(bank=bank, regime=regime, split=split), delivery=False)       # delivery files are not detection inputs: saves 90 MB each
    return f"{name} {man['status']}"


def generate(workers: int = 1) -> None:
    if not FROZEN_V2.exists():
        raise SystemExit(f"refused: the V2 candidate is not frozen ({FROZEN_V2} is missing)")
    if not APPROVAL.exists():
        raise SystemExit(f"refused: no explicit user approval recorded ({APPROVAL} is missing)")
    with ProcessPoolExecutor(workers) as ex:
        for msg in ex.map(one, jobs()):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("list", "generate"))
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    print(jobs()[:2], FRESH_V2) if a.cmd == "list" else generate(a.workers)

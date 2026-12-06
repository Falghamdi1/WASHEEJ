"""Program Stage 2: fresh seeds and the generation runner (protocol docs/program/02_Stage2_Protocol.md section 6).
SYNTHETIC DATA ONLY. `simgen/run_v4.py` is hash-frozen, so new seeds are generated here by calling the frozen
`generate_v4` unchanged.

  python -m eval.s2_seeds list                 the fresh seeds and datasets
  python -m eval.s2_seeds generate val         validation 82004-82006 (only when the candidates are frozen, protocol 4.5)
  python -m eval.s2_seeds generate test        sealed test 83005-83008 (refused until frozen_candidates.json exists)
Existing datasets are never overwritten; a used seed is refused.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor

from washeej import config

# Every seed in a dataset manifest of the three worktrees (checked 6 Dec 2026), plus those reserved by the Phase 8 protocol.
USED = frozenset({71001, 71002, 71003, 72001, 72002, 72003, 72011, 72012, 72013, 72014, 72015, 72016, 72017, 72018, 72019,
                  73011, 73012, 73013, 73014, 81001, 81002, 81003, 82001, 82002, 82003, 83001, 83002, 83003, 83004,
                  91001, 91002, 91003})
FRESH = {"val": (82004, 82005, 82006), "test": (83005, 83006, 83007, 83008)}
BANKS = {"val": ("a", "b", "c", "d"), "test": ("a", "b", "c", "d", "e")}
FROZEN = config.ROOT / "deliverables" / "program_stage2" / "frozen_candidates.json"      # written when the candidates are committed


def guard(seed: int) -> int:
    if seed in USED:
        raise ValueError(f"seed {seed} was used in an earlier scored split or is reserved; Stage 2 never reuses it")
    return seed


def split_of(seed: int) -> str:
    from simgen.generator_v4 import SPLIT_OF_SEEDS
    return SPLIT_OF_SEEDS.get(seed // 1000, "dev")


def jobs(split: str) -> list[tuple]:
    from simgen.generator_v4 import REGIMES_V4
    first = {"val": 4, "test": 5}[split]                 # dataset numbers continue the Phase 7 numbering (val1-3, test1-4)
    return [(f"p6v4_{b}_{r}_{split}{first + k}", guard(s), b, r, split)
            for b in BANKS[split] for r in REGIMES_V4 for k, s in enumerate(FRESH[split])]


def one(job: tuple) -> str:
    name, seed, bank, regime, split = job
    from simgen.generator_v4 import V4Config, generate_v4
    assert split_of(seed) == split
    if (config.SYNTH / name / "meta" / "v3_config.json").exists():
        return f"{name} exists, kept"
    man = generate_v4(name, seed, V4Config(bank=bank, regime=regime, split=split), delivery=(regime == "central"))
    return f"{name} {man['status']}"


def generate(split: str, workers: int = 2) -> None:
    if split == "test" and not FROZEN.exists():
        raise SystemExit(f"refused: the sealed test is generated only after the candidates are frozen ({FROZEN} is missing)")
    with ProcessPoolExecutor(workers) as ex:
        for msg in ex.map(one, jobs(split)):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("list", "generate"))
    ap.add_argument("split", nargs="?", choices=sorted(FRESH))
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.cmd == "list":
        print({s: jobs(s)[:2] for s in FRESH}, {s: FRESH[s] for s in FRESH})
    else:
        generate(a.split, a.workers)

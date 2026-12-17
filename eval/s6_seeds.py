"""Program Stage 6: fresh seeds and the generation runner (protocol docs/program/21_Stage6_Protocol.md section 5).
SYNTHETIC DATA ONLY. Calls the frozen `generate_v4` unchanged. Nothing is generated without the files named below, and no
code creates them: the frozen candidate file is written only by the development freeze, the approval markers only after the
user's explicit approval, quoting it.

  python -m eval.s6_seeds list
  python -m eval.s6_seeds generate val  [--workers 1]   validation 82010-82012 (frozen file + validation approval marker)
  python -m eval.s6_seeds generate test [--workers 1]   sealed test 83009-83012 (also a validation PASS file + sealed approval marker)
Run only under eval.guarded_run with --min-disk-gb 2.5, one worker, nothing else alongside.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from washeej import config

DOC = config.ROOT / "deliverables" / "program_stage6"
FROZEN = DOC / "frozen_candidates.json"
VAL_APPROVAL = DOC / "VALIDATION_APPROVED.txt"
VAL_PASS = DOC / "validation_result.json"                 # written by the validation run; must say passed for a question
TEST_APPROVAL = DOC / "SEALED_TEST_APPROVED.txt"

# Every seed found in a dataset's meta/*.json in the three worktrees on 17 Dec 2026, plus Phase 8's reserved 72014-72019.
USED = frozenset({71001, 71002, 71003, 72001, 72002, 72003, 72011, 72012, 72013, *range(72014, 72020), *range(72020, 72027),
                  73011, 73012, 73013, 73014, 81001, 81002, 81003, *range(82001, 82010), *range(83001, 83009),
                  91001, 91002, 91003})
FRESH = {"val": (82010, 82011, 82012), "test": (83009, 83010, 83011, 83012)}
BANKS = {"val": ("a", "b", "c", "d"), "test": ("a", "b", "c", "d", "e")}
FIRST = {"val": 10, "test": 9}                             # dataset numbers continue the existing numbering (val4-9, test5-8)


def guard(seed: int) -> int:
    if seed in USED:
        raise ValueError(f"seed {seed} was used in an earlier split or is reserved; Stage 6 never reuses it")
    if not any(seed in s for s in FRESH.values()):
        raise ValueError(f"seed {seed} is not a Stage 6 seed")
    return seed


def jobs(split: str) -> list[tuple]:
    from simgen.generator_v4 import REGIMES_V4
    return [(f"p6v4_{b}_{r}_{split}{FIRST[split] + k}", guard(s), b, r, split)
            for b in BANKS[split] for r in REGIMES_V4 for k, s in enumerate(FRESH[split])]


def _validation_passed() -> bool:
    if not VAL_PASS.exists():
        return False
    res = json.loads(VAL_PASS.read_text(encoding="utf-8"))
    return any(q.get("passed") is True for q in res.get("questions", {}).values())


def allowed(split: str) -> tuple[bool, str]:
    if not FROZEN.exists():
        return False, f"no frozen candidate ({FROZEN} is missing)"
    if not VAL_APPROVAL.exists():
        return False, f"no validation approval recorded ({VAL_APPROVAL} is missing)"
    if split == "test":
        if not _validation_passed():
            return False, f"no question passed validation ({VAL_PASS})"
        if not TEST_APPROVAL.exists():
            return False, f"no sealed-test approval recorded ({TEST_APPROVAL} is missing)"
    return True, "ok"


def one(job: tuple) -> str:
    name, seed, bank, regime, split = job
    from simgen.generator_v4 import SPLIT_OF_SEEDS, V4Config, generate_v4
    assert SPLIT_OF_SEEDS.get(seed // 1000, "dev") == split, f"seed {seed} does not map to {split}"
    if (config.SYNTH / name / "meta" / "v3_config.json").exists():
        return f"{name} exists, kept"
    man = generate_v4(name, seed, V4Config(bank=bank, regime=regime, split=split), delivery=False)
    return f"{name} {man['status']}"


def generate(split: str, workers: int = 1) -> None:
    ok, why = allowed(split)
    if not ok:
        raise SystemExit(f"refused: {why}")
    with ProcessPoolExecutor(workers) as ex:
        for msg in ex.map(one, jobs(split)):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("list", "generate"))
    ap.add_argument("split", nargs="?", choices=sorted(FRESH))
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "list":
        print({s: (FRESH[s], len(jobs(s)), jobs(s)[0][0]) for s in FRESH})
    else:
        generate(a.split, a.workers)

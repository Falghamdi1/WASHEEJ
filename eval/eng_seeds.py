"""Digital engagement experiment: seeds (docs/platform/07_Engagement_Experiment_Protocol.md section 6, approved 26 Dec 2026).
SYNTHETIC DATA ONLY. Validation seeds 82013-82015 were free in the sweep of every dataset record in the four worktrees and in
every seed register on 25 Dec 2026. The frozen `generate_v4` is called unchanged. Generation is refused without the frozen
file and the user's separate approval; no code creates either.

  python -m eval.eng_seeds list
  python -m eval.eng_seeds generate        (only under eval.guarded_run, one worker, --min-disk-gb 2.5)
"""
from __future__ import annotations

import sys

from washeej import config

DEVELOPMENT_SEEDS = (81001, 81002, 81003)
VALIDATION_SEEDS = (82013, 82014, 82015)
BANKS = ("a", "c", "d")
DOC = config.ROOT / "deliverables" / "platform_engagement"
FROZEN = DOC / "frozen_engagement.json"
APPROVAL = DOC / "VALIDATION_APPROVED.txt"


def guard(seed: int) -> int:
    if seed not in VALIDATION_SEEDS:
        raise ValueError(f"seed {seed} is not a validation seed of the engagement experiment")
    return seed


def jobs() -> list[tuple]:
    return [(f"p6v4_{b}_central_eng{i + 1}", guard(s), b) for b in BANKS for i, s in enumerate(VALIDATION_SEEDS)]


def generate() -> None:
    for f in (FROZEN, APPROVAL):
        if not f.exists():
            raise SystemExit(f"refused: {f} is missing")
    from simgen.generator_v4 import V4Config, generate_v4
    for name, seed, bank in jobs():
        if (config.SYNTH / name / "meta" / "v3_config.json").exists():
            print(name, "exists, kept", flush=True)
            continue
        man = generate_v4(name, seed, V4Config(bank=bank, regime="central", split="val"), delivery=False)
        print(name, man["status"], flush=True)


if __name__ == "__main__":
    print(jobs()) if sys.argv[1:] == ["list"] else generate() if sys.argv[1:] == ["generate"] else sys.exit(__doc__)

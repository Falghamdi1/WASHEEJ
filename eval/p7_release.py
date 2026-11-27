"""Program Phase 7: first-release copies of the v4 datasets, and today's engine scored on them. SYNTHETIC DATA ONLY.

  python -m eval.p7_release build dev        builds p7fr_<name> for the 36 development datasets (protocol 20 section 2)
  python -m eval.p7_release score dev        scores today's engine and its baselines on them (eval/early_eval cache)
Validation copies are built only when frozen candidates are scored (protocol section 6).
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor

from eval import early_eval as E
from eval import p7_harness as H
from washeej import config

BANKS, REGIMES, SEEDS = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable"), (1, 2, 3)


def names(split: str) -> list[str]:
    return [f"p6v4_{b}_{r}_{split}{i}" for b in BANKS for r in REGIMES for i in SEEDS]


def fr(name: str) -> str:
    return f"p7fr_{name}"


def build(split: str) -> None:
    for n in names(split):
        if not (config.SYNTH / fr(n) / "meta" / "first_release.json").exists():
            H.first_release(config.SYNTH / n, config.SYNTH / fr(n))
        print("built", fr(n), flush=True)


def _score(n: str) -> str:
    E.load_scored(n)
    return n


def score(split: str, workers: int = 2) -> None:
    todo = [fr(n) for n in names(split) if not E.cache_ready(fr(n))]
    with ProcessPoolExecutor(workers) as ex:
        for n in ex.map(_score, todo):
            print("scored", n, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "score":
        score(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2)
    else:
        build(sys.argv[2])

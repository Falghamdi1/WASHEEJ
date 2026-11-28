"""Generate the v4 SEALED TEST (seeds 83001-83004, banks A-E). SYNTHETIC DATA ONLY.

  python -m simgen.run_v4_test [--workers 2]

Approved by the user on 28 Nov 2026 ("Run sealed test") after the Phase 7 candidate was frozen (22_Phase7_frozen_C4.json)
and passed validation (23). Uses the frozen generator unchanged; kept apart from simgen/run_v4.py so that file's freeze
hash stays valid. Names: p6v4_{bank}_{regime}_test{i}. Delivery files for the central regime only (bank E mapping test).
Existing datasets are never overwritten. Scored once (eval/p7_sealed.py).
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor

from simgen import run_v4 as R

SEEDS = (83001, 83002, 83003, 83004)
BANKS = ("a", "b", "c", "d", "e")


def jobs() -> list[tuple]:
    from simgen.generator_v4 import REGIMES_V4
    return [(f"p6v4_{b}_{r}_test{i}", s, b, r, "test") for b in BANKS for r in REGIMES_V4 for i, s in enumerate(SEEDS, 1)]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    with ProcessPoolExecutor(a.workers) as ex:
        for msg in ex.map(R.one, jobs()):
            print(msg, flush=True)

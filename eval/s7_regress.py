"""Program Stage 7 Part B: regression on the final commit (docs/program/23_Stage7_Plan.md section 3). SYNTHETIC DATA ONLY.
Results go under stage7/ so that no earlier stage's recorded result is overwritten.

  python -m eval.s7_regress s0        B4: today's S0 scores (after `python -m eval.s2_s0 score --workers 2`) against Stage 2,
                                      value by value (eval.s6_s0.compare)          -> stage7/s0_reproduction.json
  python -m eval.s7_regress matrix    B3: the live-lab matrix (eval.live_matrix)   -> stage7/live/matrix_results.json
"""
from __future__ import annotations

import sys

from washeej import config

OUT = config.RESULTS / "stage7"


def s0() -> None:
    from eval import s6_s0
    s6_s0.OUT = OUT
    s6_s0.compare()


def matrix() -> None:
    from eval import live_matrix as L
    L.OUT = OUT / "live"
    L.main([])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1:]
    if cmd not in (["s0"], ["matrix"]):
        raise SystemExit(__doc__)
    {"s0": s0, "matrix": matrix}[cmd[0]]()

"""Program Stage 2 V2: guarded, sequential, resumable runner. One bank at a time, one worker (no process pool), memory freed after each bank.

  python -m eval.s2_v2_run scores [--banks a,b,c,d] [--original]    out-of-fold scores (cached per bank; skips banks already done)
Resource log: stage2/v2/resource_log.jsonl (before/after RAM, commit, pagefile, disk, GPU VRAM, duration, peaks per bank).
`--original` uses the pre-optimization loader (`s2_dev.load_bank`, all nine datasets) for before/after measurements only.
Exit code 3 = stopped by a safeguard with results persisted; rerun to resume.
"""
from __future__ import annotations

import argparse
import gc
import sys

from eval import resource_guard as RG
from eval import s2_dev as S
from eval import s2_v2_data as DATA
from eval import s2_v2_dev as V


def scores(banks, original: bool) -> int:
    V.OUT.mkdir(parents=True, exist_ok=True)
    with RG.ResourceGuard("v2-scores" + ("-original" if original else ""), log=V.OUT / "resource_log.jsonl", path=V.OUT) as g:
        for b in banks:
            if (V.OUT / f"oof_{b}.parquet").exists():
                print(b, "already scored; skipped", flush=True)
                continue
            try:
                g.check()
            except RG.ResourceLow as e:
                print("STOPPED before bank", b, "->", e, flush=True)
                return 3
            with g.unit(f"bank {b}"):
                D = S.load_bank(b) if original else DATA.load_central(b)
                V.oof_scores(b, D)
                del D
                gc.collect()
            print(b, "scored", {k: g.peaks.get(k) for k in ("proc_peak_ws_mb", "proc_peak_commit_mb", "tree_ws_mb", "disk_free_gb")}, flush=True)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("scores",))
    ap.add_argument("--banks", default="a,b,c,d")
    ap.add_argument("--original", action="store_true")
    a = ap.parse_args()
    sys.exit(scores(a.banks.split(","), a.original))

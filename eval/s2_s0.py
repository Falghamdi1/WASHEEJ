"""Program Stage 2, acceptance test 1 (docs/program/02_Stage2_Protocol.md section 9). SYNTHETIC DATA ONLY.

Today's engine (S0) is RE-SCORED on the Phase 7 development copies with the code on this branch, then compared value by
value with the Phase 7 scores (copied from WASHEEJ_HANDOVER, code hash 633f7f1610e9924b). A cached score is never taken
as proof: the engine code hash changed with the P5 merges, so the new scores are computed, not looked up.

  python -m eval.s2_s0 score [--workers 3]    re-score the 36 development copies (about 16 minutes each)
  python -m eval.s2_s0 compare                write stage2/s0_reproduction.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from eval import early_eval as E
from washeej import config

BANKS, REGIMES, SEEDS = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable"), (1, 2, 3)
PHASE7_HASH = "633f7f1610e9924b"
OUT = config.RESULTS / "stage2"
REF = OUT / "phase7_reference" / "s0_cache"


def names() -> list[str]:
    return [f"p7fr_p6v4_{b}_{r}_dev{i}" for b in BANKS for r in REGIMES for i in SEEDS]


def _one(n: str) -> str:
    E.load_scored(n)
    return n


def score(workers: int) -> None:
    todo = [n for n in names() if not E.cache_ready(n)]
    print(f"code hash {E.code_hash()}; {len(todo)} of {len(names())} to score", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for n in ex.map(_one, todo):
            print("scored", n, flush=True)


def _ref_dir(n: str) -> Path:
    hits = sorted(REF.glob(f"{n}__{PHASE7_HASH}__*"))
    assert len(hits) == 1, f"reference for {n}: {hits}"
    return hits[0]


def _same(a: pd.DataFrame, b: pd.DataFrame) -> tuple[bool, int]:
    key = [c for c in ("system", "customer_id", "month") if c in a.columns]
    a = a.sort_values(key).reset_index(drop=True)
    b = b.sort_values(key).reset_index(drop=True)
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return False, abs(len(a) - len(b))
    diff = ~(a.eq(b) | (a.isna() & b.isna())).all(axis=1)
    return not diff.any(), int(diff.sum())


def _per_column(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Number of rows (after sorting on the keys) whose value differs, column by column; {} when the shapes differ."""
    key = [c for c in ("system", "customer_id", "month") if c in a.columns]
    a, b = a.sort_values(key).reset_index(drop=True), b.sort_values(key).reset_index(drop=True)
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return dict(shape_differs=True, rows_now=len(a), rows_phase7=len(b))
    return {c: int((~(a[c].eq(b[c]) | (a[c].isna() & b[c].isna()))).sum()) for c in a.columns if (~(a[c].eq(b[c]) | (a[c].isna() & b[c].isna()))).any()}


def compare() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, phase7_code_hash=PHASE7_HASH, code_hash=E.code_hash(), datasets={})
    for n in names():
        assert E.cache_ready(n), f"{n} not re-scored yet"
        new, ref = E._cache_dir(n), _ref_dir(n)
        row = {}
        for part in ("cases", "flags", "fvc"):
            a_, b_ = pd.read_parquet(new / f"{part}.parquet"), pd.read_parquet(ref / f"{part}.parquet")
            ok, k = _same(a_, b_)
            row[part] = dict(identical=ok, rows_differing=k, per_column=_per_column(a_, b_))
        fl_new, fl_ref = (pd.read_parquet(d / "flags.parquet") for d in (new, ref))
        w = lambda f: f[f.system == "WASHEEJ warning"][["customer_id", "month"]].drop_duplicates()
        a, b = w(fl_new), w(fl_ref)
        both = a.merge(b, how="outer", indicator=True)
        row["warning_months"] = dict(now=len(a), phase7=len(b), only_now=int((both._merge == "left_only").sum()),
                                     only_phase7=int((both._merge == "right_only").sum()))
        row["warning_flag_set_identical"] = row["warning_months"]["only_now"] == 0 == row["warning_months"]["only_phase7"]
        res["datasets"][n] = row
        print(n, {k: v["identical"] for k, v in row.items() if isinstance(v, dict) and "identical" in v}, row["warning_months"], flush=True)
    res["warning_flag_set_identical_everywhere"] = all(v["warning_flag_set_identical"] for v in res["datasets"].values())
    res["all_identical"] = all(all(v[p]["identical"] for p in ("cases", "flags", "fvc")) for v in res["datasets"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s0_reproduction.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("all identical:", res["all_identical"], "| warning flag sets identical everywhere:", res["warning_flag_set_identical_everywhere"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("score", "compare"))
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    score(a.workers) if a.cmd == "score" else compare()

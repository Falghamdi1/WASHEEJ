"""Program Stage 8: re-score today's engine (S0) on the 48 sealed bank A-D first-release copies, approved by the user on
19 Dec 2026 ("Yes, re-run it"), so the sealed-test figures used in the STC Bank material are checked on the final code.
SYNTHETIC DATA ONLY.

Stage 7 A5 reproduced V2-G's own sealed warning sets on the final code but did not re-score S0 there; every sealed figure that
compares with S0 (+8.38, +0.41, 177 against 176, 39%) therefore rested on the 8 Dec engine (code hash c16d776a4916d3e2).
This module scores the copies with today's engine (new hash-keyed cache folders; the 8 Dec folders are only read) and compares
cases, flags and first-visible-change value by value, as eval.s6_s0 did for the development copies. It does not use the gated
runner eval.s2_v2_sealed, writes nothing to deliverables/program_stage2, and changes no rule, threshold or model.

  python -m eval.s8_sealed_s0 score [--workers 2]     (under eval.guarded_run)
  python -m eval.s8_sealed_s0 compare                  -> stage8/s0_sealed_reproduction.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from eval import early_eval as E
from eval import s2_s0 as S2
from washeej import config

SEALED_HASH = "c16d776a4916d3e2"
OUT = config.RESULTS / "stage8"
BANKS = ("a", "b", "c", "d")                       # the gated banks; bank E was reported apart and is not used in the material
REGIMES = ("pessimistic", "central", "favourable")
NUMS = (5, 6, 7, 8)                                # seeds 83005-83008


def names() -> list[str]:
    return [f"p7fr_p6v4_{b}_{r}_test{n}" for b in BANKS for r in REGIMES for n in NUMS]


def _ref_dir(n: str):
    hits = sorted(E.CACHE.glob(f"{n}__{SEALED_HASH}__*"))
    assert len(hits) == 1, f"8 Dec scores for {n}: {hits}"
    return hits[0]


def _one(n: str) -> str:
    E.load_scored(n)
    return n


def score(workers: int) -> None:
    for n in names():
        _ref_dir(n)                                # every copy must have its 8 Dec scores before anything is scored
    todo = [n for n in names() if not E.cache_ready(n)]
    print(f"code hash {E.code_hash()}; {len(todo)} of {len(names())} to score", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for n in ex.map(_one, todo):
            print("scored", n, flush=True)


def compare() -> dict:
    res = dict(label=config.SYNTHETIC_LABEL, sealed_code_hash=SEALED_HASH, code_hash=E.code_hash(), datasets={})
    assert res["code_hash"] != SEALED_HASH
    for n in names():
        assert E.cache_ready(n), f"{n} not re-scored with today's engine yet"
        new, ref = E._cache_dir(n), _ref_dir(n)
        assert new.name.split("__")[2] == ref.name.split("__")[2], f"{n}: data fingerprint differs from 8 Dec"
        row = {}
        for part in ("cases", "flags", "fvc"):
            a, b = pd.read_parquet(new / f"{part}.parquet"), pd.read_parquet(ref / f"{part}.parquet")
            ok, k = S2._same(a, b)
            row[part] = dict(identical=ok, rows_differing=k, per_column=S2._per_column(a, b))
        w = lambda f: f[f.system == "WASHEEJ warning"][["customer_id", "month"]].drop_duplicates()
        a, b = (w(pd.read_parquet(d / "flags.parquet")) for d in (new, ref))
        both = a.merge(b, how="outer", indicator=True)
        row["warning_months"] = dict(now=len(a), sealed_8dec=len(b), only_now=int((both._merge == "left_only").sum()),
                                     only_8dec=int((both._merge == "right_only").sum()))
        row["warning_flag_set_identical"] = row["warning_months"]["only_now"] == 0 == row["warning_months"]["only_8dec"]
        res["datasets"][n] = row
        print(n, {k: v["identical"] for k, v in row.items() if isinstance(v, dict) and "identical" in v}, row["warning_months"], flush=True)
    res["warning_flag_set_identical_everywhere"] = all(v["warning_flag_set_identical"] for v in res["datasets"].values())
    res["all_identical"] = all(all(v[p]["identical"] for p in ("cases", "flags", "fvc")) for v in res["datasets"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s0_sealed_reproduction.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("datasets:", len(res["datasets"]), "| all identical:", res["all_identical"],
          "| warning flag sets identical everywhere:", res["warning_flag_set_identical_everywhere"])
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["score", "compare"])
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    score(a.workers) if a.cmd == "score" else compare()

"""Program Stage 6, harness test 1 (protocol docs/program/21_Stage6_Protocol.md section 6). SYNTHETIC DATA ONLY.

Today's engine (code hash 52f6f885b5a603bb) RE-SCORES the 36 development first-release copies
(`python -m eval.s2_s0 score --workers 2`, under eval.guarded_run); this module then compares the new scores value by value
with the Stage 2 scores (code hash c16d776a4916d3e2, the engine every Stage 2 result used). A cache lookup is not proof:
both sides are read from their own hash-keyed folders and compared row by row.

  python -m eval.s6_s0 compare        writes stage6/s0_reproduction.json
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from eval import early_eval as E
from eval import s2_s0 as S2
from washeej import config

STAGE2_HASH = "c16d776a4916d3e2"
OUT = config.RESULTS / "stage6"


def _stage2_dir(n: str):
    hits = sorted(E.CACHE.glob(f"{n}__{STAGE2_HASH}__*"))
    assert len(hits) == 1, f"Stage 2 scores for {n}: {hits}"
    return hits[0]


def compare() -> dict:
    res = dict(label=config.SYNTHETIC_LABEL, stage2_code_hash=STAGE2_HASH, code_hash=E.code_hash(), datasets={})
    for n in S2.names():
        assert E.cache_ready(n), f"{n} not re-scored with today's engine yet"
        new, ref = E._cache_dir(n), _stage2_dir(n)
        assert new != ref
        row = {}
        for part in ("cases", "flags", "fvc"):
            a, b = pd.read_parquet(new / f"{part}.parquet"), pd.read_parquet(ref / f"{part}.parquet")
            ok, k = S2._same(a, b)
            row[part] = dict(identical=ok, rows_differing=k, per_column=S2._per_column(a, b))
        w = lambda f: f[f.system == "WASHEEJ warning"][["customer_id", "month"]].drop_duplicates()
        a, b = (w(pd.read_parquet(d / "flags.parquet")) for d in (new, ref))
        both = a.merge(b, how="outer", indicator=True)
        row["warning_months"] = dict(now=len(a), stage2=len(b), only_now=int((both._merge == "left_only").sum()),
                                     only_stage2=int((both._merge == "right_only").sum()))
        row["warning_flag_set_identical"] = row["warning_months"]["only_now"] == 0 == row["warning_months"]["only_stage2"]
        res["datasets"][n] = row
        print(n, {k: v["identical"] for k, v in row.items() if isinstance(v, dict) and "identical" in v}, row["warning_months"], flush=True)
    res["warning_flag_set_identical_everywhere"] = all(v["warning_flag_set_identical"] for v in res["datasets"].values())
    res["all_identical"] = all(all(v[p]["identical"] for p in ("cases", "flags", "fvc")) for v in res["datasets"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s0_reproduction.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("all identical:", res["all_identical"], "| warning flag sets identical everywhere:", res["warning_flag_set_identical_everywhere"])
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    compare()

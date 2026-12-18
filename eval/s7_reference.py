"""Program Stage 7 Part A: reference results for the V2-G integration tests, taken BEFORE any washeej/ change. SYNTHETIC DATA ONLY.
Plan: docs/program/23_Stage7_Plan.md section 2.2 (approved 18 Dec 2026).

  python -m eval.s7_reference build      writes tests/fixtures/s7_v2g_reference.json

Read-only: the cached Stage 2 feature tables (stage2/features/<first-release copy>.parquet), the frozen V2-G model files and the
frozen spec. Nothing is fitted, re-selected or re-scored against outcomes; no validation or sealed entry point is called, and
hidden/ is never read. For each of the 84 datasets (validation V2 seeds 82007-82009 and sealed seeds 83005-83008, banks A-D) it
records the scored rows, a hash of the raw scores and V2-G's own warnings: rows at or above the bank's frozen threshold, repeat
warnings within 3 months suppressed per customer (eval.phase4_candidates.suppress3), BEFORE the union with S0, exactly as
eval.s2_v2_validate.fires and eval.s2_v2_sealed.fires do. The 36 development copies are hashed for the feature-parity test.
"""
from __future__ import annotations

import hashlib
import json
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from eval import phase4_candidates as P4
from eval import s2_freeze as FZ
from washeej import config

SPEC = config.ROOT / "deliverables" / "program_stage2" / "frozen_candidates_v2.json"
FEAT = config.RESULTS / "stage2" / "features"
SEALED_PRED = config.RESULTS / "stage2" / "sealed_v2" / "sealed_v2_predictions.parquet"
OUT = config.ROOT / "tests" / "fixtures" / "s7_v2g_reference.json"
BANKS, REGIMES = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable")
MIN_HISTORY = 12
SPLITS = {"validation_v2": ("val", (7, 8, 9)), "sealed": ("test", (5, 6, 7, 8)), "development": ("dev", (1, 2, 3))}


def names(split: str) -> list[tuple[str, str]]:
    tag, nums = SPLITS[split]
    return [(f"p7fr_p6v4_{b}_{r}_{tag}{i}", b) for b in BANKS for r in REGIMES for i in nums]


def sha_file(p) -> str:
    """Raw bytes (parquet is binary)."""
    return hashlib.sha256(p.read_bytes()).hexdigest()


def score_hash(p: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(p, dtype="<f8").tobytes()).hexdigest()


def rows(fr: str) -> pd.DataFrame:
    ft = pd.read_parquet(FEAT / f"{fr}.parquet")
    return ft[ft.received & (ft.mi >= MIN_HISTORY)].reset_index(drop=True)


def model_warnings(d: pd.DataFrame, p: np.ndarray, thr: float) -> pd.DataFrame:
    return P4.suppress3(d.loc[p >= thr, ["customer_id", "month"]])


def build() -> dict:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    boosters, out = {}, dict(label=config.SYNTHETIC_LABEL, spec_sha256=FZ.sha_abs(SPEC), model_sha256={}, datasets={}, development={})
    for b in BANKS:
        s = spec["banks"][b]["full"]
        path = config.ROOT / s["model_file"]
        assert FZ.sha_abs(path) == s["model_sha256"], f"model file changed: {path}"
        boosters[b] = (lgb.Booster(model_file=str(path)), s["columns"], s["threshold"])
        out["model_sha256"][b] = s["model_sha256"]
    sealed = pd.read_parquet(SEALED_PRED)
    sealed = sealed[(sealed.variant == "full") & sealed.bank.isin(BANKS)]
    checked = 0
    for split in ("validation_v2", "sealed"):
        for fr, b in names(split):
            bst, cols, thr = boosters[b]
            d = rows(fr)
            p = bst.predict(d[cols])
            w = model_warnings(d, p, thr)
            if split == "sealed":                       # the recorded sealed scores, same rows, same values
                rec = sealed[sealed.customer_id.str.startswith(fr + ":")]
                rec = rec.assign(customer_id=rec.customer_id.str.split(":", n=1).str[1]).set_index(["customer_id", "month"]).score
                mine = pd.Series(p, index=pd.MultiIndex.from_frame(d[["customer_id", "month"]]))
                assert len(rec) == len(mine) and (rec.reindex(mine.index).to_numpy() == mine.to_numpy()).all(), f"sealed scores differ: {fr}"
                checked += 1
            out["datasets"][fr] = dict(split=split, bank=b, table_sha256=sha_file(FEAT / f"{fr}.parquet"), n_rows=int(len(d)),
                                       score_sha256=score_hash(p), n_over=int((p >= thr).sum()),
                                       warnings=sorted([c, m.strftime("%Y-%m-%d")] for c, m in zip(w.customer_id, w.month)))
            print(split, fr, len(d), "rows,", len(w), "model warnings", flush=True)
    for fr, b in names("development"):
        out["development"][fr] = dict(bank=b, table_sha256=sha_file(FEAT / f"{fr}.parquet"))
    out["sealed_scores_matched_recorded"] = checked
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("written", OUT, "| sealed datasets matched to recorded scores:", checked, flush=True)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["build"]:
        raise SystemExit("usage: python -m eval.s7_reference build")
    build()

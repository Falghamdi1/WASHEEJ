"""Program Stage 2: independent validation of the frozen E2 candidate (K1_G). SYNTHETIC DATA ONLY.
Protocol docs/program/02_Stage2_Protocol.md; criteria and models in deliverables/program_stage2/frozen_candidates.json (frozen BEFORE any validation data existed).

  python -m eval.s2_validate generate            generates the 36 validation datasets (seeds 82004-82006) with the frozen generator
  python -m eval.s2_validate copies              first-release copies (eval/p7_harness.first_release)
  python -m eval.s2_validate score [--workers 3] today's engine S0 on the copies (about 16 minutes per dataset, cached)
  python -m eval.s2_validate validate            version 1 of 3; refuses to run twice; applies the frozen numbers, fits and tunes nothing
  python -m eval.s2_validate baselines           fixed baselines on the same copies, AFTER the decision (not part of it)
  python -m eval.s2_validate dry-run             the same code on DEVELOPMENT data with a scratch spec (in-sample; code check only)

This file is part of the frozen set: it is not edited after the freeze. The report is eval/s2_val_report.py (reads results, decides nothing).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from eval import early_eval as E
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import phase4_candidates as P4
from eval import s2_dev as S
from eval import s2_features as S2
from eval import s2_freeze as FZ
from eval import s2_seeds as SD
from eval import s2_select as SEL
from washeej import config

BANKS, REGIMES = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable")
DIR = config.RESULTS / "stage2" / "validation"
SEEDN = {"val": (4, 5, 6), "dev": (1, 2, 3)}
FP_ALLOWANCE = 0.005


def names(split: str) -> list[str]:
    return [f"p6v4_{b}_{r}_{split}{i}" for b in BANKS for r in REGIMES for i in SEEDN[split]]


def fr(n: str) -> str:
    return f"p7fr_{n}"


def setup(split: str) -> None:
    """Point the Phase 7 helpers (which keep the split and seeds as module globals) at this split. Development is the default there."""
    P7.SPLIT, P7.SEEDS = split, SEEDN[split]
    P7.CACHE = config.RESULTS / "stage2" / "p7_features"


# ------------------------------------------------------------------------------------------------ preparation (no candidate scored)
def generate(workers: int = 2) -> None:
    SD.generate("val", workers)


def copies() -> None:
    for n in names("val"):
        if not (config.SYNTH / fr(n) / "meta" / "first_release.json").exists():
            H.first_release(config.SYNTH / n, config.SYNTH / fr(n))
        print("built", fr(n), flush=True)


def _score(n: str) -> str:
    E.load_scored(n)
    return n


def score(workers: int = 3) -> None:
    todo = [fr(n) for n in names("val") if not E.cache_ready(fr(n))]
    print(f"code hash {E.code_hash()}; {len(todo)} to score", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for n in ex.map(_score, todo):
            print("scored", n, flush=True)


# ------------------------------------------------------------------------------------------------ the frozen candidate
def check_frozen(spec: dict, strict: bool) -> None:
    assert spec["engine_code_hash"] == E.code_hash(), "the engine code changed since the freeze"
    if strict:
        bad = [p for p, h in spec["code_sha256"].items() if FZ.sha(p) != h]
        assert not bad, f"files changed since the freeze: {bad}"
    for b, vs in spec["banks"].items():
        for v, s in vs.items():
            assert FZ.sha_abs(config.ROOT / s["model_file"]) == s["model_sha256"], f"model file changed: {s['model_file']}"


def rows_for(b: str, r: str, i: int, split: str) -> pd.DataFrame:
    """Feature rows of one dataset (received, 12+ months of history), customer ids prefixed. Never reads the hidden truth."""
    n = f"p6v4_{b}_{r}_{split}{i}"
    ft = S2.table(n, fr(n), b)
    df = ft[ft.received & (ft.mi >= P7.MIN_HISTORY)].copy()
    df["customer_id"] = fr(n) + ":" + df.customer_id
    return df.reset_index(drop=True)


def fires(s: dict, b: str, r: str, split: str) -> pd.DataFrame:
    bst = lgb.Booster(model_file=str(config.ROOT / s["model_file"]))
    out = []
    for i in SEEDN[split]:
        d = rows_for(b, r, i, split)
        p = bst.predict(d[s["columns"]])
        out.append(d.loc[p >= s["threshold"], ["customer_id", "month"]])
    return P4.suppress3(pd.concat(out, ignore_index=True))


# ------------------------------------------------------------------------------------------------ decision (mechanical)
def paired_ci(d: np.ndarray, rng) -> list:
    return SEL.boot_ci(d, rng)


def decide(vec: dict, res: dict) -> dict:
    rng = np.random.default_rng(20261206)
    s0 = SEL.pooled_vec(vec, "S0")
    cand = SEL.pooled_vec(vec, "K1_G")
    abl = SEL.pooled_vec(vec, "K1_G|noWR")
    g, ga = SEL.gain(cand, s0, "det60", rng), SEL.gain(abl, s0, "det60", rng)
    out = dict(pooled=g, ablation_pooled=ga, by_bank={})
    for b in BANKS:
        sb, cb = s0[s0.bank == b], cand[cand.bank == b]
        gb = SEL.gain(cb, sb, "det60", rng)
        st = lambda v: v[v.role.isin(["healthy", "recovery"])].set_index("customer_id").any_flag.astype(float)
        a, c = st(sb), st(cb)
        c = c.reindex(a.index)
        d = (c - a).to_numpy()
        out["by_bank"][b] = dict(
            decliners=dict(n=gb["n"], s0=gb["k_s0"], candidate=gb["k_system"], gain=gb["gain"], ci95=gb["ci95"]),
            stress_set=dict(n=int(len(a)), s0_warned=int(a.sum()), candidate_warned=int(c.sum()), s0_rate=float(a.mean()), candidate_rate=float(c.mean()),
                            diff_points=float(100 * d.mean()), ci95_points=[100 * x for x in paired_ci(d, rng)], within_allowance=bool(d.mean() <= FP_ALLOWANCE + 1e-9)),
            ablation_gain=SEL.gain(abl[abl.bank == b], sb, "det60", rng)["gain"])
    rules = dict(rule_1=bool(g["gain"] >= 0.03 and g["ci95"][0] > 0), rule_2=all(v["stress_set"]["within_allowance"] for v in out["by_bank"].values()),
                 rule_3=bool(g["gain"] > 0 and ga["gain"] >= 0.5 * g["gain"]))
    out["rules"] = rules
    out["passes"] = all(rules.values())
    out["reading"] = ("E2 generalised on this validation set: all three rules met" if out["passes"] else
                      "E2 did NOT meet the frozen criteria: " + ", ".join(k for k, v in rules.items() if not v) + " not met")
    out["superset_check"] = bool(set(cand[cand.any_flag].customer_id) >= set(s0[s0.any_flag].customer_id))
    return out


def validate(split: str = "val", spec_path: Path = FZ.SPEC, out_dir: Path = DIR, strict: bool = True) -> dict:
    result = out_dir / f"validation_v1{'' if split == 'val' else '_' + split}.json"
    if result.exists():
        raise SystemExit(f"{result} exists: version 1 of 3 is used; never rerun")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    check_frozen(spec, strict)
    setup(split)
    out_dir.mkdir(parents=True, exist_ok=True)
    res = dict(label=config.SYNTHETIC_LABEL, version="1 of 3", split=split, spec_sha256=FZ.sha_abs(spec_path), engine_code_hash=E.code_hash(),
               question="E2: detection within 60 days AFTER onset; NOT early prediction", banks={})
    vec = {b: {"S0": {}, "K1_G": {}, "K1_G|noWR": {}} for b in BANKS}
    for b in BANKS:
        s0 = {r: P7.load_flags(b, r, "WASHEEJ warning") for r in REGIMES}
        res["banks"][b] = {"S0": {}, "K1_G": {}, "K1_G|noWR": {}}
        for r in REGIMES:
            m, v = S.evaluate2(s0[r], b, r)
            res["banks"][b]["S0"][r], vec[b]["S0"][r] = m, v
            for key, var in (("K1_G", "full"), ("K1_G|noWR", "noWR")):
                own = fires(spec["banks"][b][var], b, r, split)
                m, v = S.evaluate2(S.added(s0[r], own), b, r)
                res["banks"][b][key][r], vec[b][key][r] = m, v
        print(b, "central det60", res["banks"][b]["S0"]["central"]["det60"]["k"], "->", res["banks"][b]["K1_G"]["central"]["det60"]["k"],
              "| stress FP", res["banks"][b]["S0"]["central"]["stress_fp"]["k"], "->", res["banks"][b]["K1_G"]["central"]["stress_fp"]["k"], flush=True)
    res["decision"] = decide({b: {k: {"central": v["central"]} for k, v in vec[b].items()} for b in BANKS}, res)
    result.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    with open(out_dir / f"validation_v1{'' if split == 'val' else '_' + split}_vectors.pkl", "wb") as fh:
        pickle.dump(vec, fh)
    print("decision:", res["decision"]["reading"], res["decision"]["rules"], flush=True)
    return res


def baselines(split: str = "val", out_dir: Path = DIR) -> None:
    """Fixed baselines on the same copies. Computed AFTER the decision; never touches the validation result."""
    setup(split)
    if not (out_dir / "validation_v1.json").exists():
        raise SystemExit("validate first")
    out, vec = dict(label=config.SYNTHETIC_LABEL, note="computed after the validation decision; not part of it", banks={}), {}
    for b in BANKS:
        out["banks"][b], vec[b] = {}, {}
        for s in P7.BASELINES:
            out["banks"][b][s], vec[b][s] = S.evaluate2(P7.load_flags(b, "central", s), b, "central")
        g = pd.concat([P7.gregorian_fires(b, "central", i) for i in SEEDN[split]], ignore_index=True)
        out["banks"][b]["B2 Gregorian-only"], vec[b]["B2 Gregorian-only"] = S.evaluate2(g, b, "central")
        print(b, {k: (x["det60"]["k"], x["stress_fp"]["k"]) for k, x in out["banks"][b].items()}, flush=True)
    (out_dir / "validation_baselines.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    with open(out_dir / "validation_baselines_vectors.pkl", "wb") as fh:
        pickle.dump(vec, fh)


def dry_run() -> None:
    """The same code on development data (in-sample) with a scratch spec: a check that the code runs, nothing more."""
    scratch = config.RESULTS / "stage2" / "dry_run"
    scratch.mkdir(parents=True, exist_ok=True)
    spec = scratch / "frozen_candidates.json"
    validate("dev", spec, scratch, strict=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("generate", "copies", "score", "validate", "baselines", "dry-run"))
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    {"generate": lambda: generate(a.workers), "copies": copies, "score": lambda: score(a.workers),
     "validate": lambda: validate("val"), "baselines": lambda: baselines("val"), "dry-run": dry_run}[a.cmd]()

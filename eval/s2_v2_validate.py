"""Program Stage 2 E2 V2: independent validation of the frozen V2 candidate (V1's LightGBM models at a conservative operating point). SYNTHETIC DATA ONLY.
Frozen file: deliverables/program_stage2/frozen_candidates_v2.json. Criteria are the ORIGINAL three rules, unchanged.

  python -m eval.s2_v2_validate copies|score [--workers 1]|validate|baselines|dry-run      (only after the user's approval and generation of seeds 82007-82009)

Version 2 of the three allowed validation versions. `validate` refuses to run twice. This file is part of the V2 frozen set (hashed); it is not edited after the freeze.
Nothing is fitted or tuned on validation data; the models are V1's frozen model files (same bytes, same SHA-256), the thresholds are fixed in the frozen file.
"""
from __future__ import annotations

import argparse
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
from eval import s2_select as SEL
from eval import s2_v2_seeds as SD
from washeej import config

BANKS, REGIMES = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable")
DIR = config.RESULTS / "stage2" / "validation_v2"
SEEDN = {"val": (7, 8, 9), "dev": (1, 2, 3)}
FP_ALLOWANCE = 0.005
RESULT_NAME = "validation_v2"


def names(split: str) -> list[str]:
    return [f"p6v4_{b}_{r}_{split}{i}" for b in BANKS for r in REGIMES for i in SEEDN[split]]


def fr(n: str) -> str:
    return f"p7fr_{n}"


def setup(split: str) -> None:
    P7.SPLIT, P7.SEEDS = split, SEEDN[split]
    P7.CACHE = config.RESULTS / "stage2" / "p7_features"


def copies() -> None:
    for n in names("val"):
        if not (config.SYNTH / fr(n) / "meta" / "first_release.json").exists():
            H.first_release(config.SYNTH / n, config.SYNTH / fr(n))
        print("built", fr(n), flush=True)


def _score(n: str) -> str:
    E.load_scored(n)
    return n


def score(workers: int = 1) -> None:
    todo = [fr(n) for n in names("val") if not E.cache_ready(fr(n))]
    print(f"code hash {E.code_hash()}; {len(todo)} to score", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for n in ex.map(_score, todo):
            print("scored", n, flush=True)


def check_frozen(spec: dict, strict: bool) -> None:
    assert spec["engine_code_hash"] == E.code_hash(), "the engine code changed since the freeze"
    if strict:
        bad = [p for p, h in spec["code_sha256"].items() if FZ.sha(p) != h]
        assert not bad, f"files changed since the freeze: {bad}"
    for b, vs in spec["banks"].items():
        for v, s in vs.items():
            assert FZ.sha_abs(config.ROOT / s["model_file"]) == s["model_sha256"], f"model file changed: {s['model_file']}"


def rows_for(b: str, r: str, i: int, split: str) -> pd.DataFrame:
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
        out.append(d.loc[bst.predict(d[s["columns"]]) >= s["threshold"], ["customer_id", "month"]])
    return P4.suppress3(pd.concat(out, ignore_index=True))


def decide(vec: dict) -> dict:
    rng = np.random.default_rng(20261206)
    s0, cand, abl = (SEL.pooled_vec(vec, k) for k in ("S0", "V2", "V2|noWR"))
    g, ga = SEL.gain(cand, s0, "det60", rng), SEL.gain(abl, s0, "det60", rng)
    out = dict(pooled=g, ablation_pooled=ga, by_bank={})
    for b in BANKS:
        sb, cb = s0[s0.bank == b], cand[cand.bank == b]
        gb = SEL.gain(cb, sb, "det60", rng)
        st = lambda v: v[v.role.isin(["healthy", "recovery"])].set_index("customer_id").any_flag.astype(float)
        a, c = st(sb), st(cb)
        d = (c.reindex(a.index) - a).to_numpy()
        out["by_bank"][b] = dict(decliners=dict(n=gb["n"], s0=gb["k_s0"], candidate=gb["k_system"], gain=gb["gain"], ci95=gb["ci95"]),
                                 stress_set=dict(n=int(len(a)), s0_warned=int(a.sum()), candidate_warned=int(c.reindex(a.index).sum()), diff_points=float(100 * d.mean()),
                                                 ci95_points=[100 * x for x in SEL.boot_ci(d, rng)], within_allowance=bool(d.mean() <= FP_ALLOWANCE + 1e-9)),
                                 ablation_gain=SEL.gain(abl[abl.bank == b], sb, "det60", rng)["gain"])
    rules = dict(rule_1=bool(g["gain"] >= 0.03 and g["ci95"][0] > 0), rule_2=all(v["stress_set"]["within_allowance"] for v in out["by_bank"].values()),
                 rule_3=bool(g["gain"] > 0 and ga["gain"] >= 0.5 * g["gain"]))
    out |= dict(rules=rules, passes=all(rules.values()),
                reading=("E2 V2 generalised on this validation set: all three rules met" if all(rules.values()) else
                         "E2 V2 did NOT meet the frozen criteria: " + ", ".join(k for k, v in rules.items() if not v) + " not met"),
                superset_check=bool(set(cand[cand.any_flag].customer_id) >= set(s0[s0.any_flag].customer_id)))
    return out


def validate(split: str = "val", spec_path: Path = FZ.DOC / "frozen_candidates_v2.json", out_dir: Path = DIR, strict: bool = True) -> dict:
    result = out_dir / f"{RESULT_NAME}{'' if split == 'val' else '_' + split}.json"
    if result.exists():
        raise SystemExit(f"{result} exists: version 2 of 3 is used; never rerun")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    check_frozen(spec, strict)
    setup(split)
    out_dir.mkdir(parents=True, exist_ok=True)
    res = dict(label=config.SYNTHETIC_LABEL, version="2 of 3", split=split, spec_sha256=FZ.sha_abs(spec_path), engine_code_hash=E.code_hash(),
               question="E2: detection within 60 days AFTER onset; NOT early prediction", banks={})
    vec = {b: {"S0": {}, "V2": {}, "V2|noWR": {}} for b in BANKS}
    for b in BANKS:
        s0 = {r: P7.load_flags(b, r, "WASHEEJ warning") for r in REGIMES}
        res["banks"][b] = {"S0": {}, "V2": {}, "V2|noWR": {}}
        for r in REGIMES:
            m, v = S.evaluate2(s0[r], b, r)
            res["banks"][b]["S0"][r], vec[b]["S0"][r] = m, v
            for key, var in (("V2", "full"), ("V2|noWR", "noWR")):
                own = fires(spec["banks"][b][var], b, r, split)
                m, v = S.evaluate2(S.added(s0[r], own), b, r)
                res["banks"][b][key][r], vec[b][key][r] = m, v
        print(b, "central det60", res["banks"][b]["S0"]["central"]["det60"]["k"], "->", res["banks"][b]["V2"]["central"]["det60"]["k"],
              "| stress FP", res["banks"][b]["S0"]["central"]["stress_fp"]["k"], "->", res["banks"][b]["V2"]["central"]["stress_fp"]["k"], flush=True)
    res["decision"] = decide({b: {k: {"central": v["central"]} for k, v in vec[b].items()} for b in BANKS})
    result.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    with open(out_dir / f"{RESULT_NAME}{'' if split == 'val' else '_' + split}_vectors.pkl", "wb") as fh:
        pickle.dump(vec, fh)
    print("decision:", res["decision"]["reading"], res["decision"]["rules"], flush=True)
    return res


def baselines(split: str = "val", out_dir: Path = DIR) -> None:
    """Fixed baselines on the same copies, AFTER the decision; never touches the validation result."""
    setup(split)
    if not (out_dir / f"{RESULT_NAME}.json").exists():
        raise SystemExit("validate first")
    out = dict(label=config.SYNTHETIC_LABEL, note="computed after the validation decision; not part of it", banks={})
    for b in BANKS:
        out["banks"][b] = {s: S.evaluate2(P7.load_flags(b, "central", s), b, "central")[0] for s in P7.BASELINES}
        g = pd.concat([P7.gregorian_fires(b, "central", i) for i in SEEDN[split]], ignore_index=True)
        out["banks"][b]["B2 Gregorian-only"] = S.evaluate2(g, b, "central")[0]
    (out_dir / "validation_v2_baselines.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


def dry_run() -> None:
    """The same code on DEVELOPMENT data (in-sample, scratch spec): a code check, never a result."""
    scratch = config.RESULTS / "stage2" / "v2" / "dry_run"
    validate("dev", scratch / "frozen_candidates_v2.json", scratch, strict=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("copies", "score", "validate", "baselines", "dry-run"))
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    {"copies": copies, "score": lambda: score(a.workers), "validate": lambda: validate("val"), "baselines": lambda: baselines("val"), "dry-run": dry_run}[a.cmd]()

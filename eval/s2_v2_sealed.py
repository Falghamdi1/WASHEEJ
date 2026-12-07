"""Program Stage 2 (Amendment A4): the gated runner for the sealed test of the frozen E2-V2 candidate. SYNTHETIC DATA ONLY.

Seeds 83005-83008, banks A-E, three regimes, delivery=False: 60 datasets `p6v4_{bank}_{regime}_test{5..8}` (20 customer populations; the regimes of one bank and seed share customers).
NOTHING in this module runs on import. Every command that creates, reads or scores sealed-test data passes `gate()` first, which refuses unless ALL hold:
  1. the V2 frozen file exists and `check_frozen(strict)` passes (engine hash, 26 hashed code files, 8 model files);
  2. `validation_v2.json` records `passes: true` and its `spec_sha256` equals the frozen file's;
  3. the separate approval marker `deliverables/program_stage2/SEALED_TEST_APPROVED.txt` exists and quotes BOTH this runner's SHA-256 and the frozen file's SHA-256
     (so the runner cannot change after the marker is written).
The marker is written by a person-approved step, never by code. Single shot: `score` refuses when `sealed_v2.json` exists; the datasets are fingerprinted before scoring.
Rules are those of protocol section 8 / A4.3, applied through the V2 `decide` (imported, not copied). Bank E is scored with bank A's frozen V2 files at bank A's thresholds and is reported apart.

  python -m eval.s2_v2_sealed list|gate|clean-incomplete [--yes]|generate|copies|fingerprint|score [--workers 1]|decide|baselines|supplementary
  python -m eval.s2_v2_sealed dry-run                  code check on DEVELOPMENT data with a scratch spec (needs no gate; a code check, never a result)
  python -m eval.s2_v2_sealed schema-check --from DIR  structure-only check on ONE consumed Phase 7 bank E dataset; prints no metric and stores nothing
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import shutil
import sys
import tempfile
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
from eval import s2_seeds as S1
from eval import s2_v2_seeds as SD
from eval import s2_v2_validate as V
from washeej import config

SEEDS = (83005, 83006, 83007, 83008)
NUMS = (5, 6, 7, 8)
BANKS = ("a", "b", "c", "d", "e")
GATED_BANKS = ("a", "b", "c", "d")
REGIMES = ("pessimistic", "central", "favourable")
DOC = config.ROOT / "deliverables" / "program_stage2"
FROZEN_V2 = SD.FROZEN_V2
PASS_RECORD = config.RESULTS / "stage2" / "validation_v2" / "validation_v2.json"
MARKER = DOC / "SEALED_TEST_APPROVED.txt"
OUT = config.RESULTS / "stage2" / "sealed_v2"
RESULT = OUT / "sealed_v2.json"
VECTORS = OUT / "sealed_v2_vectors.pkl"
FINGERPRINT = OUT / "sealed_v2_fingerprint.json"
RUNNER = "eval/s2_v2_sealed.py"


def names() -> list[str]:
    return [f"p6v4_{b}_{r}_test{n}" for b in BANKS for r in REGIMES for n in NUMS]


def fr(n: str) -> str:
    return f"p7fr_{n}"


def model_bank(b: str) -> str:
    return "a" if b == "e" else b                      # bank E (unseen schema): bank A's frozen files and thresholds, nothing re-matched (protocol 6, A4.3)


def guard_seed(seed: int) -> int:
    if seed not in SEEDS:
        raise ValueError(f"seed {seed} is not a sealed-test seed (83005-83008)")
    if seed in S1.USED or seed in SD.USED2:
        raise ValueError(f"seed {seed} was used")
    return seed


def jobs() -> list[tuple]:
    return [(f"p6v4_{b}_{r}_test{n}", guard_seed(s), b, r) for b in BANKS for r in REGIMES for n, s in zip(NUMS, SEEDS)]


def runner_sha() -> str:
    return FZ.sha(RUNNER)


def gate(strict: bool = True) -> dict:
    """Refuse unless all three A4.4 conditions hold. Returns the frozen spec."""
    if not FROZEN_V2.exists():
        raise SystemExit(f"refused: the V2 frozen file is missing ({FROZEN_V2})")
    spec = json.loads(FROZEN_V2.read_text(encoding="utf-8"))
    V.check_frozen(spec, strict)
    spec_sha = FZ.sha_abs(FROZEN_V2)
    if not PASS_RECORD.exists():
        raise SystemExit("refused: no validation V2 record")
    rec = json.loads(PASS_RECORD.read_text(encoding="utf-8"))
    if not rec.get("decision", {}).get("passes") or rec.get("spec_sha256") != spec_sha:
        raise SystemExit("refused: validation V2 is not a recorded pass of this frozen file")
    if not MARKER.exists():
        raise SystemExit(f"refused: no sealed-test approval marker ({MARKER})")
    text = MARKER.read_text(encoding="utf-8")
    if runner_sha() not in text or spec_sha not in text:
        raise SystemExit("refused: the marker does not quote this runner's SHA-256 and the frozen file's SHA-256 (the runner changed after approval, or the marker is wrong)")
    return spec


def clean_incomplete(yes: bool) -> None:
    """Dataset directories of THIS run without v3_config.json are incomplete (A4.6). Listed; removed only with --yes; the removal is logged."""
    bad = [config.SYNTH / n for n in names() if (config.SYNTH / n).exists() and not (config.SYNTH / n / "meta" / "v3_config.json").exists()]
    for d in bad:
        print("incomplete:", d)
    if bad and yes:
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / "removed_incomplete.log", "a", encoding="utf-8") as fh:
            for d in bad:
                shutil.rmtree(d)
                fh.write(f"removed incomplete {d.name}\n")
        print("removed", len(bad))


def _one(job: tuple) -> str:
    name, seed, bank, regime = job
    from simgen.generator_v4 import V4Config, generate_v4
    if (config.SYNTH / name / "meta" / "v3_config.json").exists():
        return f"{name} exists, kept"
    man = generate_v4(name, seed, V4Config(bank=bank, regime=regime, split="test"), delivery=False)
    return f"{name} {man['status']}"


def generate(workers: int = 1) -> None:
    gate()
    with ProcessPoolExecutor(workers) as ex:
        for msg in ex.map(_one, jobs()):
            print(msg, flush=True)


def setup(split: str, nums: tuple) -> None:
    P7.SPLIT, P7.SEEDS = split, nums
    P7.CACHE = config.RESULTS / "stage2" / "p7_features"


def copies() -> None:
    gate()
    for n in names():
        if not (config.SYNTH / fr(n) / "meta" / "first_release.json").exists():
            H.first_release(config.SYNTH / n, config.SYNTH / fr(n))
        print("built", fr(n), flush=True)


def _fp_of(n: str) -> str:
    d, h = config.SYNTH / n, hashlib.sha256()
    for p in ("hidden/v3_truth_hidden.parquet", "public/monthly.parquet", "events/coverage.parquet"):
        h.update((d / p).read_bytes())
    return h.hexdigest()


def fingerprint() -> None:
    gate()
    if FINGERPRINT.exists():
        raise SystemExit("fingerprint exists; never rewritten")
    OUT.mkdir(parents=True, exist_ok=True)
    FINGERPRINT.write_text(json.dumps({n: _fp_of(n) for n in names()}, indent=1), encoding="utf-8")
    print("fingerprinted", len(names()))


def _verify_fingerprint() -> None:
    if not FINGERPRINT.exists():
        raise SystemExit("refused: fingerprint the datasets before scoring")
    fp = json.loads(FINGERPRINT.read_text(encoding="utf-8"))
    bad = [n for n in names() if fp.get(n) != _fp_of(n)]
    if bad:
        raise SystemExit(f"refused: datasets changed since the fingerprint: {bad[:3]}")


def _score(n: str) -> str:
    E.load_scored(n)
    return n


def score(workers: int = 1) -> None:
    gate()
    _verify_fingerprint()
    todo = [fr(n) for n in names() if not E.cache_ready(fr(n))]
    print(f"code hash {E.code_hash()}; {len(todo)} to score", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for n in ex.map(_score, todo):
            print("scored", n, flush=True)


def rows_for(b: str, r: str, num: int, split: str) -> pd.DataFrame:
    n = f"p6v4_{b}_{r}_{split}{num}"
    ft = S2.table(n, fr(n), model_bank(b))
    df = ft[ft.received & (ft.mi >= P7.MIN_HISTORY)].copy()
    df["customer_id"] = fr(n) + ":" + df.customer_id
    return df.reset_index(drop=True)


def fires(spec: dict, variant: str, b: str, r: str, split: str, nums: tuple, sink: list | None = None) -> pd.DataFrame:
    s = spec["banks"][model_bank(b)][variant]
    bst = lgb.Booster(model_file=str(config.ROOT / s["model_file"]))
    out = []
    for i in nums:
        d = rows_for(b, r, i, split)
        p = bst.predict(d[s["columns"]])
        if sink is not None:                                         # preserve the raw scores (output only; the decision never reads them)
            sink.append(d[["customer_id", "month"]].assign(score=p, bank=b, regime=r, variant=variant, threshold=s["threshold"]))
        out.append(d.loc[p >= s["threshold"], ["customer_id", "month"]])
    return P4.suppress3(pd.concat(out, ignore_index=True))


def evaluate_all(spec: dict, split: str, nums: tuple, banks: tuple, sink: list | None = None) -> tuple[dict, dict]:
    """The single evaluation: S0, V2 and V2|noWR per bank and regime (the validation V2 procedure, with the split and seed numbers as parameters)."""
    setup(split, nums)
    res = {b: {"S0": {}, "V2": {}, "V2|noWR": {}} for b in banks}
    vec = {b: {"S0": {}, "V2": {}, "V2|noWR": {}} for b in banks}
    for b in banks:
        s0 = {r: P7.load_flags(b, r, "WASHEEJ warning") for r in REGIMES}
        for r in REGIMES:
            m, v = S.evaluate2(s0[r], b, r)
            res[b]["S0"][r], vec[b]["S0"][r] = m, v
            for key, var in (("V2", "full"), ("V2|noWR", "noWR")):
                own = fires(spec, var, b, r, split, nums, sink)
                m, v = S.evaluate2(S.added(s0[r], own), b, r)
                res[b][key][r], vec[b][key][r] = m, v
        print(b, "central det60", res[b]["S0"]["central"]["det60"]["k"], "->", res[b]["V2"]["central"]["det60"]["k"],
              "| stress", res[b]["S0"]["central"]["stress_fp"]["k"], "->", res[b]["V2"]["central"]["stress_fp"]["k"], flush=True)
    return res, vec


def decide_all(vec: dict) -> dict:
    gated = {b: {k: {"central": v["central"]} for k, v in vec[b].items()} for b in GATED_BANKS if b in vec}
    out = V.decide(gated)                                            # rules of section 8 on banks A-D, central, pooled (unchanged V2 decide)
    if "e" in vec:
        s0, c = vec["e"]["S0"]["central"], vec["e"]["V2"]["central"]
        dd = lambda x: x[x.role == "decline"].set_index("customer_id").det60
        st = lambda x: x[x.role.isin(["healthy", "recovery"])].set_index("customer_id").any_flag
        out["bank_e_reported_apart"] = dict(
            decliners=dict(n=int(len(dd(s0))), s0=int(dd(s0).sum()), v2=int(dd(c).reindex(dd(s0).index).sum())),
            stress_set=dict(n=int(len(st(s0))), s0=int(st(s0).sum()), v2=int(st(c).reindex(st(s0).index).sum())),
            note="scored with bank A's frozen V2 files; not part of the decision (protocol 6, Phase 7)")
    return out


def decide() -> dict:
    """Scored ONCE. Refuses to rerun. Opens no per-record output before the decision."""
    gate()
    if RESULT.exists():
        raise SystemExit(f"{RESULT} exists: the sealed test is scored once; never rerun")
    _verify_fingerprint()
    spec = json.loads(FROZEN_V2.read_text(encoding="utf-8"))
    sink: list = []
    res_b, vec = evaluate_all(spec, "test", NUMS, BANKS, sink)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat(sink, ignore_index=True).to_parquet(OUT / "sealed_v2_predictions.parquet", index=False)     # raw V2 scores, kept before the result file
    res = dict(label=config.SYNTHETIC_LABEL, split="sealed test (seeds 83005-83008), E2-V2:V2-G", spec_sha256=FZ.sha_abs(FROZEN_V2), runner_sha256=runner_sha(),
               engine_code_hash=E.code_hash(), question="E2: detection within 60 days AFTER onset; NOT early prediction", banks=res_b,
               decision=decide_all(vec))
    OUT.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    with open(VECTORS, "wb") as fh:
        pickle.dump(vec, fh)
    print("decision:", res["decision"]["reading"], res["decision"]["rules"], flush=True)
    return res


def baselines() -> None:
    """Fixed baselines AFTER the decision; never touches the result."""
    gate()
    if not RESULT.exists():
        raise SystemExit("decide first")
    setup("test", NUMS)
    out = dict(label=config.SYNTHETIC_LABEL, note="computed after the sealed decision; not part of it", banks={})
    for b in BANKS:
        out["banks"][b] = {s: S.evaluate2(P7.load_flags(b, "central", s), b, "central")[0] for s in P7.BASELINES}
        g = pd.concat([P7.gregorian_fires(b, "central", i) for i in NUMS], ignore_index=True)
        out["banks"][b]["B2 Gregorian-only"] = S.evaluate2(g, b, "central")[0]
    (OUT / "sealed_v2_baselines.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


def supplementary() -> None:
    """Declared in A4.3, non-gating: exact (Clopper-Pearson) per-bank intervals for the stress-set increase and a cell-level bootstrap of the pooled gain. After the decision."""
    from scipy.stats import beta
    if not RESULT.exists():
        raise SystemExit("decide first")
    vec = pickle.load(open(VECTORS, "rb"))
    rows = []
    for b in BANKS:
        s0, v2 = vec[b]["S0"]["central"], vec[b]["V2"]["central"]
        for df in (s0, v2):
            df["ds"] = df.customer_id.str.split(":").str[0]
        for ds in sorted(s0.ds.unique()):
            a, c = s0[s0.ds == ds], v2[v2.ds == ds]
            da = a[a.role == "decline"].set_index("customer_id").det60
            dc = c[c.role == "decline"].set_index("customer_id").det60.reindex(da.index)
            sa = a[a.role.isin(["healthy", "recovery"])].set_index("customer_id").any_flag
            sc = c[c.role.isin(["healthy", "recovery"])].set_index("customer_id").any_flag.reindex(sa.index)
            rows.append(dict(bank=b, ds=ds, n_dec=len(da), s0=int(da.sum()), v2=int(dc.sum()), n_st=len(sa), added=int(sc.sum() - sa.sum())))
    t = pd.DataFrame(rows)
    out = dict(note="supplementary, non-gating (A4.3)", cells=t.to_dict("records"), by_bank={})
    for b, g in t.groupby("bank"):
        k, n = int(g.added.sum()), int(g.n_st.sum())
        out["by_bank"][b] = dict(added=k, n=n, pts=100 * k / n, exact95_pts=[100 * (beta.ppf(0.025, k, n - k + 1) if k else 0.0), 100 * beta.ppf(0.975, k + 1, n - k)])
    g = t[t.bank.isin(GATED_BANKS)].reset_index(drop=True)
    rng = np.random.default_rng(20261206)
    bs = [100 * (g.iloc[i].v2.sum() - g.iloc[i].s0.sum()) / g.iloc[i].n_dec.sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(2000))]
    out["pooled_gain_cell_bootstrap_pts"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    (OUT / "sealed_v2_supplementary.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


def dry_run() -> None:
    """The same evaluation code on DEVELOPMENT data (banks A-D, in-sample, scratch spec). A code check, never a result; reads no sealed-test data and needs no gate."""
    scratch = config.RESULTS / "stage2" / "sealed_v2" / "dry_run"
    spec = json.loads(FROZEN_V2.read_text(encoding="utf-8"))
    V.check_frozen(spec, False)
    sink: list = []
    res, vec = evaluate_all(spec, "dev", (1, 2, 3), GATED_BANKS, sink)
    d = decide_all(vec)
    scratch.mkdir(parents=True, exist_ok=True)
    pd.concat(sink, ignore_index=True).to_parquet(scratch / "dry_run_predictions.parquet", index=False)
    (scratch / "dry_run_decision.json").write_text(json.dumps(d, indent=1, default=float), encoding="utf-8")
    print("dry-run complete (development data, code check only):", d["rules"])


def schema_check(src: Path) -> None:
    """Structure-only check of the bank E code path on ONE consumed Phase 7 bank E dataset. Prints no metric and stores nothing (feature cache in a temporary directory)."""
    spec = json.loads(FROZEN_V2.read_text(encoding="utf-8"))
    name = src.name
    fr_dir = src.parent / fr(name)
    tmp = Path(tempfile.mkdtemp(prefix="s2_schema_check_"))
    old_synth, old_out = config.SYNTH, S2.OUT
    try:
        config.SYNTH, S2.OUT = src.parent, tmp                       # read-only use of the consumed dataset; cache goes to the temp folder
        if not fr_dir.exists():
            raise SystemExit(f"no first-release copy {fr_dir}; not creating one")
        ft = S2.table(name, fr(name), "a")                           # bank E is scored with bank A's columns
        for var in ("full", "noWR"):
            s = spec["banks"]["a"][var]
            missing = [c for c in s["columns"] if c not in ft.columns]
            assert not missing, f"bank E table lacks columns {missing}"
            bst = lgb.Booster(model_file=str(config.ROOT / s["model_file"]))
            d = ft[ft.received & (ft.mi >= P7.MIN_HISTORY)]
            p = bst.predict(d[s["columns"]])
            assert len(p) == len(d) and np.isfinite(p).all(), "predictions are not finite"
        print(f"schema check OK on {name}: {len(ft.columns)} columns, all model columns present, predictions finite for both variants (no metric printed, nothing stored)")
    finally:
        config.SYNTH, S2.OUT = old_synth, old_out
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("list", "gate", "clean-incomplete", "generate", "copies", "fingerprint", "score", "decide", "baselines", "supplementary", "dry-run", "schema-check"))
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--from", dest="src", default=None)
    a = ap.parse_args()
    if a.cmd == "list":
        print(len(names()), "datasets;", names()[:2], "...", jobs()[0])
    elif a.cmd == "gate":
        gate(); print("gate passed")
    elif a.cmd == "clean-incomplete":
        gate(); clean_incomplete(a.yes)
    elif a.cmd == "schema-check":
        schema_check(Path(a.src))
    else:
        {"generate": lambda: generate(a.workers), "copies": copies, "fingerprint": fingerprint, "score": lambda: score(a.workers), "decide": decide,
         "baselines": baselines, "supplementary": supplementary, "dry-run": dry_run}[a.cmd]()

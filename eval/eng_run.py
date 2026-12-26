"""Digital engagement experiment: DEVELOPMENT run (docs/platform/07_Engagement_Experiment_Protocol.md, approved 26 Dec 2026).
SYNTHETIC DATA ONLY. Development seeds 81001-81003, banks A, C and D, central regime. No validation data are read or generated here.

  python -m eval.eng_run build                   session columns for every dataset and world (one dataset at a time)
  python -m eval.eng_run scores --bank a         out-of-fold scores of every run (needs `build`)
  python -m eval.eng_run swaps --bank a          the 20 swapped repeats of the central and null worlds
  python -m eval.eng_run reproduce               check 6: the stored V2-G development scores and results are reproduced
  python -m eval.eng_run decide                  common allowance, controls, pass rules and the reported figures

Runs: A = banking columns without the generator's monthly logins; B = A + session columns; BM = A + monthly totals of the same
sessions; S = session columns only. Models are fitted leaving the scored seed out; thresholds are matched on the other two seeds'
out-of-fold scores (the Stage 2 V2 method, eval/s2_v2_dev.py, whose functions are used unchanged).
Labels (Amendment D1 / EN-D1) go to a training-only table with a manifest BEFORE any fit; they are never a feature.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, early_stopping

from eval import early_eval as E
from eval import eng_features as F
from eval import eng_seeds as SD
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import phase4_candidates as P4
from eval import s2_dev as S
from eval import s2_features as S2
from eval import s2_labels as L
from eval import s2_models as M
from eval import s2_v2_dev as V
from washeej import config

BANKS, SEEDS = SD.BANKS, (1, 2, 3)
OUT = config.RESULTS / "engagement"
SEED, BOOT, SWAPS = 20261225, 2000, 20
DROPPED = ("logins_ratio", "users_ratio")
BETAS, LEAVES = V.BETAS, 7                                      # leaves: frozen V2-G value, 7 in every bank (checked in `leaves`)
REFIT = ("null", "weak", "central", "strong", "few_central", "few_strong")
STRESSED = ("poor_feed", "more_harmless")                      # scored with the central world's models and thresholds
BAR, CONTROL, CAP, CAP_HARMLESS = 3.0, 1.0, 0.5, 1.0
MIN_HISTORY = P7.MIN_HISTORY
STAGE2 = {"a": dict(decliners=(101, 120), healthy_warned=(1639, 1643)), "c": dict(decliners=(181, 214), healthy_warned=(2180, 2183)),
          "d": dict(decliners=(172, 220), healthy_warned=(1432, 1435))}          # docs/program/11_Stage2_E2_Model_Comparison.md section 5


def say(*a):
    print(*a, flush=True)


def code_hashes() -> dict:
    """The code that produced a result (it may not be committed yet, so HEAD alone is not a record). Line endings are normalised."""
    files = ("simgen/engagement.py", "eval/eng_features.py", "eval/eng_run.py", "eval/eng_seeds.py", "tests/test_eng_experiment.py")
    return {f: hashlib.sha256((config.ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in files}


def leaves(b: str) -> int:
    f = json.loads((config.ROOT / "deliverables" / "program_stage2" / "frozen_candidates_v2.json").read_text(encoding="utf-8"))
    return int(f["banks"][b]["full"]["lightgbm_leaves"])


def arm_columns(bank: str, arm: str) -> list[str]:
    bank_cols = [c for c in S2.columns(bank) if c not in DROPPED]
    return {"A": bank_cols, "B": bank_cols + list(F.SESSION), "BM": bank_cols + list(F.MONTHLY), "S": list(F.SESSION)}[arm]


# ===================================================================================== data
def feature_path(b: str, i: int, world: str):
    return OUT / "features" / world / f"{P7.src(b, 'central', i)}.parquet"


def build() -> None:
    from simgen import engagement as G
    for b in BANKS:
        for i in SEEDS:
            for world in G.WORLDS:
                p = feature_path(b, i, world)
                if p.exists():
                    continue
                r = G.from_dataset(P7.src(b, "central", i), world)
                months = pd.date_range(r.days[0], r.days[-1], freq="MS")[MIN_HISTORY:]
                x = F.columns(r, months + pd.offsets.MonthBegin(1)).assign(month=lambda d: d.A - pd.offsets.MonthBegin(1)).drop(columns="A")
                x = x.merge(F.monthly_columns(r), on=["customer_id", "month"], how="left")
                p.parent.mkdir(parents=True, exist_ok=True)
                r.events.to_parquet(p.with_suffix(".simulator.parquet"), index=False)       # evaluation only: who had a harmless fall
                x.to_parquet(p, index=False)
                if (b, i, world) == ("a", 1, "central"):                                    # the one example of raw records that is kept
                    ex = config.SYNTH / "_engagement" / P7.src(b, "central", i)
                    ex.mkdir(parents=True, exist_ok=True)
                    G.session_rows(r).to_parquet(ex / "sessions.parquet", index=False)
                    G.coverage_rows(r).to_parquet(ex / "session_coverage.parquet", index=False)
                say("built", world, p.name, "sessions", int(r.counts.sum()))


def load_bank(b: str) -> dict:
    """{seed: eligible rows with labels}. Session columns are joined later, per world."""
    lab_dir = OUT / "labels"
    lab_dir.mkdir(parents=True, exist_ok=True)
    D, names = {}, []
    for i in SEEDS:
        src, fr = P7.src(b, "central", i), P7.fr(b, "central", i)
        ft, t = S2.table(src, fr, b), L.truth(fr)
        lab = L.label_table(ft, t)
        lab.to_parquet(lab_dir / f"{fr}.parquet", index=False)
        names.append(fr)
        df = ft[ft.received & (ft.mi >= MIN_HISTORY)].merge(lab.drop(columns="role"), on=["customer_id", "month"], how="left")
        cu = pd.read_parquet(config.SYNTH / fr / "public" / "customers.parquet", columns=["customer_id", "size_band"])
        D[i] = df.merge(cu, on="customer_id", how="left").assign(raw_id=lambda x: x.customer_id, customer_id=lambda x: fr + ":" + x.customer_id, dataset=fr).reset_index(drop=True)
    (lab_dir / f"manifest_{b}.json").write_text(json.dumps(L.manifest(names, S._git()) | dict(protocol="docs/platform/07_Engagement_Experiment_Protocol.md (EN-D1)", code_sha256=code_hashes()), indent=1), encoding="utf-8")
    return D


def with_sessions(df: pd.DataFrame, b: str, i: int, world: str, swap: int | None = None) -> pd.DataFrame:
    x = pd.read_parquet(feature_path(b, i, world))
    if swap is not None:                                        # each customer gets the session columns of another customer of the same bank, seed and size
        size = df.drop_duplicates("raw_id").set_index("raw_id").size_band
        rng, to = np.random.default_rng([SEED, SD.BANKS.index(b), i, swap]), {}
        for _, g in size.groupby(size):
            ids = rng.permutation(np.sort(g.index.to_numpy()))
            to |= dict(zip(ids, np.roll(ids, 1)))
        x = x[x.customer_id.isin(to)].assign(customer_id=lambda d: d.customer_id.map(to))
    out = df.merge(x, left_on=["raw_id", "month"], right_on=["customer_id", "month"], how="left", suffixes=("", "_s")).drop(columns="customer_id_s")
    assert len(out) == len(df)
    return out


# ===================================================================================== models
def fit(tr: pd.DataFrame, cols: list[str], n_leaves: int, seed: int = SEED) -> LGBMClassifier:
    """eval.s2_models.fit_lgbm with the seed as an argument; every other setting is the frozen V2-G one."""
    tr = tr[tr.y_e2.notna()].reset_index(drop=True)
    y, stop = tr.y_e2.to_numpy(int), M.time_split(tr.month, tr.dataset)
    m = LGBMClassifier(objective="binary", learning_rate=0.05, num_leaves=n_leaves, min_child_samples=200, colsample_bytree=0.8, reg_lambda=1.0,
                       n_estimators=1000, deterministic=True, force_row_wise=True, n_jobs=1, random_state=seed,
                       monotone_constraints=[M.MONOTONE.get(c, 0) for c in cols], verbose=-1)
    return m.fit(tr.loc[~stop, cols], y[~stop], eval_X=tr.loc[stop, cols], eval_y=y[stop], callbacks=[early_stopping(50, verbose=False)])


def reproduce_v2g(b: str, seeds=SEEDS) -> float:
    """Check 6: the largest difference between this harness's scores on the original V2-G columns and the stored ones."""
    D = load_bank(b)
    stored = pd.read_parquet(config.RESULTS / "stage2" / "v2" / f"oof_{b}.parquet")
    worst = 0.0
    for i in seeds:
        cols = [c for c in S2.columns(b) if c in D[i].columns]
        m = fit(pd.concat([D[k] for k in SEEDS if k != i], ignore_index=True), cols, leaves(b), seed=M.SEED)
        mine = D[i][["customer_id", "month"]].assign(p=M.lgbm_score(m, D[i], cols))
        x = mine.merge(stored[stored.seed == i][["customer_id", "month", "G|full"]], on=["customer_id", "month"], how="outer")
        assert x.p.notna().all() and x["G|full"].notna().all()
        worst = max(worst, float((x.p - x["G|full"]).abs().max()))
    return worst


def scores(b: str) -> pd.DataFrame:
    """One row per eligible customer-month. Columns are `run|world`. A does not depend on the world."""
    path = OUT / f"scores_{b}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    D, n = load_bank(b), leaves(b)
    base = {i: D[i][["customer_id", "month"]].assign(seed=i) for i in SEEDS}
    cols = arm_columns(b, "A")
    for i in SEEDS:
        m = fit(pd.concat([D[k] for k in SEEDS if k != i], ignore_index=True), cols, n)
        base[i]["A"] = M.lgbm_score(m, D[i], cols)
    for world in REFIT:
        W = {i: with_sessions(D[i], b, i, world) for i in SEEDS}
        for arm in (("B", "BM", "S") if world == "central" else ("B",)):
            cols = arm_columns(b, arm)
            for i in SEEDS:
                m = fit(pd.concat([W[k] for k in SEEDS if k != i], ignore_index=True), cols, n)
                base[i][f"{arm}|{world}"] = M.lgbm_score(m, W[i], cols)
                if (arm, world) == ("B", "central"):
                    for s in STRESSED:
                        base[i][f"B|{s}"] = M.lgbm_score(m, with_sessions(D[i], b, i, s), cols)
        say(b, "scored", world)
    df = pd.concat(base.values(), ignore_index=True)
    df.to_parquet(path, index=False)
    return df


def swaps(b: str) -> pd.DataFrame:
    path = OUT / f"swaps_{b}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    D, n, cols = load_bank(b), leaves(b), arm_columns(b, "B")
    base = {i: D[i][["customer_id", "month"]].assign(seed=i) for i in SEEDS}
    for world in ("central", "null"):
        for s in range(SWAPS):
            W = {i: with_sessions(D[i], b, i, world, swap=s) for i in SEEDS}
            for i in SEEDS:
                m = fit(pd.concat([W[k] for k in SEEDS if k != i], ignore_index=True), cols, n)
                base[i][f"swap{s}|{world}"] = M.lgbm_score(m, W[i], cols)
        say(b, "swapped", world)
    df = pd.concat(base.values(), ignore_index=True)
    df.to_parquet(path, index=False)
    return df


# ===================================================================================== held-out transfer
def _series(df: pd.DataFrame, col: str, i: int) -> pd.Series:
    x = df[df.seed == i]
    return pd.Series(x[col].to_numpy(), index=pd.Index(x.customer_id.to_numpy(), name="customer_id"))


def thresholds(df: pd.DataFrame, ctx: V.Ctx, col: str, beta: float) -> dict[int, float]:
    out = {}
    for i in SEEDS:
        others = [k for k in SEEDS if k != i]
        pooled = pd.concat([ctx.stress_max(k, _series(df, col, k)) for k in others])
        out[i] = H.matched_threshold(pooled, pd.concat([ctx.s0_flag(k) for k in others]), beta / 100.0)
    return out


def fires(df: pd.DataFrame, ctx: V.Ctx, col: str, thr: dict[int, float]) -> dict[int, pd.DataFrame]:
    out = {}
    for i in SEEDS:
        x = df[df.seed == i]
        own = P4.suppress3(x.loc[x[col] >= thr[i], ["customer_id", "month"]]) if np.isfinite(thr[i]) else x.iloc[0:0][["customer_id", "month"]]
        out[i] = pd.concat([ctx.seed[i]["s0"], own], ignore_index=True).drop_duplicates()
    return out


def transfer(df: pd.DataFrame, ctx: V.Ctx, col: str, beta: float, thr_from: str | None = None) -> dict[int, dict]:
    """Per held-out seed: realized rise in the stress-set share warned, and which decliners are detected within 60 days."""
    f = fires(df, ctx, col, thresholds(df, ctx, thr_from or col, beta))
    out = {}
    for i in SEEDS:
        sd = ctx.seed[i]
        warned = sd["stress"].isin(set(f[i].customer_id))
        det = ctx.det(i, f[i][f[i].customer_id.isin(set(sd["decl"].customer_id))])
        out[i] = dict(rise=100 * (warned.mean() - ctx.s0_flag(i).mean()), warned=int(warned.sum()), s0=int(ctx.s0_flag(i).sum()), n=len(warned), det=det, warned_ids=set(sd["stress"][warned]))
    return out


def paired(cells_b: list[np.ndarray], cells_a: list[np.ndarray]) -> dict:
    d = np.concatenate(cells_b).astype(float) - np.concatenate(cells_a).astype(float)
    m = d[np.random.default_rng(SEED).integers(0, len(d), (BOOT, len(d)))].mean(axis=1)
    return dict(gain_pts=100 * float(d.mean()), ci95_pts=[100 * float(np.percentile(m, q)) for q in (2.5, 97.5)], n=len(d),
                detected=int(np.concatenate(cells_b).sum()), reference=int(np.concatenate(cells_a).sum()))


def cells(T: dict) -> dict:
    r = np.array([T[b][i]["rise"] for b in BANKS for i in SEEDS])
    return dict(mean=float(r.mean()), sd=float(r.std(ddof=1)), bound=float(r.mean() + 2 * r.std(ddof=1)), worst=float(r.max()),
                by_bank={b: 100 * (sum(T[b][i]["warned"] for i in SEEDS) - sum(T[b][i]["s0"] for i in SEEDS)) / sum(T[b][i]["n"] for i in SEEDS) for b in BANKS})


def common_allowance(ok_a: dict[float, bool], ok_b: dict[float, bool]) -> float | None:
    good = [x for x in BETAS if ok_a[x] and ok_b[x]]
    return max(good) if good else None


def verdict(gain: dict, b_cells: dict, poor_gain: float, harmless_by_bank: dict) -> dict:
    """Protocol section 7. Development adds the single-cell rule."""
    r = dict(rule1=bool(gain["gain_pts"] >= BAR and gain["ci95_pts"][0] > 0), rule2=bool(max(b_cells["by_bank"].values()) <= CAP + 1e-9),
             rule3=bool(gain["gain_pts"] > 0 and poor_gain >= 0.5 * gain["gain_pts"] and max(harmless_by_bank.values()) <= CAP_HARMLESS + 1e-9),
             single_cell=bool(b_cells["worst"] <= CAP + 1e-9))
    return r | dict(passes=all(r.values()))


def control_ok(central_swaps: list[float], null_gain: float, null_swaps: list[float]) -> dict:
    c1 = float(np.mean(central_swaps)) < CONTROL
    c2 = null_gain < CONTROL or null_gain <= max(null_swaps)
    return dict(swapped_central=bool(c1), null_world=bool(c2), ok=bool(c1 and c2))


# ===================================================================================== decision and report figures
def _run_figures(b: str, f: dict) -> dict:
    return S.evaluate2(pd.concat(f.values(), ignore_index=True), b, "central")[0]


def decide() -> dict:
    df, sw, ctx = {b: scores(b) for b in BANKS}, {b: swaps(b) for b in BANKS}, {b: V.Ctx(b) for b in BANKS}
    s0 = [ctx[b].seed[i]["det_s0"] for b in BANKS for i in SEEDS]
    all_t = lambda d, col, beta, src=None: {b: transfer(d[b], ctx[b], col, beta, src) for b in BANKS}
    det = lambda T: [T[b][i]["det"] for b in BANKS for i in SEEDS]
    grid = {}
    for beta in BETAS:
        for col in ("A", "B|central"):
            T = all_t(df, col, beta)
            grid[(col, beta)] = cells(T) | dict(vs_s0=paired(det(T), s0))
    beta = common_allowance({x: grid[("A", x)]["bound"] <= CAP + 1e-9 for x in BETAS}, {x: grid[("B|central", x)]["bound"] <= CAP + 1e-9 for x in BETAS})
    res = dict(label=config.SYNTHETIC_LABEL, protocol="docs/platform/07_Engagement_Experiment_Protocol.md", head_commit=S._git(), code_sha256=code_hashes(), engine_code_hash=E.code_hash(),
               grid=[dict(run=k[0], allowance=k[1], **v) for k, v in grid.items()], common_allowance=beta)
    if beta is None:
        res["result"] = "not shown: no common allowance"
        return _save(res)
    TA = all_t(df, "A", beta)
    worlds = {}
    for col in [f"B|{w}" for w in REFIT] + ["BM|central", "S|central"]:
        T = all_t(df, col, beta)
        worlds[col] = paired(det(T), det(TA)) | dict(rise=cells(T), vs_s0=paired(det(T), s0))
    for w in STRESSED:
        T = all_t(df, f"B|{w}", beta, "B|central")
        worlds[f"B|{w}"] = paired(det(T), det(TA)) | dict(rise=cells(T), vs_s0=paired(det(T), s0))
    swapped = {w: [paired(det(all_t(sw, f"swap{s}|{w}", beta)), det(TA))["gain_pts"] for s in range(SWAPS)] for w in ("central", "null")}
    res["controls"] = control_ok(swapped["central"], worlds["B|null"]["gain_pts"], swapped["null"]) | dict(swaps=swapped)
    res["A"] = paired(det(TA), s0) | dict(rise=cells(TA))
    res["runs_against_A"] = worlds
    res["rules"] = verdict(worlds["B|central"], worlds["B|central"]["rise"], worlds["B|poor_feed"]["gain_pts"], worlds["B|more_harmless"]["rise"]["by_bank"])
    res["reported"] = report_figures(df, ctx, beta)
    res["result"] = "controls failed: stop" if not res["controls"]["ok"] else "development rules met" if res["rules"]["passes"] else "development rules not met: no validation data"
    return _save(res)


def report_figures(df: dict, ctx: dict, beta: float) -> dict:
    out = {}
    for b in BANKS:
        o, x = {}, {}
        o["S0"] = S.evaluate2(P7.load_flags(b, "central", "WASHEEJ warning"), b, "central")[0]
        for n in P7.BASELINES:
            o[n] = S.evaluate2(P7.load_flags(b, "central", n), b, "central")[0]
        o["Gregorian-only"] = S.evaluate2(pd.concat([P7.gregorian_fires(b, "central", i) for i in SEEDS], ignore_index=True), b, "central")[0]
        for col in ("A", "B|central", "BM|central", "S|central", "B|weak", "B|strong", "B|few_central", "B|few_strong"):
            f = fires(df[b], ctx[b], col, thresholds(df[b], ctx[b], col, beta))
            o[col] = _run_figures(b, f)
            x[col] = set(pd.concat(f.values()).customer_id)
        v2g = pd.read_parquet(config.RESULTS / "stage2" / "v2" / f"oof_{b}.parquet")
        o["V2-G"] = _run_figures(b, fires(v2g, ctx[b], "G|full", thresholds(v2g, ctx[b], "G|full", beta)))
        out[b] = dict(systems=o, harmless=_harmless(b, ctx[b], x), few_users=_few_users(b, df[b], ctx[b], beta), by_disengagement=_by_disengagement(b, df[b], ctx[b], beta))
    return out


def _harmless(b: str, ctx: V.Ctx, warned: dict) -> dict:
    """Healthy customers with a harmless fall in the scored years: how many each run warns."""
    ids = set()
    for i in SEEDS:
        e = pd.read_parquet(feature_path(b, i, "central").with_suffix(".simulator.parquet"))
        hit = e.harmless_days.map(lambda d: any(x >= 365 for x in d))
        ids |= {f"{P7.fr(b, 'central', i)}:{c}" for c in e.customer_id[hit]} & set(ctx.seed[i]["stress"])
    s0 = set().union(*(ctx.seed[i]["s0_cust"] for i in SEEDS))
    return dict(customers=len(ids), S0=len(ids & s0), A=len(ids & warned["A"]), B=len(ids & warned["B|central"]))


def _few_users(b: str, df: pd.DataFrame, ctx: V.Ctx, beta: float) -> dict:
    """The deciding comparison without customers whose usual number of active users is below 3."""
    TA, TB = transfer(df, ctx, "A", beta), transfer(df, ctx, "B|central", beta)
    a, c, st, w = [], [], 0, dict(S0=0, A=0, B=0)
    for i in SEEDS:
        x = pd.read_parquet(feature_path(b, i, "central"), columns=["customer_id", "usual_users"]).groupby("customer_id").usual_users.median()
        keep = (ctx.seed[i]["decl"].customer_id.str.split(":").str[1].map(x) >= 3).to_numpy()
        a.append(TA[i]["det"][keep]); c.append(TB[i]["det"][keep])
        s = ctx.seed[i]["stress"]
        s = set(s[(s.str.split(":").str[1].map(x) >= 3)])
        st += len(s)
        for k, ids in (("S0", ctx.seed[i]["s0_cust"]), ("A", TA[i]["warned_ids"]), ("B", TB[i]["warned_ids"])):
            w[k] += len(s & ids)
    return dict(n=int(sum(map(len, a))), A=int(sum(x.sum() for x in a)), B=int(sum(x.sum() for x in c)), healthy=st, healthy_warned=w)


def _by_disengagement(b: str, df: pd.DataFrame, ctx: V.Ctx, beta: float) -> dict:
    """Where B's gain over A comes from: decliners who disengage against those who do not (simulator file, reporting only)."""
    TA, TB = transfer(df, ctx, "A", beta), transfer(df, ctx, "B|central", beta)
    out = {k: dict(n=0, A=0, B=0) for k in ("disengage", "do_not")}
    for i in SEEDS:
        e = pd.read_parquet(feature_path(b, i, "central").with_suffix(".simulator.parquet"), columns=["customer_id", "disengages"]).set_index("customer_id").disengages
        hit = ctx.seed[i]["decl"].customer_id.str.split(":").str[1].map(e).to_numpy(bool)
        for k, m in (("disengage", hit), ("do_not", ~hit)):
            out[k] = dict(n=out[k]["n"] + int(m.sum()), A=out[k]["A"] + int(TA[i]["det"][m].sum()), B=out[k]["B"] + int(TB[i]["det"][m].sum()))
    return out


def reproduce_stage2(b: str) -> dict:
    """The stored V2-G scores put through THIS file's thresholds, suppression and counting, at its frozen allowance of 0.10."""
    ctx, d = V.Ctx(b), pd.read_parquet(config.RESULTS / "stage2" / "v2" / f"oof_{b}.parquet")
    T = transfer(d, ctx, "G|full", 0.10)
    return dict(decliners=(int(sum(ctx.seed[i]["det_s0"].sum() for i in SEEDS)), int(sum(T[i]["det"].sum() for i in SEEDS))),
                healthy_warned=(sum(T[i]["s0"] for i in SEEDS), sum(T[i]["warned"] for i in SEEDS)))


def _save(res: dict) -> dict:
    (OUT / "dev_results.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    say("allowance", res["common_allowance"], "|", res["result"])
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "scores", "swaps", "reproduce", "decide"))
    ap.add_argument("--bank", choices=BANKS)
    a = ap.parse_args()
    if a.cmd == "build":
        build()
    elif a.cmd in ("scores", "swaps"):
        for bank in [a.bank] if a.bank else BANKS:
            (scores if a.cmd == "scores" else swaps)(bank)
            say(a.cmd, "done", bank)
    elif a.cmd == "reproduce":
        say("largest score difference", {b: reproduce_v2g(b) for b in BANKS})
        got = {b: reproduce_stage2(b) for b in BANKS}
        say(got, "REPRODUCED" if got == STAGE2 else "MISMATCH")
        sys.exit(0 if got == STAGE2 else 1)
    else:
        decide()

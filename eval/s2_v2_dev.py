"""Program Stage 2: E2 V2 DEVELOPMENT (protocol docs/program/05_Stage2_E2_V2_Development_Protocol.md). SYNTHETIC DATA ONLY.
Development seeds 81001-81003 only; validation data are never read. V1-hashed files are not edited; this file is new.

  python -m eval.s2_v2_dev scores --bank a      out-of-fold scores of every scorer and variant (cached under stage2/v2)
  python -m eval.s2_v2_dev transfer             held-out transfer experiment, margin rule and selection -> stage2/v2/transfer_results.json
  python -m eval.s2_v2_dev reproduce            acceptance check: V1's development numbers are reproduced from the same scores
Seeds: model 20261206, bootstrap 20261206 (2,000 resamples).
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, early_stopping

from eval import early_eval as E
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import phase4_candidates as P4
from eval import s2_dev as S
from eval import s2_models as M
from washeej import config

OUT = config.RESULTS / "stage2" / "v2"
BANKS, SEEDS = S.BANKS, (1, 2, 3)
BETAS = (0.50, 0.40, 0.30, 0.25, 0.20, 0.15, 0.10, 0.05)          # points
SCORERS = ("L", "G", "GR")
VARIANTS = ("full", "noWR")
CANDS = {"V2-L": ("L", False), "V2-G": ("G", False), "V2-GR": ("GR", False), "V2-K2": ("G", True)}
ORDER = ["V2-L", "V2-G", "V2-GR", "V2-K2"]
GR = dict(num_leaves=7, min_child_samples=500, reg_lambda=10.0, n_estimators=300)
BOOT, SEED = 2000, 20261206


# ------------------------------------------------------------------------------------------------ scores
def fit_gr(f: pd.DataFrame, y, cols: list[str], stop: np.ndarray) -> LGBMClassifier:
    y = np.asarray(y)
    m = LGBMClassifier(objective="binary", learning_rate=0.05, num_leaves=GR["num_leaves"], min_child_samples=GR["min_child_samples"], colsample_bytree=0.8,
                       reg_lambda=GR["reg_lambda"], n_estimators=GR["n_estimators"], deterministic=True, force_row_wise=True, n_jobs=1, random_state=M.SEED,
                       monotone_constraints=[M.MONOTONE.get(c, 0) for c in cols], verbose=-1)
    return m.fit(f.loc[~stop, cols], y[~stop], eval_X=f.loc[stop, cols], eval_y=y[stop], callbacks=[early_stopping(50, verbose=False)])


def fit_score(kind: str, tr: pd.DataFrame, y, cols: list[str], hyper):
    if kind == "L":
        m = M.fit_lr(tr, y, cols, hyper)
        return lambda df: M.lr_score(m, df, cols)
    tr = tr.reset_index(drop=True)
    stop = M.time_split(tr.month, tr.dataset)
    m = M.fit_lgbm(tr, y, cols, hyper, stop) if kind == "G" else fit_gr(tr, y, cols, stop)
    return lambda df: M.lgbm_score(m, df, cols)


def oof_scores(b: str, D: dict | None = None) -> pd.DataFrame:
    """Central regime only (stress customers are the same in every regime). One row per scored customer-month, columns per scorer and variant."""
    path = OUT / f"oof_{b}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    D = D or S.load_bank(b)
    info = json.loads((S.OUT / f"{b}.json").read_text(encoding="utf-8"))["questions"]["e2"]["info"]
    hyper = {"L": info["L_hyper"]["value"], "G": info["G_hyper"]["value"], "GR": None}
    out = []
    for i in SEEDS:
        te = D[("central", i)]
        base = te[["customer_id", "month", "months_below_expected"]].assign(seed=i)
        tr_all = pd.concat([D[("central", k)] for k in SEEDS if k != i], ignore_index=True)
        tr, y = S._y(tr_all, "y_e2")
        for v in VARIANTS:
            cols = S.cols_for(b, te, v)
            for kind in SCORERS:
                base[f"{kind}|{v}"] = fit_score(kind, tr, y, cols, hyper[kind])(te)
        out.append(base)
    df = pd.concat(out, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return df


# ------------------------------------------------------------------------------------------------ evaluation context per bank
class Ctx:
    def __init__(self, b: str):
        self.b = b
        self.seed = {}
        for i in SEEDS:
            fr = P7.fr(b, "central", i)
            truth, _, _, _ = E._public(fr)
            truth = E.with_onset(E.prefix(truth, fr), "primary")
            s0 = E.prefix(E.load_scored(fr)["flags"]["WASHEEJ warning"][["customer_id", "month"]].drop_duplicates(), fr)
            stress = truth.customer_id[truth.role.isin(["healthy", "recovery"])]
            self.seed[i] = dict(truth=truth, decl=truth[truth.role == "decline"], stress=pd.Index(stress), s0=s0,
                                s0_cust=set(s0.customer_id), n_stress=len(stress))
            d = self.seed[i]["decl"]
            self.seed[i]["det_s0"] = self.det(i, s0[s0.customer_id.isin(set(d.customer_id))])

    def det(self, i: int, fires: pd.DataFrame) -> np.ndarray:
        """Per-decliner indicator: first warning at or before 60 days after onset (as eval.s2_dev.evaluate2 `det60`)."""
        d = self.seed[i]["decl"]
        o = E.customer_outcomes(fires[fires.customer_id.isin(set(d.customer_id))], d, E.GROUPS["v4"], None, snapshot_day=H.ASSESS_DAY[self.b], window_before=P7.WINDOW)
        return (o.set_index("customer_id").lead_days >= -60).reindex(d.customer_id).fillna(False).to_numpy()

    def stress_max(self, i: int, p: pd.Series) -> pd.Series:
        """Maximum score per stress-set customer (-inf if never scored), as eval.p7_dev.threshold."""
        return p.groupby(level=0).max().reindex(self.seed[i]["stress"]).fillna(-np.inf)

    def s0_flag(self, i: int) -> pd.Series:
        s = self.seed[i]
        return pd.Series(s["stress"].isin(s["s0_cust"]), index=s["stress"])


def customer_series(df: pd.DataFrame, col: str, seed: int, mask_k2: bool) -> pd.Series:
    x = df[df.seed == seed]
    p = np.where(x.months_below_expected.fillna(0) >= 1, x[col], -np.inf) if mask_k2 else x[col].to_numpy()
    return pd.Series(p, index=pd.Index(x.customer_id.to_numpy(), name="customer_id"))


def fires_at(df: pd.DataFrame, col: str, seed: int, mask_k2: bool, thr: float) -> pd.DataFrame:
    x = df[df.seed == seed]
    p = np.where(x.months_below_expected.fillna(0) >= 1, x[col], -np.inf) if mask_k2 else x[col].to_numpy()
    return P4.suppress3(x.loc[p >= thr, ["customer_id", "month"]])


# ------------------------------------------------------------------------------------------------ transfer experiment
def transfer_bank(b: str, scores: pd.DataFrame, ctx: Ctx) -> list[dict]:
    rows = []
    for cand, (kind, k2) in CANDS.items():
        for v in VARIANTS:
            col = f"{kind}|{v}"
            ser = {i: customer_series(scores, col, i, k2) for i in SEEDS}
            for i in SEEDS:
                others = [k for k in SEEDS if k != i]
                pooled = pd.concat([ctx.stress_max(k, ser[k]) for k in others])
                s0_pool = pd.concat([ctx.s0_flag(k) for k in others])
                held, s0h = ctx.stress_max(i, ser[i]), ctx.s0_flag(i)
                sd = ctx.seed[i]
                for beta in BETAS:
                    thr = H.matched_threshold(pooled, s0_pool, beta / 100.0)
                    new = (s0h | (held >= thr)) if np.isfinite(thr) else s0h
                    fires = fires_at(scores, col, i, k2, thr) if np.isfinite(thr) else sd["s0"].iloc[0:0]
                    both = pd.concat([sd["s0"], fires], ignore_index=True)
                    det = ctx.det(i, both[both.customer_id.isin(set(sd["decl"].customer_id))])
                    rows.append(dict(cand=cand, variant=v, beta=beta, bank=b, seed=i, thr=float(thr) if np.isfinite(thr) else None,
                                     s0_warned=int(s0h.sum()), warned=int(new.sum()), n_stress=int(len(new)),
                                     incr_pts=100.0 * float(new.mean() - s0h.mean()), n_decl=int(len(det)), det_s0=int(sd["det_s0"].sum()), det=int(det.sum()),
                                     _vec=(det.astype(np.int8).tobytes().hex(), sd["det_s0"].astype(np.int8).tobytes().hex())))
    return rows


def boot_gain(vectors: list[tuple[str, str]], rng) -> dict:
    cand = np.concatenate([np.frombuffer(bytes.fromhex(a), dtype=np.int8) for a, _ in vectors]).astype(float)
    s0 = np.concatenate([np.frombuffer(bytes.fromhex(b), dtype=np.int8) for _, b in vectors]).astype(float)
    d = cand - s0
    idx = rng.integers(0, len(d), (BOOT, len(d)))
    m = d[idx].mean(axis=1)
    return dict(gain_pts=100 * float(d.mean()), ci95_pts=[100 * float(np.percentile(m, 2.5)), 100 * float(np.percentile(m, 97.5))], n=int(len(d)),
                detected=int(cand.sum()), s0_detected=int(s0.sum()))


def summarise(rows: list[dict]) -> dict:
    df = pd.DataFrame(rows)
    rng = np.random.default_rng(SEED)
    out = {}
    for (cand, v, beta), g in df.groupby(["cand", "variant", "beta"], sort=False):
        r = g.incr_pts.to_numpy()
        gain = boot_gain(list(g._vec), rng)
        out[(cand, v, beta)] = dict(realized_mean=float(r.mean()), realized_sd=float(r.std(ddof=1)), realized_max=float(r.max()), realized_min=float(r.min()),
                                    bound_mean_plus_2sd=float(r.mean() + 2 * r.std(ddof=1)), n_values=int(len(r)),
                                    by_bank={b: dict(mean=float(x.incr_pts.mean()), max=float(x.incr_pts.max()), values=[round(float(t), 3) for t in x.incr_pts]) for b, x in g.groupby("bank")},
                                    **gain)
    return out


def select(summary: dict) -> dict:
    res = {}
    for cand in CANDS:
        ok = [b for b in BETAS if summary[(cand, "full", b)]["bound_mean_plus_2sd"] <= 0.5 + 1e-9]
        beta = max(ok) if ok else None
        e = dict(beta_star=beta)
        if beta is not None:
            f, n = summary[(cand, "full", beta)], summary[(cand, "noWR", beta)]
            e |= dict(worst_realized=f["realized_max"], gain_pts=f["gain_pts"], ci95_pts=f["ci95_pts"], gain_noWR_pts=n["gain_pts"],
                      a_beta_exists=True, b_worst_within_allowance=bool(f["realized_max"] <= 0.5 + 1e-9),
                      c_gain_at_least_3_ci_above_0=bool(f["gain_pts"] >= 3 and f["ci95_pts"][0] > 0), d_half_kept_without_wholepayer_renewals=bool(f["gain_pts"] > 0 and n["gain_pts"] >= 0.5 * f["gain_pts"]))
            e["eligible"] = bool(e["b_worst_within_allowance"] and e["c_gain_at_least_3_ci_above_0"] and e["d_half_kept_without_wholepayer_renewals"])
        else:
            e["eligible"] = False
        res[cand] = e
    elig = [c for c in ORDER if res[c]["eligible"]]
    pick = None
    if elig:
        best = max(res[c]["gain_pts"] for c in elig)
        pick = [c for c in ORDER if c in elig and res[c]["gain_pts"] >= best - 0.5][0]
    return dict(per_candidate=res, eligible=elig, selected=pick)


def v1_reference(b: str, scores: pd.DataFrame, ctx: Ctx) -> dict:
    """V1's method on the same scores: ONE threshold per bank matched at +0.5 on the pooled out-of-fold scores of all three seeds, applied to those seeds."""
    col = "G|full"
    ser = {i: customer_series(scores, col, i, False) for i in SEEDS}
    pooled = pd.concat([ctx.stress_max(i, ser[i]) for i in SEEDS])
    s0p = pd.concat([ctx.s0_flag(i) for i in SEEDS])
    thr = H.matched_threshold(pooled, s0p, 0.005)
    det = s0d = warned = s0w = 0
    per_seed = []
    for i in SEEDS:
        sd = ctx.seed[i]
        fires = fires_at(scores, col, i, False, thr)
        both = pd.concat([sd["s0"], fires], ignore_index=True)
        det += int(ctx.det(i, both).sum()); s0d += int(sd["det_s0"].sum())
        held = ctx.stress_max(i, ser[i]); s0h = ctx.s0_flag(i)
        new = s0h | (held >= thr)
        warned += int(new.sum()); s0w += int(s0h.sum())
        per_seed.append(100.0 * float(new.mean() - s0h.mean()))
    return dict(threshold=float(thr), det60=det, s0_det60=s0d, stress_warned=warned, s0_stress_warned=s0w, per_seed_increase_pts=[round(x, 3) for x in per_seed])


def main_transfer() -> None:
    rows, ref = [], {}
    for b in BANKS:
        sc, ctx = oof_scores(b), Ctx(b)
        rows += transfer_bank(b, sc, ctx)
        ref[b] = v1_reference(b, sc, ctx)
        print(b, "done; V1 reference:", {k: ref[b][k] for k in ("threshold", "det60", "stress_warned")}, flush=True)
    summary = summarise(rows)
    sel = select(summary)
    table = [dict(cand=k[0], variant=k[1], beta=k[2], **v) for k, v in summary.items()]
    pd.DataFrame(rows).drop(columns="_vec").to_parquet(OUT / "transfer_rows.parquet", index=False)
    (OUT / "transfer_results.json").write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, protocol="docs/program/05_Stage2_E2_V2_Development_Protocol.md",
                                                               betas=BETAS, summary=table, selection=sel, v1_method_reference=ref), indent=1, default=float), encoding="utf-8")
    print(json.dumps(sel, indent=1, default=float))


def main_reproduce() -> None:
    dev = {b: json.loads((S.OUT / f"{b}.json").read_text(encoding="utf-8")) for b in BANKS}
    bad = []
    for b in BANKS:
        ref = v1_reference(b, oof_scores(b), Ctx(b))
        k = dev[b]["questions"]["e2"]["systems"]["K1_G"]["central"]
        exp_det, exp_fp = k["det60"]["k"], k["stress_fp"]["k"]
        s0 = dev[b]["S0"]["central"]
        print(b, "det60", ref["det60"], "expected", exp_det, "| stress warned", ref["stress_warned"], "expected", exp_fp, "| S0", ref["s0_det60"], s0["det60"]["k"], ref["s0_stress_warned"], s0["stress_fp"]["k"])
        if (ref["det60"], ref["stress_warned"], ref["s0_det60"], ref["s0_stress_warned"]) != (exp_det, exp_fp, s0["det60"]["k"], s0["stress_fp"]["k"]):
            bad.append(b)
    print("REPRODUCED V1 development numbers exactly" if not bad else f"MISMATCH in banks {bad}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("scores", "transfer", "reproduce"))
    ap.add_argument("--bank", choices=BANKS)
    a = ap.parse_args()
    if a.cmd == "scores":
        oof_scores(a.bank)
        print("scores cached", a.bank)
    elif a.cmd == "transfer":
        main_transfer()
    else:
        main_reproduce()

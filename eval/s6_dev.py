"""Program Stage 6: DEVELOPMENT run (protocol docs/program/21_Stage6_Protocol.md sections 2-4, Amendment B1).
SYNTHETIC DATA ONLY. Development seeds 81001-81003 only; no validation or sealed data are read. Refuses to start unless
harness test 1 (S0 reproduced with today's engine, eval.s6_s0) passed.

  python -m eval.s6_dev scores --bank a     candidate scores, leave one seed out (central)       -> stage6/dev/scores_<b>.parquet
  python -m eval.s6_dev transfer            held-out transfer (beta method), selection, frozen thresholds, E1 secondary
                                                                                                  -> stage6/dev/e2_results.json
  python -m eval.s6_dev rank --bank a       question R per bank (all regimes)                    -> stage6/dev/r_<b>.pkl
  python -m eval.s6_dev rsummary            R rules over banks A-D                               -> stage6/dev/r_results.json

Fixed before any score (implementation of the protocol, not tuned):
- Settings: for each model and form, the setting (CUSUM k; Isolation Forest max_features) with the largest pooled transfer
  gain among settings that have a beta*; eligibility (V2 rules a-d) is then applied to that setting.
- Selection: the eligible E2 candidate with the largest transfer gain (no tie rule).
- R uses each model's setting chosen for E2 form K1; if that model has no setting with a beta*, the middle of its grid
  (k 0.5; max_features 1.0, scikit-learn's default). A candidate is frozen for R only if it meets all three R rules.
- CUSUM has no whole-payer or renewal input, so its noWR variant equals its full variant (reported, as bank B in Stage 2).
- Controls (never selectable): each model's chosen K1 score permuted within seed (seed 20261217), through the same transfer;
  its gain must stay below 3 points at every beta, or nothing is frozen (Amendment B2).
- Unscored rows (Amendment B2): no score from either model where all its inputs are missing; in R they follow the scored
  cases of their concern level, in today's order.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys

import numpy as np
import pandas as pd

from eval import early_eval as E
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import s2_dev as S
from eval import s2_features as S2
from eval import s2_labels as L
from eval import s2_rank as R
from eval import s2_select as SS
from eval import s2_v2_dev as V
from eval import s6_models as M
from washeej import config

OUT = config.RESULTS / "stage6" / "dev"
S0_FILE = config.RESULTS / "stage6" / "s0_reproduction.json"
S0_EXPLAINED = config.RESULTS / "stage6" / "s0_differences_explained.md"
LABELS = config.RESULTS / "stage2" / "labels"
BANKS, REGIMES, SEEDS = S.BANKS, S.REGIMES, (1, 2, 3)
BETAS = V.BETAS
VARIANTS = ("full", "noWR")
FORMS = {"K1": False, "K2": True}
SETTINGS = {"C": [f"C{k}" for k in M.K_GRID], "I": [f"I{m}" for m in M.MAX_FEATURES_GRID]}
DEFAULT = {"C": "C0.5", "I": "I1.0"}
CTRL_SEED, BOOT = 20261217, V.BOOT


def say(*a):
    print(*a, flush=True)


def require_s0() -> dict:
    if not S0_FILE.exists():
        raise SystemExit(f"refused: harness test 1 not run ({S0_FILE} is missing; run eval.s6_s0 compare)")
    r = json.loads(S0_FILE.read_text(encoding="utf-8"))
    if r.get("code_hash") != E.code_hash():
        raise SystemExit("refused: S0 was reproduced with a different engine code hash")
    if not r.get("warning_flag_set_identical_everywhere"):
        raise SystemExit("refused: S0's warnings differ from Stage 2's; report and explain before going on")
    if not r.get("all_identical") and not S0_EXPLAINED.exists():
        raise SystemExit(f"refused: S0 output differs from Stage 2's (warnings identical); explain it in {S0_EXPLAINED} first")
    return r


# ------------------------------------------------------------------------------------------------ data
def load_rows(b: str, regimes=("central",)) -> dict:
    """{(regime, seed): rows} as eval.s2_v2_data.load_central (received, 12+ months), any regime; reads label tables, never writes."""
    D = {}
    for r in regimes:
        for i in SEEDS:
            src, fr = P7.src(b, r, i), P7.fr(b, r, i)
            ft = S2.table(src, fr, b)
            lab = pd.read_parquet(LABELS / f"{fr}.parquet")
            ti = L.truth(fr).set_index("customer_id")
            df = ft[ft.received & (ft.mi >= S.MIN_HISTORY)].merge(lab.drop(columns="role"), on=["customer_id", "month"], how="left")
            df["role"], df["onset"] = df.customer_id.map(ti.role), df.customer_id.map(ti.onset_at)
            df["customer_id"], df["dataset"] = fr + ":" + df.customer_id, fr
            D[(r, i)] = df.reset_index(drop=True)
    return D


def cusum_for(b: str, r: str, i: int, setting: str) -> pd.DataFrame:
    k = float(setting[1:])
    fr = P7.fr(b, r, i)
    path = OUT / "cusum" / f"{fr}_k{k}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    t = M.cusum_table(S2.table(P7.src(b, r, i), fr, b), k)
    t["customer_id"] = fr + ":" + t.customer_id
    path.parent.mkdir(parents=True, exist_ok=True)
    t.to_parquet(path, index=False)
    return t


def _attach(rows: pd.DataFrame, t: pd.DataFrame) -> np.ndarray:
    return rows[["customer_id", "month"]].merge(t, on=["customer_id", "month"], how="left").cusum.to_numpy()


def iforest_models(D: dict, b: str) -> dict:
    """{(seed, setting, variant): fitted IForest}, each fitted on the OTHER central seeds (no labels used)."""
    out = {}
    for i in SEEDS:
        tr = pd.concat([D[("central", k)] for k in SEEDS if k != i], ignore_index=True)
        for st in SETTINGS["I"]:
            for v in VARIANTS:
                out[(i, st, v)] = M.IForest(S.cols_for(b, tr, v), float(st[1:])).fit(tr)
    return out


def scores(b: str) -> pd.DataFrame:
    path = OUT / f"scores_{b}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    require_s0()
    D = load_rows(b)
    models = iforest_models(D, b)
    out = []
    for i in SEEDS:
        te = D[("central", i)]
        base = te[["customer_id", "month", "months_below_expected"]].assign(seed=i)
        for st in SETTINGS["C"]:
            base[f"{st}|full"] = base[f"{st}|noWR"] = _attach(te, cusum_for(b, "central", i, st))
        for st in SETTINGS["I"]:
            for v in VARIANTS:
                base[f"{st}|{v}"] = models[(i, st, v)].score(te)
        out.append(base)
        say(b, "seed", i, "scored", len(base))
    df = pd.concat(out, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return df


# ------------------------------------------------------------------------------------------------ E2 transfer (V2 beta method)
def cands() -> dict:
    """name -> (score column prefix, K2 mask, model, form, setting)."""
    return {f"S6-{m}-{f}@{st}": (st, k2, m, f, st) for m in SETTINGS for f, k2 in FORMS.items() for st in SETTINGS[m]}


def transfer_rows(b: str, sc: pd.DataFrame, ctx: V.Ctx, cand: dict) -> list[dict]:
    rows = []
    for name, (prefix, k2, *_rest) in cand.items():
        for v in VARIANTS:
            col = f"{prefix}|{v}"
            if col not in sc:
                continue
            ser = {i: V.customer_series(sc, col, i, k2) for i in SEEDS}
            for i in SEEDS:
                others = [k for k in SEEDS if k != i]
                pooled = pd.concat([ctx.stress_max(k, ser[k]) for k in others])
                s0_pool = pd.concat([ctx.s0_flag(k) for k in others])
                held, s0h, sd = ctx.stress_max(i, ser[i]), ctx.s0_flag(i), ctx.seed[i]
                for beta in BETAS:
                    thr = H.matched_threshold(pooled, s0_pool, beta / 100.0)
                    new = (s0h | (held >= thr)) if np.isfinite(thr) else s0h
                    fires = V.fires_at(sc, col, i, k2, thr) if np.isfinite(thr) else sd["s0"].iloc[0:0]
                    both = pd.concat([sd["s0"], fires], ignore_index=True)
                    det = ctx.det(i, both[both.customer_id.isin(set(sd["decl"].customer_id))])
                    rows.append(dict(cand=name, variant=v, beta=beta, bank=b, seed=i, thr=float(thr) if np.isfinite(thr) else None,
                                     s0_warned=int(s0h.sum()), warned=int(new.sum()), n_stress=int(len(new)),
                                     incr_pts=100.0 * float(new.mean() - s0h.mean()), n_decl=int(len(det)), det_s0=int(sd["det_s0"].sum()),
                                     det=int(det.sum()), _vec=(det.astype(np.int8).tobytes().hex(), sd["det_s0"].astype(np.int8).tobytes().hex())))
    return rows


def beta_star(summary: dict, name: str):
    ok = [b for b in BETAS if (name, "full", b) in summary and summary[(name, "full", b)]["bound_mean_plus_2sd"] <= 0.5 + 1e-9]
    return max(ok) if ok else None


def select(summary: dict) -> dict:
    per = {}
    for m in SETTINGS:
        for f in FORMS:
            opts = []
            for st in SETTINGS[m]:
                n = f"S6-{m}-{f}@{st}"
                bs = beta_star(summary, n)
                opts.append(dict(setting=st, beta_star=bs, gain_pts=summary[(n, "full", bs)]["gain_pts"] if bs is not None else None))
            have = [o for o in opts if o["beta_star"] is not None]
            e = dict(settings=opts, chosen_setting=None, eligible=False)
            if have:
                best = max(have, key=lambda o: o["gain_pts"])
                n, bs = f"S6-{m}-{f}@{best['setting']}", best["beta_star"]
                fl, nw = summary[(n, "full", bs)], summary[(n, "noWR", bs)]
                e |= dict(chosen_setting=best["setting"], candidate=n, beta_star=bs, worst_realized=fl["realized_max"], gain_pts=fl["gain_pts"],
                          ci95_pts=fl["ci95_pts"], gain_noWR_pts=nw["gain_pts"], detected=fl["detected"], s0_detected=fl["s0_detected"], n=fl["n"],
                          b_worst_within_allowance=bool(fl["realized_max"] <= 0.5 + 1e-9),
                          c_gain_at_least_3_ci_above_0=bool(fl["gain_pts"] >= 3 and fl["ci95_pts"][0] > 0),
                          d_half_kept_without_wholepayer_renewals=bool(fl["gain_pts"] > 0 and nw["gain_pts"] >= 0.5 * fl["gain_pts"]))
                e["eligible"] = bool(e["b_worst_within_allowance"] and e["c_gain_at_least_3_ci_above_0"] and e["d_half_kept_without_wholepayer_renewals"])
            per[f"S6-{m}-{f}"] = e
    elig = [k for k, e in per.items() if e["eligible"]]
    pick = max(elig, key=lambda k: per[k]["gain_pts"]) if elig else None
    return dict(per_candidate=per, eligible=elig, selected=pick)


def frozen_thresholds(name: str, beta: float, scs: dict, ctxs: dict, k2: bool, prefix: str) -> dict:
    """Per bank, matched at beta* on the pooled out-of-fold scores of all three seeds (the V2 freeze rule)."""
    out = {}
    for b in BANKS:
        ser = {i: V.customer_series(scs[b], f"{prefix}|full", i, k2) for i in SEEDS}
        pooled = pd.concat([ctxs[b].stress_max(i, ser[i]) for i in SEEDS])
        s0p = pd.concat([ctxs[b].s0_flag(i) for i in SEEDS])
        out[b] = float(H.matched_threshold(pooled, s0p, beta / 100.0))
    return out


def secondary(name: str, thr: dict, scs: dict, ctxs: dict, k2: bool, prefix: str) -> dict:
    """In-sample development characterisation at the frozen thresholds (optimistic): E2 metrics and E1 with its chance level."""
    res = {}
    for b in BANKS:
        fires = []
        for i in SEEDS:
            fires.append(ctxs[b].seed[i]["s0"])
            if np.isfinite(thr[b]):
                fires.append(V.fires_at(scs[b], f"{prefix}|full", i, k2, thr[b]))
        m, _ = S.evaluate2(pd.concat(fires, ignore_index=True), b, "central")
        s0m, _ = S.evaluate2(pd.concat([ctxs[b].seed[i]["s0"] for i in SEEDS], ignore_index=True), b, "central")
        res[b] = dict(system=m, s0=s0m)
    return res


def permuted(sc: pd.DataFrame, col: str) -> pd.DataFrame:
    rng = np.random.default_rng(CTRL_SEED)
    x = sc.copy()
    for i in SEEDS:
        m = (x.seed == i).to_numpy()
        x.loc[m, col] = rng.permutation(x.loc[m, col].to_numpy())
    return x


def main_transfer() -> None:
    require_s0()
    scs, ctxs, rows = {}, {}, []
    C = cands()
    for b in BANKS:
        scs[b], ctxs[b] = scores(b), V.Ctx(b)
        rows += transfer_rows(b, scs[b], ctxs[b], C)
        say(b, "transfer done")
    summary = V.summarise(rows)
    sel = select(summary)
    # controls: each model's chosen K1 setting (or its default), scores permuted within seed
    ctrl_rows = []
    for m in SETTINGS:
        st = sel["per_candidate"][f"S6-{m}-K1"]["chosen_setting"] or DEFAULT[m]
        for b in BANKS:
            x = permuted(scs[b], f"{st}|full")
            ctrl_rows += transfer_rows(b, x, ctxs[b], {f"CTRL-permuted-{m}@{st}": (st, False, m, "K1", st)})
    ctrl = V.summarise([r for r in ctrl_rows if r["variant"] == "full"])
    # Amendment B2: the permuted control must stay below the 3-point rule-1 bar at every beta; otherwise nothing is frozen
    sel["control_max_gain_pts"] = max(v["gain_pts"] for v in ctrl.values())
    sel["control_ok"] = bool(sel["control_max_gain_pts"] < 3.0)
    if not sel["control_ok"]:
        sel["selected_before_control"], sel["selected"] = sel["selected"], None
    frozen, sec = {}, {}
    for key, e in sel["per_candidate"].items():
        if e.get("beta_star") is None:
            continue
        prefix, k2 = e["chosen_setting"], key.endswith("K2")
        thr = frozen_thresholds(e["candidate"], e["beta_star"], scs, ctxs, k2, prefix)
        frozen[key] = dict(candidate=e["candidate"], beta_star=e["beta_star"], thresholds=thr)
        sec[key] = secondary(e["candidate"], thr, scs, ctxs, k2, prefix)
        say(key, "secondary done")
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows + ctrl_rows).drop(columns="_vec").to_parquet(OUT / "transfer_rows.parquet", index=False)
    table = [dict(cand=k[0], variant=k[1], beta=k[2], **v) for k, v in summary.items()]
    ctrl_t = [dict(cand=k[0], variant=k[1], beta=k[2], **v) for k, v in ctrl.items()]
    (OUT / "e2_results.json").write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, protocol="docs/program/21_Stage6_Protocol.md",
                                                         code_hash=E.code_hash(), commit=S._git(), betas=BETAS, summary=table, selection=sel,
                                                         controls=ctrl_t, frozen_thresholds=frozen, secondary_in_sample=sec),
                                                    indent=1, default=float), encoding="utf-8")
    say(json.dumps(sel, indent=1, default=float))


# ------------------------------------------------------------------------------------------------ R
def r_setting(m: str) -> str:
    p = OUT / "e2_results.json"
    if not p.exists():
        raise SystemExit("refused: run `transfer` first (R uses the setting chosen for E2 form K1)")
    sel = json.loads(p.read_text(encoding="utf-8"))["selection"]["per_candidate"][f"S6-{m}-K1"]
    return sel["chosen_setting"] or DEFAULT[m]


def order_by(oc: pd.DataFrame, s: np.ndarray) -> pd.DataFrame:
    """K5 order (Amendment B2): within each concern level, scored cases by score, then unscored cases in today's order."""
    return R.model_order(oc.assign(score=np.where(np.isnan(s), -np.inf, s)), "score", within_level=True)


def rank(b: str) -> None:
    require_s0()
    D = load_rows(b, REGIMES)
    oc = S.open_cases(b, D)
    models = iforest_models(D, b)
    stC, stI = r_setting("C"), r_setting("I")
    sc = {}
    c = pd.concat([cusum_for(b, r, i, stC) for r in REGIMES for i in SEEDS], ignore_index=True)
    sc[("C", "full")] = sc[("C", "noWR")] = _attach(oc, c)
    for v in VARIANTS:
        s = np.full(len(oc), np.nan)
        for i in SEEDS:
            m = (oc.seed == i).to_numpy()
            s[m] = models[(i, stI, v)].score(oc[m])
        sc[("I", v)] = s
    base = R.today_order(oc)
    systems = {"today": base.assign(pos=base.pos_today)}
    for (m, v), s in sc.items():
        o = order_by(oc, s)
        assert R.same_cases(oc, o), "reordering changed the set of open cases"
        systems[f"K5_{m}" + ("" if v == "full" else f"|{v}")] = o.assign(pos=o.pos_model)
    units = []
    for name, o in systems.items():
        for r in REGIMES:
            x = o[o.regime == r]
            for hv in ("hit", "hit_nodistress"):
                for k in (5, 10):
                    units.append(R.precision_at_k(x.assign(pos_=x.pos), "pos_", hv, k).assign(system=name, regime=r, bank=b, k=k, hits_variant=hv))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"r_{b}.pkl", "wb") as fh:
        pickle.dump(dict(R_units=pd.concat(units, ignore_index=True), settings=dict(C=stC, I=stI), missing_score=dict(
            C=int(np.isnan(sc[("C", "full")]).sum()), I=int(np.isnan(sc[("I", "full")]).sum()), n=int(len(oc))),
            R_open_cases=oc[["dataset", "rm_id", "month", "customer_id", "concern", "priority", "regime", "bank"]]), fh)
    say(b, "R done", len(oc), "open cases")


def rsummary() -> None:
    vec = {}
    for b in BANKS:
        with open(OUT / f"r_{b}.pkl", "rb") as fh:
            vec[b] = pickle.load(fh)
    SS.R_SIMPLE = ["K5_C", "K5_I"]                               # Stage 2's R evaluation, unchanged; its pick is replaced below
    res = SS.select_r({}, vec)
    rows = res["systems"]
    out = {}
    for n in ("K5_C", "K5_I"):
        r = rows[n]
        rule1 = bool(r["diff"] >= 0.03 and r["ci95"][0] > 0)
        out[n] = dict(r, rule1=rule1, frozen_for_validation=bool(rule1 and r["rule2"] and r["rule3"]))
    passing = [n for n in out if out[n]["frozen_for_validation"]]
    pick = max(passing, key=lambda n: out[n]["diff"]) if passing else None
    res = dict(label=config.SYNTHETIC_LABEL, protocol="docs/program/21_Stage6_Protocol.md", settings={b: vec[b]["settings"] for b in BANKS},
               missing_score={b: vec[b]["missing_score"] for b in BANKS}, today_precision_at_5_pooled=res["today_precision_at_5_pooled"],
               eligible_units_checked_against_A2=res["eligible_units_checked_against_A2"], eligible_units_pooled=res["eligible_units_pooled"],
               clusters=res["clusters"], systems=out, selected=pick)
    (OUT / "r_results.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    say(json.dumps({n: {k: out[n][k] for k in ("diff", "ci95", "rule1", "rule2", "rule3", "frozen_for_validation")} for n in out}, indent=1, default=float))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("scores", "transfer", "rank", "rsummary"))
    ap.add_argument("--bank", choices=BANKS)
    a = ap.parse_args()
    if a.cmd == "scores":
        scores(a.bank)
    elif a.cmd == "transfer":
        main_transfer()
    elif a.cmd == "rank":
        rank(a.bank)
    else:
        rsummary()

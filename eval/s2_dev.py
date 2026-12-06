"""Program Stage 2: DEVELOPMENT run (protocol docs/program/02_Stage2_Protocol.md sections 4 to 8, amendments A1 and A2).
SYNTHETIC DATA ONLY. Development data only (seeds 81001-81003). Validation and test data are never read or generated here.

  python -m eval.s2_dev run --bank a [--only e2,e1,r]     one bank, writes stage2/dev/<bank>.* (run the four banks in parallel)

Fixed before any result (protocol or the notes below):
  - Models are fitted on CENTRAL development seeds only, leaving the scored seed out (as Phase 7), and score every regime.
  - Hyperparameters (logistic C, LightGBM leaves) are chosen per bank and target by out-of-fold PR-AUC on central target rows.
  - Thresholds are matched per bank on central out-of-fold scores (protocol 5), so rule 2 and acceptance test 7 hold on
    development BY CONSTRUCTION; that is not evidence. Rule 2 bites on new data.
  - Development figures are optimistic: hyperparameters, thresholds and gains come from the same out-of-fold scores.
  - Model warnings use the engine's 3-month repeat suppression (P4.suppress3), as every Phase 7 candidate did.
  - Fold-wise calibrators (K3): the calibrator for seed i is fitted on the OTHER seeds' out-of-fold scores. Those scores came
    from models that had seen seed i, a small nested leak, which is one more reason development gains are optimistic.
  - R: the model for seed i is fitted only on the other seeds' open cases (distress and payroll-split excluded from training),
    so no unit that is evaluated was seen by its model. Eligibility and today's order never read a label.
  - Hidden truth is read only here (labels, onset) and in eval/early_eval; never as a feature.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from eval import early_eval as E
from eval import event_features as F
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import phase4_candidates as P4
from eval import s2_features as S2
from eval import s2_labels as L
from eval import s2_models as M
from eval import s2_rank as R
from washeej import config

BANKS, REGIMES, SEEDS = P7.BANKS, P7.REGIMES, P7.SEEDS
OUT = config.RESULTS / "stage2" / "dev"
P7.CACHE = config.RESULTS / "stage2" / "p7_features"           # keep Phase 7's feature cache out of the Phase 7 folders
WHOLE_REN = ("payer_lost_n", "payer_lost_share", "fac_renewal")
NOTES = tuple(F.CATEGORIES["notes"])
TARGETS = {"e2": "y_e2", "e1_30": "y30", "e1_60": "y60", "e1_90": "y90"}
KEY = {"e2": "det60", "e1_30": "early30", "e1_60": "early60", "e1_90": "early90"}
MIN_HISTORY = P7.MIN_HISTORY
BOOT = 2000


def say(*a):
    print(*a, flush=True)


# ===================================================================================== data
def cols_for(bank: str, df: pd.DataFrame, variant: str = "full") -> list[str]:
    c = [x for x in S2.columns(bank) if x in df.columns]
    if variant == "noWR":
        c = [x for x in c if x not in WHOLE_REN]
    elif variant == "noNotes":
        c = [x for x in c if x not in NOTES]
    return c


def load_bank(bank: str) -> dict:
    """{(regime, seed): rows}: feature rows (received, 12+ months of history) with the training-only labels attached.
    Label tables and a manifest are written to stage2/labels BEFORE any fit (Amendment D1)."""
    lab_dir = config.RESULTS / "stage2" / "labels"
    lab_dir.mkdir(parents=True, exist_ok=True)
    D, names = {}, []
    for r in REGIMES:
        for i in SEEDS:
            src, fr = P7.src(bank, r, i), P7.fr(bank, r, i)
            ft = S2.table(src, fr, bank)
            t = L.truth(fr)
            lab = L.label_table(ft, t)
            lab.to_parquet(lab_dir / f"{fr}.parquet", index=False)
            names.append(fr)
            ti = t.set_index("customer_id")
            df = ft[ft.received & (ft.mi >= MIN_HISTORY)].merge(lab.drop(columns="role"), on=["customer_id", "month"], how="left")
            df["role"] = df.customer_id.map(ti.role)
            df["onset"] = df.customer_id.map(ti.onset_at)
            df["customer_id"] = fr + ":" + df.customer_id
            df["dataset"] = fr
            D[(r, i)] = df.reset_index(drop=True)
    commit = _git()
    (lab_dir / f"manifest_{bank}.json").write_text(json.dumps(L.manifest(names, commit), indent=1), encoding="utf-8")
    return D


def _git() -> str:
    import subprocess
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=config.ROOT).stdout.strip()


# ===================================================================================== scoring
def _y(df: pd.DataFrame, col: str):
    d = df[df[col].notna()]
    return d, d[col].to_numpy(int)


def _fit(kind: str, hyper, tr: pd.DataFrame, y, cols):
    if kind == "L":
        m = M.fit_lr(tr, y, cols, hyper)
        return lambda df: M.lr_score(m, df, cols), m
    m = M.fit_lgbm(tr.reset_index(drop=True), y, cols, hyper, M.time_split(tr.month, tr.dataset))
    return lambda df: M.lgbm_score(m, df, cols), m


def oof(D: dict, kind: str, col: str, cols: list[str], hyper) -> dict:
    """{(regime, seed): DataFrame(customer_id, month, p)}: fitted on the other central seeds, scored on this seed in every regime."""
    out = {}
    for i in SEEDS:
        tr, y = _y(pd.concat([D[("central", k)] for k in SEEDS if k != i], ignore_index=True), col)
        score, _ = _fit(kind, hyper, tr, y, cols)
        for r in REGIMES:
            f = D[(r, i)]
            out[(r, i)] = f[["customer_id", "month"]].assign(p=score(f))
    return out


def pick_hyper(D: dict, kind: str, col: str, cols: list[str]) -> tuple:
    best = None
    for h in (M.LR_C if kind == "L" else M.LEAVES):
        sc = oof(D, kind, col, cols, h)
        rows = pd.concat([D[("central", i)][["customer_id", "month", col]] for i in SEEDS]).merge(
            pd.concat([sc[("central", i)] for i in SEEDS]), on=["customer_id", "month"])
        rows = rows[rows[col].notna()]
        ap = average_precision_score(rows[col].astype(int), rows.p)
        if best is None or ap > best[0]:
            best = (ap, h, sc)
    return best[1], best[0], best[2]


def threshold_for(b: str, sc: dict) -> float:
    return P7.threshold(b, sc)


# ===================================================================================== evaluation of a set of fires
def evaluate2(fires: pd.DataFrame, b: str, r: str):
    """P7.evaluate's metrics plus the per-customer table (so pooled paired bootstraps can be made later)."""
    truth = P7.pool(b, r, "truth")
    fires = fires.drop_duplicates()
    o = E.customer_outcomes(fires, truth, E.GROUPS["v4"], None, snapshot_day=H.ASSESS_DAY[b], window_before=P7.WINDOW)
    d, st = o[o.role == "decline"], o[o.role.isin(["healthy", "recovery"])]
    pm = E.primary_metrics(o)
    res = {f"early{n}": E._ci(int(d[f"early{n}"].sum()), len(d)) for n in P7.HORIZONS}
    res |= {f"det{n}": E._ci(int((d.lead_days >= -n).sum()), len(d)) for n in P7.HORIZONS}
    res |= dict(stress_fp=E._ci(int(st.any_flag.sum()), len(st)), precision=pm["precision"],
                precision_without_distress=pm["precision_without_S09"], chance=E.chance_early(fires, o, truth, P7.WINDOW, H.ASSESS_DAY[b]),
                lead_days_detected=dict(zip(("q25", "median", "q75"), [float(x) for x in d.lead_days.dropna().quantile([.25, .5, .75])]))
                if d.lead_days.notna().any() else None)
    prec, rec = pm["precision"], res["det60"]["rate"]
    res["f1_det60"] = round(2 * prec["rate"] * rec / (prec["rate"] + rec), 4) if isinstance(prec, dict) and prec.get("rate") and rec else None
    res["false_alerts"] = P7.false_alerts_per_100(fires, b, r)
    vec = o[["customer_id", "role", "any_flag", "early30", "early60", "early90", "lead_days"]].assign(det60=o.lead_days >= -60)
    return res, vec


def added(s0: pd.DataFrame, own: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([s0, own], ignore_index=True)


def fires_from(sc: dict, r: str, thr: float) -> pd.DataFrame:
    return P4.suppress3(P7.fires(sc, r, thr))


# ===================================================================================== E2 and E1 systems
def build_systems(b: str, scL: dict, scG: dict, mbe: dict, s0f: dict) -> dict:
    """name -> {regime: fires}. K1 = a model added to S0; K2 corroboration; K3 blend (added); K4 vote (standalone)."""
    out, thr = {}, {}
    for tag, sc in (("L", scL), ("G", scG)):
        t = threshold_for(b, sc)
        thr[tag] = t
        out[f"K1_{tag}"] = {r: added(s0f[r], fires_from(sc, r, t)) for r in REGIMES}
        scm = {k: v.merge(mbe[k], on=["customer_id", "month"], how="left").assign(
            p=lambda x: np.where(x.months_below_expected.fillna(0) >= 1, x.p, -np.inf))[["customer_id", "month", "p"]] for k, v in sc.items()}
        t2 = threshold_for(b, scm)
        out[f"K2_{tag}"] = {r: added(s0f[r], fires_from(scm, r, t2)) for r in REGIMES}
    return out, thr


def blend_scores(D: dict, col: str, scL: dict, scG: dict) -> dict:
    """K3: mean of the Platt-calibrated logistic score and the isotonic-calibrated LightGBM score, fold-wise calibrators."""
    out = {}
    for i in SEEDS:
        others = [k for k in SEEDS if k != i]
        cal = {}
        for tag, sc, kind in (("L", scL, "platt"), ("G", scG, "isotonic")):
            rows = pd.concat([D[("central", k)][["customer_id", "month", col]].merge(sc[("central", k)], on=["customer_id", "month"]) for k in others])
            rows = rows[rows[col].notna()]
            cal[tag] = M.calibrator(kind, rows.p.to_numpy(), rows[col].to_numpy(int))
        for r in REGIMES:
            a, g = scL[(r, i)], scG[(r, i)]
            out[(r, i)] = a[["customer_id", "month"]].assign(p=(cal["L"](a.p.to_numpy()) + cal["G"](g.p.to_numpy())) / 2)
    return out


def vote(b: str, scL: dict, scG: dict, thr: dict, s0f: dict) -> dict:
    """K4: months where at least two of (S0 warns, logistic >= its threshold, LightGBM >= its threshold)."""
    res = {}
    for r in REGIMES:
        sets = [set(map(tuple, s0f[r][["customer_id", "month"]].to_numpy()))]
        for sc, t in ((scL, thr["L"]), (scG, thr["G"])):
            x = pd.concat([sc[(r, i)] for i in SEEDS])
            sets.append(set(map(tuple, x.loc[x.p >= t, ["customer_id", "month"]].to_numpy())))
        cnt = {}
        for s in sets:
            for k in s:
                cnt[k] = cnt.get(k, 0) + 1
        res[r] = P4.suppress3(pd.DataFrame([k for k, v in cnt.items() if v >= 2], columns=["customer_id", "month"]))
    return {"K4": res}


def calibration_report(D: dict, col: str, sc: dict, kind: str) -> dict:
    rows = pd.concat([D[("central", i)][["customer_id", "month", col]].merge(sc[("central", i)], on=["customer_id", "month"]) for i in SEEDS])
    rows = rows[rows[col].notna()]
    y, p = rows[col].to_numpy(int), rows.p.to_numpy()
    q = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False)
    rel = pd.DataFrame(dict(p=p, y=y)).groupby(q).agg(mean_score=("p", "mean"), observed=("y", "mean")).round(4).to_dict("list")
    return dict(n=int(len(y)), base_rate=round(float(y.mean()), 5), pr_auc=round(float(average_precision_score(y, p)), 4),
                roc_auc=round(float(roc_auc_score(y, p)), 4), reliability_deciles_raw_score=rel, note="raw score, not a probability")


def run_questions(b: str, D: dict, only: set, store: dict) -> dict:
    s0f = {r: P7.load_flags(b, r, "WASHEEJ warning") for r in REGIMES}
    mbe = {(r, i): None for r in REGIMES for i in SEEDS}
    mbe = {k: D[k][["customer_id", "month", "months_below_expected"]] for k in mbe}
    res = {}
    base = {r: evaluate2(s0f[r], b, r) for r in REGIMES}
    store["S0"] = {r: base[r][1] for r in REGIMES}
    res["S0"] = {r: base[r][0] for r in REGIMES}
    for sysname in P7.BASELINES:
        ev = {r: evaluate2(P7.load_flags(b, r, sysname), b, r) for r in REGIMES}
        res[sysname] = {r: ev[r][0] for r in REGIMES}
    res["B2 Gregorian-only"] = {r: evaluate2(pd.concat([P7.gregorian_fires(b, r, i) for i in SEEDS], ignore_index=True), b, r)[0] for r in REGIMES}
    res["questions"] = {}
    for q, col in TARGETS.items():
        if q.split("_")[0] not in only:
            continue
        say(b, "question", q)
        cols = cols_for(b, D[("central", 1)])
        info = {}
        hyp = {}
        sc = {}
        for kind in ("L", "G"):
            h, ap, s = pick_hyper(D, kind, col, cols)
            hyp[kind], sc[kind] = h, s
            info[f"{kind}_hyper"] = dict(value=h, oof_pr_auc_central=round(ap, 4))
            info[f"{kind}_calibration"] = calibration_report(D, col, s, kind)
        variants = {"full": (sc["L"], sc["G"])}
        for v in ("noWR", "noNotes"):
            c2 = cols_for(b, D[("central", 1)], v)
            if v == "noNotes" and c2 == cols:
                continue
            variants[v] = tuple(oof(D, k, col, c2, hyp[k]) for k in ("L", "G"))
        systems = {}
        for v, (sL, sG) in variants.items():
            sys_v, thr = build_systems(b, sL, sG, mbe, s0f)
            if v == "noNotes":
                sys_v = {k: x for k, x in sys_v.items() if k.startswith("K1")}
            else:
                sb = blend_scores(D, col, sL, sG)
                tb = threshold_for(b, sb)
                sys_v["K3"] = {r: added(s0f[r], fires_from(sb, r, tb)) for r in REGIMES}
                sys_v |= vote(b, sL, sG, thr, s0f)
            for n, fr_by_r in sys_v.items():
                systems[n if v == "full" else f"{n}|{v}"] = (fr_by_r, thr if n.startswith("K1") else None)
            info[f"threshold_{v}"] = {k: (round(t, 5) if np.isfinite(t) else str(t)) for k, t in thr.items()}
        key = KEY[q]
        qres = {}
        for n, (fr_by_r, _) in systems.items():
            ev = {r: evaluate2(fr_by_r[r], b, r) for r in REGIMES}
            qres[n] = {r: ev[r][0] for r in REGIMES}
            store[f"{q}:{n}"] = {r: ev[r][1] for r in REGIMES}
            say(b, q, n, key, ev["central"][0][key]["k"], "vs S0", res["S0"]["central"][key]["k"], "| stress FP", ev["central"][0]["stress_fp"]["k"],
                "vs", res["S0"]["central"]["stress_fp"]["k"])
        res["questions"][q] = dict(info=info, systems=qres)
    return res


# ===================================================================================== R: ranking of open cases
def open_cases(b: str, D: dict) -> pd.DataFrame:
    rows = []
    for r in REGIMES:
        for i in SEEDS:
            fr = P7.fr(b, r, i)
            sc = E.load_scored(fr)
            w = sc["flags"]["WASHEEJ warning"][["customer_id", "month"]].drop_duplicates()
            c = sc["cases"].assign(_r=lambda x: x.concern.map(R.LEVEL_RANK))
            g = c.groupby(["customer_id", "month"]).agg(_r=("_r", "max"), priority=("priority", "max")).reset_index()
            g["concern"] = g._r.map(dict(enumerate(R.LEVELS)))
            x = w.merge(g, on=["customer_id", "month"], how="left")
            assert x.concern.notna().all(), f"{fr}: a warning without a case"
            cu = pd.read_parquet(config.SYNTH / fr / "public" / "customers.parquet")[["customer_id", "rm_id"]]
            x = x.merge(cu, on="customer_id", how="left")
            t = L.truth(fr).set_index("customer_id")
            x["role"], x["onset"] = x.customer_id.map(t.role), x.customer_id.map(t.onset_at)
            x["A"] = H.assessment_date(x.month, b)
            x["customer_id"] = fr + ":" + x.customer_id
            x["dataset"], x["bank"], x["regime"], x["seed"] = fr, b, r, i
            f = D[(r, i)].drop(columns=["role", "onset", "dataset"], errors="ignore")
            rows.append(x.merge(f.drop(columns=[c for c in f.columns if c.startswith("y") or c in ("e1_row", "A")], errors="ignore"),
                                on=["customer_id", "month"], how="left"))
    oc = pd.concat(rows, ignore_index=True)
    in60 = oc.onset.notna() & (oc.onset <= oc.A + pd.Timedelta(days=60))
    oc["hit"] = (oc.role.isin(["decline", "distress"]) & in60).astype(int)               # headline: distress counted correct
    oc["hit_nodistress"] = ((oc.role == "decline") & in60).astype(int)                    # distress stays in the list as a non-hit
    oc["train_ok"] = oc.role.isin(["decline", "healthy", "recovery"])
    return oc


def run_R(b: str, D: dict, store: dict) -> dict:
    say(b, "question R")
    oc = open_cases(b, D)
    cols = cols_for(b, D[("central", 1)])
    ablate = {"full": cols, "noWR": cols_for(b, D[("central", 1)], "noWR"), "noNotes": cols_for(b, D[("central", 1)], "noNotes")}
    units, summary = [], {}
    n_missing = int(oc[cols].isna().all(axis=1).sum()) if len(oc) else 0
    summary["open_cases"] = int(len(oc)); summary["open_cases_without_feature_row"] = n_missing
    orders = {}
    hyp = {}
    for variant, vc in ablate.items():
        if variant == "noNotes" and vc == cols:
            continue
        for kind in ("L", "G"):
            if variant != "full":
                h = hyp[kind]
            else:
                h = None
            best = None
            for hh in ([h] if h is not None else (M.LR_C if kind == "L" else M.LEAVES)):
                score = np.full(len(oc), np.nan)
                for i in SEEDS:
                    tr = oc[(oc.regime == "central") & (oc.seed != i) & oc.train_ok]
                    s, _ = _fit(kind, hh, tr.reset_index(drop=True), tr.hit.to_numpy(int), vc)
                    m = (oc.seed == i).to_numpy()
                    score[m] = s(oc[m])
                ev_rows = (oc.regime == "central") & oc.train_ok
                ap = average_precision_score(oc.hit[ev_rows], score[ev_rows.to_numpy()])
                if best is None or ap > best[0]:
                    best = (ap, hh, score)
            hyp.setdefault(kind, best[1])
            orders[(kind, variant)] = best[2]
            summary[f"{kind}|{variant}"] = dict(hyper=best[1], oof_pr_auc_central_open_cases=round(float(best[0]), 4))
    base = R.today_order(oc)
    systems = {"today": base.assign(pos=base.pos_today)}
    for (kind, variant), score in orders.items():
        for within in (False, True):
            name = f"{'K5' if within else 'R'}_{kind}" + ("" if variant == "full" else f"|{variant}")
            o = R.model_order(oc.assign(score=score), "score", within_level=within)
            assert R.same_cases(oc, o), "reordering changed the set of open cases"
            systems[name] = o.assign(pos=o.pos_model)
    for name, o in systems.items():
        for r in REGIMES:
            x = o[o.regime == r]
            for hv in ("hit", "hit_nodistress"):
                for k in (5, 10):
                    u = R.precision_at_k(x.assign(pos_=x.pos), "pos_", hv, k).assign(system=name, regime=r, bank=b, k=k, hits_variant=hv)
                    units.append(u)
    units = pd.concat(units, ignore_index=True)
    cnt = base.groupby(["regime"] + R.UNIT).size().rename("n_open").reset_index()
    elig = {f"{r}|k{k}": int(((cnt.regime == r) & (cnt.n_open > k)).sum()) for r in REGIMES for k in (5, 10)}
    summary["eligible_units"] = elig
    summary["units_with_any_case"] = {r: int((cnt.regime == r).sum()) for r in REGIMES}
    ap = {}
    for name, o in systems.items():
        for r in REGIMES:
            x = o[o.regime == r]
            a = R.average_precision(x, "pos", "hit", by=R.UNIT)          # per RM portfolio-month with at least one hit
            ap[f"{name}|{r}"] = dict(mean=round(float(a.mean()), 4) if len(a) else None, units=int(len(a)))
    summary["average_precision_per_rm_month"] = ap
    store["R_units"], store["R_open_cases"] = units, oc[["dataset", "rm_id", "month", "customer_id", "concern", "priority", "regime", "bank"]]
    return summary


# ===================================================================================== main
def run(bank: str, only: set) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    say("bank", bank, "code hash", E.code_hash())
    D = load_bank(bank)
    store: dict = {}
    res = dict(label=config.SYNTHETIC_LABEL, protocol="docs/program/02_Stage2_Protocol.md", bank=bank, code_hash=E.code_hash(), commit=_git())
    res |= run_questions(bank, D, only, store)
    if "r" in only:
        res["R"] = run_R(bank, D, store)
    (OUT / f"{bank}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    with open(OUT / f"{bank}_vectors.pkl", "wb") as fh:
        pickle.dump(store, fh)
    say("done", bank)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run",))
    ap.add_argument("--bank", required=True, choices=BANKS)
    ap.add_argument("--only", default="e2,e1,r")
    a = ap.parse_args()
    run(a.bank, set(a.only.split(",")))

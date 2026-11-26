"""Detection just after onset, generator-v3.1 DEVELOPMENT data. SYNTHETIC DATA ONLY. NOT early warning.

  python -m eval.phase4_after_onset controls
  python -m eval.phase4_after_onset candidates
  python -m eval.phase4_after_onset transfer      # monthly-only candidates on the older, already-seen G2 holdout
  python -m eval.phase4_after_onset drivers | paired | freeze
  python -m eval.phase4_after_onset validate --approved-by-user    # only after the user's yes; scores validation once

Pre-registration: deliverables/data_intelligence/10_AfterOnset_Amendment.md. Fitted per held-out seed on the other seeds,
central only. Experiment only: nothing here is in the product path. Only `validate` and `sealed-test`, each behind a flag and run once, read those sets.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from eval import early_eval as E
from eval import event_features as F
from eval import phase4_candidates as P
from washeej import config

SEEDS, REGIMES = P.SEEDS, P.REGIMES
ARTIFACTS = ("fac_early_repay", "fac_renewal")                       # excluded from every candidate (amendment section 3)
CLEAN = [c for c in F.ALL if c not in ARTIFACTS]
MONTHLY = list(F.MONTHLY_ONLY)
HORIZONS = (30, 60, 90)
TRAIN_DAYS = 90
ADD_BUDGET = 5
HOLDOUT = [f"team_v2x_h500{i}" for i in (1, 2, 3, 4)]


# ===================================================================================== labels
def labelled(f: pd.DataFrame, truth: pd.DataFrame, label: str) -> pd.DataFrame:
    """y = 1 for the decliner months a candidate learns from; `use` = rows allowed in training."""
    if label == "onset":                                             # data available from onset to onset + 90 days
        pos = (f.role == "decline") & (f.lead <= 0) & (f.lead >= -TRAIN_DAYS)
    else:                                                            # "recorded": the 4 months up to the completed move
        done = f.customer_id.map(truth.set_index("customer_id").legacy_onset_month)
        k = (f.month.dt.year - done.dt.year) * 12 + f.month.dt.month - done.dt.month
        pos = (f.role == "decline") & (k >= -3) & (k <= 0)
    return f.assign(y=pos.astype(int), use=f.received & (pos | f.role.isin(["healthy", "recovery"])))


def fit(seeds, cols, kind: str, label: str = "onset"):
    f = labelled(P.pool("central", seeds, "f"), P.pool("central", seeds, "truth"), label)
    f = f[f.use]
    return P.make(kind).fit(P.matrix(f, cols), f.y)


# ===================================================================================== metrics
def after_metrics(fires: pd.DataFrame, truth: pd.DataFrame) -> dict:
    o = P.outcomes(fires, truth)
    d = o[o.role == "decline"]
    by = fires.groupby("customer_id").month.apply(list).to_dict() if len(fires) else {}
    rng = np.random.default_rng(E.CHANCE_SEED)
    hits, total = {n: 0 for n in HORIZONS}, 0
    roles = o.set_index("customer_id").role
    t = truth.assign(dataset=truth.customer_id.str.split(":").str[0])
    for _, g in t.groupby("dataset", sort=True):
        role = roles.reindex(g.customer_id).to_numpy()
        onsets = g.change_onset_month[role == "decline"].dropna().to_numpy()
        healthy = sorted(g.customer_id[role == "healthy"])
        for cid, onset in zip(healthy, rng.choice(onsets, size=len(healthy))):
            lead = E.customer_timing(by.get(cid, []), pd.Timestamp(onset), E.SNAPSHOT_DAY, P.WINDOW)["lead_days"]
            total += 1
            for n in HORIZONS:
                hits[n] += bool(pd.notna(lead) and lead >= -n)
    out = {f"det{n}": int((d.lead_days >= -n).sum()) for n in HORIZONS}
    return out | {f"chance{n}": round(hits[n] / total, 4) for n in HORIZONS} | dict(decliners=int(len(d)))


_LOSS: dict = {}


def loss_paths(regime: str, seed: int):
    """Hidden share-loss path per customer (evaluation only)."""
    if (regime, seed) not in _LOSS:
        from washeej.sim import team_generator_v3 as G
        n = P.name(regime, seed)
        cfg = json.loads((config.SYNTH / n / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        sim = G.simulate(cfg["seed"], G.V3Config(n_customers=cfg["n_customers"], months=cfg["months"], regime=regime,
                                                 decline_share=cfg["decline_share"]), truth_only=True)
        _LOSS[(regime, seed)] = (sim["start"], {f"{n}:{k}": v for k, v in sim["loss"].items()})
    return _LOSS[(regime, seed)]


def value_of_warning(fires: pd.DataFrame, regime: str = "central") -> dict:
    """For decliners detected within 90 days: share of business already lost at the end of the first warned month, and
    whether the warning arrived before the move was complete."""
    truth = P.pool(regime, SEEDS, "truth")
    o = P.outcomes(fires, truth)
    d = o[(o.role == "decline") & (o.lead_days >= -90)]
    done = truth.set_index("customer_id").legacy_onset_month
    lost, before = [], []
    for r in d.itertuples():
        seed = int(r.customer_id.split(":")[0][-1])
        start, paths = loss_paths(regime, seed)
        path = paths[r.customer_id]
        day = min((r.first_month + pd.offsets.MonthEnd(0) - start).days, len(path) - 1)
        lost.append(float(path[max(day, 0)]))
        before.append(E.available_date(r.first_month) < done[r.customer_id] + pd.offsets.MonthEnd(0))
    return dict(detected=int(len(d)), median_share_lost=round(float(np.median(lost)), 3) if lost else None,
                before_move_complete=round(float(np.mean(before)), 3) if before else None)


# ===================================================================================== candidate flags
def rule_fit(seeds, cols, budget: int, max_rules: int, replace: bool) -> list[tuple]:
    f, truth, orig = (P.pool("central", seeds, x) for x in ("f", "truth", "orig"))
    base = P.outcomes(orig, truth)
    warned = set() if replace else set(base[(base.role == "healthy") & base.any_flag].customer_id)
    caught = set() if replace else set(base[(base.role == "decline") & (base.lead_days >= -60)].customer_id)
    onset = f.customer_id.map(truth.set_index("customer_id").change_onset_month)
    rel = (f.month.dt.year - onset.dt.year) * 12 + f.month.dt.month - onset.dt.month
    counts = f.assign(ok=(f.role == "decline") & (f.lead >= -60) & (rel >= -P.WINDOW))[["customer_id", "month", "ok"]]
    options = []
    for q in (0.95, 0.98, 0.99, 0.995, 0.998):
        for c, thr in P.thresholds(f, [c for c in cols if c not in P.EXPLAINS], q).items():
            if c in P.BINARY and q != 0.95:
                continue
            for persist in (1, 2):
                r = P.rule_raw(f.assign(early_ok=False), (c, thr, persist))
                ok = counts.loc[r.index]
                dec = set(ok[ok.ok].customer_id) - caught
                hl = set(r[r.role == "healthy"].customer_id) - warned
                if dec and len(hl) <= budget:
                    options.append(((c, thr, persist), dec, hl))
    chosen, got_d, got_h = [], set(), set()
    for _ in range(max_rules):
        best = None
        for rule, dec, hl in options:
            nd, nh = len(dec - got_d), len(got_h | hl)
            if nh <= budget and nd > 0:
                key = (nd / (nh - len(got_h) + 1), nd) if not replace else (nd - 0.25 * (nh - len(got_h)), nd)
                if best is None or key > best[0]:
                    best = (key, rule, dec, hl)
        if best is None:
            break
        chosen.append(best[1]); got_d |= best[2]; got_h |= best[3]
    return chosen


def healthy_budget(seeds, replace: bool) -> int:
    if not replace:
        return ADD_BUDGET
    base = P.outcomes(P.pool("central", seeds, "orig"), P.pool("central", seeds, "truth"))
    return int(base[base.role == "healthy"].any_flag.sum())


def model_threshold(seeds, cols, kind: str, label: str, replace: bool, citable: dict) -> float:
    sc = pd.concat([P.prob(fit([k for k in seeds if k != s], cols, kind, label), "central", s, cols) for s in seeds], ignore_index=True)
    h = sc[sc.role == "healthy"]
    if not replace:
        base = P.outcomes(P.pool("central", seeds, "orig"), P.pool("central", seeds, "truth"))
        h = h[~h.customer_id.isin(set(base[(base.role == "healthy") & base.any_flag].customer_id))]
    h = h[P.citable_mask(h, citable)]
    top = h.groupby("customer_id").p.max().sort_values(ascending=False)
    n = healthy_budget(seeds, replace)
    return float(top.iloc[n]) if len(top) > n else 0.0


def citable_thresholds(f: pd.DataFrame, cols) -> dict:
    return P.thresholds(f, [c for c in cols if c not in P.EXPLAINS], 0.98)


def candidate_flags(kind: str, cols, replace: bool, label: str = "onset") -> tuple[dict, dict]:
    """Per regime and held-out seed: the candidate's own flags. Everything is chosen on central data of the other seeds."""
    flags, fitted = {r: {} for r in REGIMES}, {}
    for s in SEEDS:
        others = [k for k in SEEDS if k != s]
        if kind == "rules":
            rules = rule_fit(others, cols, healthy_budget(others, replace), 6 if replace else 3, replace)
            fitted[s] = [(c, round(t, 4), p) for c, t, p in rules]
            for r in REGIMES:
                flags[r][s] = P.rule_fires(r, s, rules)
        else:
            cit = citable_thresholds(P.pool("central", others, "f"), cols)
            thr = model_threshold(others, cols, kind, label, replace, cit)
            model = fit(others, cols, kind, label)
            fitted[s] = round(thr, 4)
            for r in REGIMES:
                sc = P.prob(model, r, s, cols)
                flags[r][s] = P.suppress3(sc.loc[(sc.p > thr) & P.citable_mask(sc, cit), ["customer_id", "month"]])
    return flags, fitted


def final_fires(own: dict, regime: str, replace: bool) -> pd.DataFrame:
    mine = P.union(*own.values()) if any(len(v) for v in own.values()) else P.pool(regime, SEEDS, "orig").iloc[0:0]
    return mine if replace else P.union(P.pool(regime, SEEDS, "orig"), mine)


def assess(label: str, own: dict, replace: bool) -> dict:
    """own: {regime: {seed: flags}}."""
    per = {}
    for r in REGIMES:
        drop = {s: P.load(r, s)["orig"] for s in SEEDS} if replace else None
        c = P.compare(own[r], r, drop)
        truth, orig = P.pool(r, SEEDS, "truth"), P.pool(r, SEEDS, "orig")
        c["original"] |= after_metrics(orig, truth)
        c["candidate"] |= after_metrics(final_fires(own[r], r, replace), truth)
        per[r] = c
    return dict(label=label, replace=replace, regimes=per, gate=gate(per),
                value=dict(original=value_of_warning(P.pool("central", SEEDS, "orig")),
                           candidate=value_of_warning(final_fires(own["central"], "central", replace))))


def gate(per: dict) -> dict:
    c = per["central"]
    o, k = c["original"], c["candidate"]
    path = [s for s, v in c["by_pathway"].items() if v["n"] >= 20 and (v["w90"][0] - v["w90"][1]) / v["n"] > 0.10]
    twins = [t for t, v in c["by_twin"].items() if v["warned"][1] - v["warned"][0] >= 5 and (v["warned"][1] - v["warned"][0]) / v["n"] > 0.05]
    out = dict(H1=k["det60"] - o["det60"] >= 15, H2=k["healthy_n"] - o["healthy_n"] <= 8,
               H3=o["precision"] - k["precision"] <= 0.03 and o["precision_without_S09"] - k["precision_without_S09"] <= 0.03,
               H4=k["early60_n"] >= o["early60_n"] and not path and all(v["candidate"]["det60"] >= v["original"]["det60"] for v in per.values()),
               H5=not twins)
    return out | dict(passed=all(out.values()), failing_pathways=path, failing_twins=twins)


HEAD = ("| Candidate | detected within 60 d (of 240; chance) | within 30 / 90 d | healthy warned | precision | early60 (n) | "
        "median share lost at warning | before move complete | gate |\n|---|---|---|---|---|---|---|---|---|")


def line(res: dict) -> str:
    c, g, v = res["regimes"]["central"], res["gate"], res["value"]["candidate"]
    o, k = c["original"], c["candidate"]
    pct = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"
    fails = ",".join(x for x in ("H1", "H2", "H3", "H4", "H5") if not g[x]) or "-"
    return (f"| {res['label']} | {o['det60']} -> {k['det60']} ({pct(k['chance60'])}) | {k['det30']} / {k['det90']} | {o['healthy_n']} -> {k['healthy_n']} | "
            f"{pct(o['precision'])} -> {pct(k['precision'])} | {o['early60_n']} -> {k['early60_n']} | {pct(v['median_share_lost'])} | "
            f"{pct(v['before_move_complete'])} | {'PASS' if g['passed'] else 'fail ' + fails} |")


# ===================================================================================== controls
def window_auc(cols, regime: str = "central") -> float:
    """AUC per customer, data months available 0-90 days after onset (healthy: after a pseudo-onset, same length)."""
    f = P.pool(regime, SEEDS, "f")
    rng = np.random.default_rng(E.CHANCE_SEED)
    pseudo = {}
    for s in SEEDS:
        t = P.load(regime, s)["truth"]
        onsets = t[t.role == "decline"].change_onset_month.dropna().to_numpy()
        healthy = sorted(t[t.role == "healthy"].customer_id)
        pseudo |= dict(zip(healthy, rng.choice(onsets, size=len(healthy))))
    h = f[f.role == "healthy"]
    lead = (pd.to_datetime(h.customer_id.map(pseudo)).to_numpy() - (h.month + pd.DateOffset(months=1)).to_numpy()) / np.timedelta64(1, "D")
    keys = set(zip(h.customer_id[(lead <= 0) & (lead >= -TRAIN_DAYS)], h.month[(lead <= 0) & (lead >= -TRAIN_DAYS)]))
    out = []
    for s in SEEDS:
        sc = P.prob(fit([k for k in SEEDS if k != s], cols, "lr"), regime, s, cols)
        d = sc[(sc.role == "decline") & (sc.lead <= 0) & (sc.lead >= -TRAIN_DAYS)].groupby("customer_id").p.max()
        hs = sc[[k in keys for k in zip(sc.customer_id, sc.month)]].groupby("customer_id").p.max()
        out.append(roc_auc_score(np.r_[np.ones(len(d)), np.zeros(len(hs))], np.r_[d.to_numpy(), hs.to_numpy()]))
    return round(float(np.mean(out)), 3)


def cost_curve(cols, kind: str) -> dict:
    """OPTIMISTIC bound (threshold read off the held-out seeds): detected within 60 days against healthy warned at any time."""
    models = {s: fit([k for k in SEEDS if k != s], cols, kind) for s in SEEDS}
    sc = pd.concat([P.prob(models[s], "central", s, cols) for s in SEEDS], ignore_index=True)
    truth, orig = P.pool("central", SEEDS, "truth"), P.pool("central", SEEDS, "orig")
    base = P.outcomes(orig, truth)
    warned = set(base[(base.role == "healthy") & base.any_flag].customer_id)
    n_orig = len(warned)
    out = {}
    for mode, budgets in (("added", (8, 26, 65)), ("instead", (n_orig // 4, n_orig // 2, n_orig))):
        h = sc[sc.role == "healthy"]
        if mode == "added":
            h = h[~h.customer_id.isin(warned)]
        top = h.groupby("customer_id").p.max().sort_values(ascending=False)
        for b in budgets:
            mine = P.suppress3(sc.loc[sc.p > float(top.iloc[b]), ["customer_id", "month"]])
            fires = P.union(orig, mine) if mode == "added" else mine
            o = P.outcomes(fires, truth)
            m = after_metrics(fires, truth)
            out[f"{mode} {b}"] = dict(healthy=int(o[o.role == "healthy"].any_flag.sum()), det60=m["det60"], chance60=m["chance60"])
    return out


def main_controls() -> None:
    all_cols = F.ALL
    res = dict(auc={k: {r: window_auc(c, r) for r in ("central",)} for k, c in
                    (("all indicators", all_cols), ("without the two artifact indicators", CLEAN),
                     ("also without late payroll files", [c for c in CLEAN if c != "pay_late_excess"]), ("monthly table only", MONTHLY))})
    truth, orig = P.pool("central", SEEDS, "truth"), P.pool("central", SEEDS, "orig")
    o = P.outcomes(orig, truth)
    res["original"] = after_metrics(orig, truth) | dict(healthy=int(o[o.role == "healthy"].any_flag.sum()))
    res["cost_curve"] = {f"{k} {n}": cost_curve(c, k) for k in ("lr", "hgb") for n, c in (("clean", CLEAN), ("monthly", MONTHLY))}
    print(json.dumps(res, indent=1))
    P.save("after_onset_controls", res)


# ===================================================================================== candidates
RUNS = [(f"{mode} {kind}, {data}", kind, data, mode == "replace", "onset")
        for mode in ("add-on", "replace") for kind in ("rules", "lr", "hgb") for data in ("all", "monthly")] + [
    (f"{mode} lr, {data}, recorded-outcome labels", "lr", data, mode == "replace", "recorded")
    for mode in ("add-on", "replace") for data in ("all", "monthly")]
DATA = dict(all=CLEAN, monthly=MONTHLY)


def run_one(label, kind, data, replace, lab, cols=None) -> dict:
    flags, fitted = candidate_flags(kind, cols or DATA[data], replace, lab)
    res = assess(label, flags, replace)
    res |= dict(fitted=fitted, kind=kind, data=data, labels=lab)
    return res


def main_candidates() -> None:
    out = []
    print(HEAD)
    for spec in RUNS:
        res = run_one(*spec)
        out.append(res)
        print(line(res), flush=True)
        label, kind, data, replace, lab = spec
        uses_late = data == "all" and (kind != "rules" or any(c == "pay_late_excess" for v in res["fitted"].values() for c, _, _ in v))
        if res["gate"]["passed"] and uses_late:                                     # H6
            alt = run_one(label + " (no late payroll files)", kind, data, replace, lab, [c for c in CLEAN if c != "pay_late_excess"])
            res["gate"]["H6"] = alt["gate"]["passed"]
            out.append(alt)
            print(line(alt), flush=True)
        P.save("after_onset_candidates", out)
    c = out[0]["regimes"]["central"]["original"]
    v = out[0]["value"]["original"]
    print(f"\noriginal: det30/60/90 {c['det30']}/{c['det60']}/{c['det90']} of {c['decliners']}, chance60 {c['chance60']}, healthy {c['healthy_n']}, "
          f"median share lost {v['median_share_lost']}, before move complete {v['before_move_complete']}")


# ===================================================================================== older-data regression guard (A5)
def old_features(name: str) -> pd.DataFrame:
    pub = config.SYNTH / name / "public"
    f = F.monthly_only(pd.read_parquet(pub / "monthly.parquet"), pd.read_parquet(pub / "data_coverage.parquet"),
                       pd.read_parquet(pub / "customers.parquet")[["customer_id", "sector"]])
    return E.prefix(f[f.mi >= P.FIRST_MI], name).reset_index(drop=True)


def transfer(kind: str, replace: bool, lab: str = "onset") -> dict:
    """The candidate as it would be frozen (all three central seeds) on the older generator's seen holdout, monthly data only."""
    f_all = P.pool("central", SEEDS, "f")
    if kind == "rules":
        rules = rule_fit(list(SEEDS), MONTHLY, healthy_budget(list(SEEDS), replace), 6 if replace else 3, replace)
    else:
        cit = citable_thresholds(f_all, MONTHLY)
        thr = model_threshold(list(SEEDS), MONTHLY, kind, lab, replace, cit)
        model = fit(list(SEEDS), MONTHLY, kind, lab)
    mine, orig, truth = [], [], []
    for n in HOLDOUT:
        f = old_features(n)
        if kind == "rules":
            g = f.assign(early_ok=False, role="")
            raw = P.union(*[P.rule_raw(g, r) for r in rules]) if rules else f.iloc[0:0]
        else:
            p = np.where(f.received, model.predict_proba(P.matrix(f, MONTHLY))[:, 1], 0.0)
            raw = f[(p > thr) & P.citable_mask(f, cit)]
        mine.append(P.suppress3(raw[["customer_id", "month"]]))
        orig.append(E.prefix(E.load_scored(n)["flags"]["WASHEEJ warning"], n)[["customer_id", "month"]])
        truth.append(E.prefix(E._public(n)[0], n))
    mine, orig, truth = (pd.concat(x, ignore_index=True) for x in (mine, orig, truth))
    out = {}
    for k, fl in (("original", orig), ("candidate", mine if replace else P.union(orig, mine))):
        o = E.customer_outcomes(fl, truth, E.GROUPS["v2"])
        pm = E.primary_metrics(o)
        h = o[o.role == "healthy"]
        out[k] = dict(w90=pm["recall_w90"]["rate"], precision=pm["precision"]["rate"], early60=pm["recall_early60"]["rate"],
                      healthy=round(float(h.any_flag.mean()), 4), healthy_n=int(h.any_flag.sum()))
    o, k = out["original"], out["candidate"]
    out["A5_passed"] = bool(k["healthy"] - o["healthy"] <= 0.005 and o["w90"] - k["w90"] <= 0.02)
    return out


def main_transfer() -> None:
    res = {}
    for mode in ("add-on", "replace"):
        for kind, lab in (("rules", "onset"), ("lr", "onset"), ("hgb", "onset"), ("lr", "recorded")):
            key = f"{mode} {kind}, monthly" + (", recorded-outcome labels" if lab == "recorded" else "")
            res[key] = transfer(kind, mode == "replace", lab)
            print(key, res[key], flush=True)
    P.save("after_onset_transfer", res)


# ===================================================================================== what carries the gain (diagnostic)
PAYER_STOP = ("payer_lost_n", "payer_lost_share", "payer_count_ratio")


def detected60(fires: pd.DataFrame) -> pd.DataFrame:
    o = P.outcomes(fires, P.pool("central", SEEDS, "truth"))
    d = o[o.role == "decline"]
    return d.assign(det60=d.lead_days >= -60, seed=d.customer_id.str.split(":").str[0].str[-1])


def main_drivers() -> None:
    """The passing form (add-on logistic, recorded-outcome labels) with parts of the data removed."""
    sets = {"all (clean)": CLEAN,
            "no late payroll files": [c for c in CLEAN if c != "pay_late_excess"],
            "no payer indicators": [c for c in CLEAN if c not in F.CATEGORIES["payers"]],
            "no payer-stopping indicators": [c for c in CLEAN if c not in PAYER_STOP],
            "no payroll-file indicators": [c for c in CLEAN if c not in F.CATEGORIES["payroll"]],
            "no payer-stopping, no payroll-file": [c for c in CLEAN if c not in PAYER_STOP and c not in F.CATEGORIES["payroll"]],
            "no balances": [c for c in CLEAN if c not in F.CATEGORIES["balances"]],
            "no own-account": [c for c in CLEAN if c not in F.CATEGORIES["own_account"]],
            "no card sales": [c for c in CLEAN if c not in F.CATEGORIES["card_sales"]],
            "no engagement": [c for c in CLEAN if c not in F.CATEGORIES["engagement"]],
            "no notes": [c for c in CLEAN if c not in F.CATEGORIES["notes"]],
            "no notes, no late payroll files": [c for c in CLEAN if c not in F.CATEGORIES["notes"] and c != "pay_late_excess"]}
    orig = P.pool("central", SEEDS, "orig")
    base = detected60(orig)
    res = {}
    print("| indicators | detected within 60 d | healthy warned | precision | by seed (added) | gate |\n|---|---|---|---|---|---|")
    for label, cols in sets.items():
        flags, _ = candidate_flags("lr", cols, False, "recorded")
        r = assess(label, flags, False)
        fires = final_fires(flags["central"], "central", False)
        d = detected60(fires)
        by_seed = (d.groupby("seed").det60.sum() - base.groupby("seed").det60.sum()).astype(int).to_dict()
        by_path = {s: [int(base[base.scenario == s].det60.sum()), int(g.det60.sum()), int(len(g))] for s, g in d.groupby("scenario")}
        c = r["regimes"]["central"]
        res[label] = dict(det60=c["candidate"]["det60"], healthy=c["candidate"]["healthy_n"], precision=c["candidate"]["precision"],
                          added_by_seed=by_seed, by_pathway_det60=by_path, by_twin=c["by_twin"], gate=r["gate"])
        print(f"| {label} | {c['candidate']['det60']} | {c['candidate']['healthy_n']} | {100 * c['candidate']['precision']:.1f}% | {by_seed} | "
              f"{'PASS' if r['gate']['passed'] else 'fail'} |", flush=True)
        P.save("after_onset_drivers", res)
    x = res["no notes, no late payroll files"]
    print("pathway [original, candidate, n]:", x["by_pathway_det60"])
    print("twins:", {k: v["warned"] + [v["n"]] for k, v in x["by_twin"].items()})


# ===================================================================================== the same customers, sooner or later?
def first_warning(fires: pd.DataFrame, regime: str = "central") -> pd.DataFrame:
    """Decliners detected within 90 days of onset: first valid warned month, its lead and the share already lost then."""
    truth = P.pool(regime, SEEDS, "truth")
    o = P.outcomes(fires, truth)
    d = o[(o.role == "decline") & (o.lead_days >= -90)]
    rows = []
    for r in d.itertuples():
        start, paths = loss_paths(regime, int(r.customer_id.split(":")[0][-1]))
        path = paths[r.customer_id]
        day = min((r.first_month + pd.offsets.MonthEnd(0) - start).days, len(path) - 1)
        rows.append(dict(customer_id=r.customer_id, lead=r.lead_days, lost=float(path[max(day, 0)])))
    return pd.DataFrame(rows).set_index("customer_id")


def paired(own: dict) -> dict:
    """An add-on can only add warnings, so for customers both systems detect its first warning is the same or earlier."""
    a = first_warning(P.pool("central", SEEDS, "orig"))
    b = first_warning(final_fires(own, "central", False))
    j = a.join(b.add_suffix("_c"), how="inner")
    sooner = j[j.lead_c > j.lead]
    new = b.loc[b.index.difference(a.index)]
    med = lambda x: None if not len(x) else round(float(np.median(x)), 3)
    return dict(both=int(len(j)), warned_sooner=int(len(sooner)), median_days_gained_when_sooner=med(sooner.lead_c - sooner.lead),
                median_share_lost_original_when_sooner=med(sooner.lost), median_share_lost_candidate_when_sooner=med(sooner.lost_c),
                candidate_only=int(len(new)), candidate_only_median_share_lost=med(new.lost),
                lost_by_candidate=int(len(a.index.difference(b.index))))


# ===================================================================================== the frozen specification
SPEC_COLS = [c for c in CLEAN if c not in F.CATEGORIES["notes"] and c != "pay_late_excess"]
SPEC_BUDGET = 8                      # extra healthy customers on the three seeds' out-of-fold scores (5 was used on two seeds)
SPEC_FILE = config.ROOT / "deliverables" / "data_intelligence" / "11_frozen_candidate.json"


def build_spec() -> dict:
    """Everything that defines the candidate, from CENTRAL development data of all three seeds."""
    cit = citable_thresholds(P.pool("central", SEEDS, "f"), SPEC_COLS)
    oof = pd.concat([P.prob(fit([k for k in SEEDS if k != s], SPEC_COLS, "lr", "recorded"), "central", s, SPEC_COLS) for s in SEEDS],
                    ignore_index=True)
    orig, truth = P.pool("central", SEEDS, "orig"), P.pool("central", SEEDS, "truth")
    base = P.outcomes(orig, truth)
    h = oof[(oof.role == "healthy") & ~oof.customer_id.isin(set(base[(base.role == "healthy") & base.any_flag].customer_id))]
    top = h[P.citable_mask(h, cit)].groupby("customer_id").p.max().sort_values(ascending=False)
    thr = float(top.iloc[SPEC_BUDGET])
    mine = P.suppress3(oof.loc[(oof.p > thr) & P.citable_mask(oof, cit), ["customer_id", "month"]])
    m = fit(list(SEEDS), SPEC_COLS, "lr", "recorded")
    sc, lr = m.steps[0][1], m.steps[1][1]
    both = P.union(orig, mine)
    o = P.outcomes(both, truth)
    expect = dict(note="out-of-fold development scores at this threshold; not a validation result",
                  det60=[after_metrics(orig, truth)["det60"], after_metrics(both, truth)["det60"]],
                  healthy=[int(base[base.role == "healthy"].any_flag.sum()), int(o[o.role == "healthy"].any_flag.sum())])
    return dict(label=config.SYNTHETIC_LABEL, trained_on=[P.name("central", s) for s in SEEDS], labels="recorded", columns=SPEC_COLS,
                healthy_budget=SPEC_BUDGET, threshold=thr, citable=cit, suppression_months=P.SUPPRESS, first_month_index=P.FIRST_MI,
                mean=sc.mean_.tolist(), scale=sc.scale_.tolist(), coef=lr.coef_[0].tolist(), intercept=float(lr.intercept_[0]),
                development_expectation=expect)


def spec_fires(spec: dict, f: pd.DataFrame) -> pd.DataFrame:
    """Apply the frozen numbers to indicator rows. No fitting here."""
    X = P.matrix(f, spec["columns"]).to_numpy(dtype=float)
    z = (X - np.array(spec["mean"])) / np.array(spec["scale"])
    p = 1 / (1 + np.exp(-(z @ np.array(spec["coef"]) + spec["intercept"])))
    ok = f.received.to_numpy(dtype=bool) & (p > spec["threshold"]) & P.citable_mask(f, spec["citable"])
    return P.suppress3(f.loc[ok, ["customer_id", "month"]])


def score_set(spec: dict, names: list[str]) -> dict:
    """Original against original plus the frozen candidate on the named datasets of ONE regime."""
    orig, mine, truth, cust = [], [], [], []
    for n in names:
        t, c, _, _ = E._public(n)
        truth.append(E.with_onset(E.prefix(t, n), "primary"))
        cust.append(E.prefix(c, n))
        f = F.features(n)
        mine.append(spec_fires(spec, E.prefix(f[f.mi >= spec["first_month_index"]], n).reset_index(drop=True)))
        orig.append(E.prefix(E.load_scored(n)["flags"]["WASHEEJ warning"], n)[["customer_id", "month"]])
    orig, mine, truth, cust = (pd.concat(x, ignore_index=True) for x in (orig, mine, truth, cust))
    out = {}
    for k, fl in (("original", orig), ("candidate", P.union(orig, mine))):
        o = P.outcomes(fl, truth)
        pm = E.primary_metrics(o)
        h, d = o[o.role == "healthy"], o[o.role == "decline"]
        out[k] = after_metrics(fl, truth) | dict(healthy_n=int(h.any_flag.sum()), healthy_rate=float(h.any_flag.mean()),
                                                 precision=pm["precision"]["rate"], precision_without_S09=pm["precision_without_S09"]["rate"],
                                                 early60_n=int(d.early60.sum()))
        out[f"{k}_outcomes"] = o.assign(det60=(o.role == "decline") & (o.lead_days >= -60))
    j = out.pop("original_outcomes").merge(out.pop("candidate_outcomes")[["customer_id", "det60", "any_flag", "w90"]], on="customer_id",
                                           suffixes=("", "_c")).merge(truth[["customer_id", "scenario_secondary"]], on="customer_id")
    d, h = j[j.role == "decline"], j[j.role == "healthy"]
    from eval.early_model import mcnemar_exact
    out["mcnemar_p"] = mcnemar_exact(int((d.det60_c & ~d.det60).sum()), int((~d.det60_c & d.det60).sum()))
    out["by_pathway"] = {s: dict(n=int(len(g)), w90=[int(g.w90.sum()), int(g.w90_c.sum())]) for s, g in d.groupby("scenario")}
    out["by_twin"] = {}
    for t in sorted(set(h.scenario)):
        g = h[(h.scenario == t) | (h.scenario_secondary == t)]
        out["by_twin"][t] = dict(n=int(len(g)), warned=[int(g.any_flag.sum()), int(g.any_flag_c.sum())])
    return out


def validation_rules(per: dict) -> dict:
    """Amendment section 6: V1 and protocol 06 A2-A4, plus no loss of early60. A5 is skipped (event data); A6 is not decided here."""
    c = per["central"]
    o, k = c["original"], c["candidate"]
    v1 = (k["det60"] - o["det60"]) / o["decliners"] >= 0.05 and c["mcnemar_p"] < 0.05 and all(
        v["candidate"]["det60"] >= v["original"]["det60"] for v in per.values())
    a2 = all(v["candidate"]["healthy_rate"] - v["original"]["healthy_rate"] <= 0.005 + 1e-9 for v in per.values())
    a3 = all(v["original"][m] - v["candidate"][m] <= 0.03 + 1e-9 for v in per.values() for m in ("precision", "precision_without_S09"))
    a4 = not [s for s, v in c["by_pathway"].items() if v["n"] >= 20 and (v["w90"][0] - v["w90"][1]) / v["n"] > 0.10] and not [
        t for t, v in c["by_twin"].items() if v["warned"][1] - v["warned"][0] >= 5 and (v["warned"][1] - v["warned"][0]) / v["n"] > 0.05]
    early = all(v["candidate"]["early60_n"] >= v["original"]["early60_n"] for v in per.values())
    out = dict(V1=bool(v1), A2=bool(a2), A3=bool(a3), A4=bool(a4), early60_not_lower=bool(early))
    return out | dict(passed=all(out.values()))


def main_freeze() -> None:
    spec = build_spec()
    SPEC_FILE.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    print(json.dumps({k: spec[k] for k in ("columns", "healthy_budget", "threshold", "development_expectation")}, indent=1))


def main_paired() -> None:
    flags, _ = candidate_flags("lr", SPEC_COLS, False, "recorded")
    res = paired(flags["central"])
    print(json.dumps(res, indent=1))
    P.save("after_onset_paired", res)


# ===================================================================================== beside the validation score (no new choices)
def report_sets(spec: dict, names: list[str]) -> dict:
    """Context for a scored set, central regime: every harness system (baselines included) on the same customers, and the
    both-detect / candidate-only split. Reads cached engine flags; changes nothing about the candidate."""
    from washeej.sim import team_generator_v3 as G
    truth, flags, mine, paths = [], {}, [], {}
    for n in names:
        truth.append(E.with_onset(E.prefix(E._public(n)[0], n), "primary"))
        for k, v in E.load_scored(n)["flags"].items():
            flags.setdefault(k, []).append(E.prefix(v, n)[["customer_id", "month"]])
        f = F.features(n)
        mine.append(spec_fires(spec, E.prefix(f[f.mi >= spec["first_month_index"]], n).reset_index(drop=True)))
        cfg = json.loads((config.SYNTH / n / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        known = G.V3Config.__dataclass_fields__
        sim = G.simulate(cfg["seed"], G.V3Config(**{k: v for k, v in cfg.items() if k in known}), truth_only=True)
        paths |= {f"{n}:{k}": (sim["start"], v) for k, v in sim["loss"].items()}
    truth, mine = pd.concat(truth, ignore_index=True), pd.concat(mine, ignore_index=True)
    flags = {k: pd.concat(v, ignore_index=True) for k, v in flags.items()}
    flags["WASHEEJ warning + candidate"] = P.union(flags["WASHEEJ warning"], mine)
    systems = {}
    for k, fl in flags.items():
        o = P.outcomes(fl, truth)
        m, pm = after_metrics(fl, truth), E.primary_metrics(o)
        systems[k] = dict(det30=m["det30"], det60=m["det60"], det90=m["det90"], chance60=m["chance60"], decliners=m["decliners"],
                          healthy=int(o[o.role == "healthy"].any_flag.sum()), healthy_n=int((o.role == "healthy").sum()),
                          precision=pm["precision"]["rate"], early60=pm["recall_early60"]["rate"], w90=pm["recall_w90"]["rate"])

    def first(fl):
        o = P.outcomes(fl, truth)
        rows = {}
        for r in o[(o.role == "decline") & (o.lead_days >= -90)].itertuples():
            start, path = paths[r.customer_id]
            day = min((r.first_month + pd.offsets.MonthEnd(0) - start).days, len(path) - 1)
            rows[r.customer_id] = (r.lead_days, float(path[max(day, 0)]))
        return pd.DataFrame.from_dict(rows, orient="index", columns=["lead", "lost"])

    a, b = first(flags["WASHEEJ warning"]), first(flags["WASHEEJ warning + candidate"])
    j = a.join(b.add_suffix("_c"), how="inner")
    sooner, new = j[j.lead_c > j.lead], b.loc[b.index.difference(a.index)]
    med = lambda x: None if not len(x) else round(float(np.median(x)), 3)
    return dict(systems=systems, paired=dict(
        both=int(len(j)), warned_sooner=int(len(sooner)), median_days_gained_when_sooner=med(sooner.lead_c - sooner.lead),
        candidate_only=int(len(new)), candidate_only_median_share_lost=med(new.lost),
        median_share_lost_original=med(a.lost), median_share_lost_with_candidate=med(b.lost)))


def main_validation_report() -> None:
    if not (config.RESULTS / "data_intelligence" / "phase4_after_onset_validation.json").exists():
        raise SystemExit("refused: nothing has been scored on validation")
    spec = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    res = dict(label=config.SYNTHETIC_LABEL) | report_sets(spec, [f"team_v41_central_val{i}" for i in SEEDS])
    P.save("after_onset_validation_context", res)
    print(json.dumps(res, indent=1, ensure_ascii=False))


# ===================================================================================== sealed test (amendment section 11)
TEST_NUMBERS = (1, 2, 3, 4)                                          # seeds 73011-73014
SEALED = "after_onset_sealed_test"


def test_names(regime: str) -> list[str]:
    return [f"team_v41_{regime}_test{i}" for i in TEST_NUMBERS]


def decliner_variants(truth: pd.DataFrame, seed: int, cfg) -> pd.DataFrame:
    """Which unseen variant each decliner got (hidden; evaluation only). Severity is not stored in the truth table, so it is
    re-derived from the generator's own variant stream; the stored shape and combination labels are checked against it."""
    from washeej.sim import team_generator_v3 as G
    base_id = (seed % 90) * 1000 + 1000
    rows = []
    for r in truth[truth.role == "decline"].itertuples():
        v = G._variant(seed, int(r.customer_id[3:]) - base_id - 1, "decline", r.scenario_id, cfg)
        names = ",".join(x for x in (v["shape"], "P01+P07" if v["combo"] else None) if x)
        assert names == r.variant, f"variant mismatch for {r.customer_id}: {names!r} != {r.variant!r}"
        rows.append(dict(customer_id=r.customer_id, variant=names, severity=float(v["severity"])))
    return pd.DataFrame(rows)


def variant_groups(v: pd.DataFrame) -> dict:
    has = lambda name: set(v.customer_id[[name in x.split(",") for x in v.variant]])
    return {"standard shape": set(v.customer_id[v.variant == ""]), "two_phase": has("two_phase"),
            "logistic_late": has("logistic_late"), "P01+P07": has("P01+P07"),
            "severity x0.9": set(v.customer_id[v.severity == 0.9]), "severity x1.1": set(v.customer_id[v.severity == 1.1])}


def variant_breakdown(spec: dict, names: list[str]) -> dict:
    """Detected within 60 and 90 days, original and with the candidate, by unseen variant. Changes no pass rule."""
    from washeej.sim import team_generator_v3 as G
    truth, orig, mine, variants = [], [], [], []
    for n in names:
        t = E._public(n)[0]
        cfg = json.loads((config.SYNTH / n / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        v3cfg = G.V3Config(**{k: v for k, v in cfg.items() if k in G.V3Config.__dataclass_fields__})
        variants.append(E.prefix(decliner_variants(t, cfg["seed"], v3cfg), n))
        truth.append(E.with_onset(E.prefix(t, n), "primary"))
        f = F.features(n)
        mine.append(spec_fires(spec, E.prefix(f[f.mi >= spec["first_month_index"]], n).reset_index(drop=True)))
        orig.append(E.prefix(E.load_scored(n)["flags"]["WASHEEJ warning"], n)[["customer_id", "month"]])
    truth, orig, mine, variants = (pd.concat(x, ignore_index=True) for x in (truth, orig, mine, variants))
    a, b = P.outcomes(orig, truth), P.outcomes(P.union(orig, mine), truth)
    out = {}
    for label, ids in variant_groups(variants).items():
        x, y = a[a.customer_id.isin(ids)], b[b.customer_id.isin(ids)]
        out[label] = dict(n=int(len(x)), det60=[int((x.lead_days >= -60).sum()), int((y.lead_days >= -60).sum())],
                          det90=[int((x.lead_days >= -90).sum()), int((y.lead_days >= -90).sum())])
    return out


def main_sealed_test(approved: bool) -> None:
    """Once. Refuses without the flag, and refuses if a result already exists."""
    if not approved:
        raise SystemExit("refused: the sealed test needs the user's approval of 10_AfterOnset_Amendment.md section 11")
    if (config.RESULTS / "data_intelligence" / f"phase4_{SEALED}.json").exists():
        raise SystemExit("refused: the sealed test has already been scored; read the saved result")
    spec = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    per = {r: score_set(spec, test_names(r)) for r in REGIMES}
    res = dict(label=config.SYNTHETIC_LABEL, rules=validation_rules(per), regimes=per)
    P.save(SEALED, res)
    print(json.dumps(dict(rules=res["rules"], central={k: per["central"][k] for k in ("original", "candidate", "mcnemar_p")}), indent=1))


def main_sealed_report() -> None:
    """Context for the scored test: baselines, same-or-sooner split, unseen variants."""
    if not (config.RESULTS / "data_intelligence" / f"phase4_{SEALED}.json").exists():
        raise SystemExit("refused: the sealed test has not been scored")
    spec = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    res = dict(label=config.SYNTHETIC_LABEL) | report_sets(spec, test_names("central"))
    res["variants"] = {r: variant_breakdown(spec, test_names(r)) for r in REGIMES}
    P.save(SEALED + "_context", res)
    print(json.dumps(res, indent=1, ensure_ascii=False))


def main_validate(approved: bool) -> None:
    """One validation version out of three. Refuses without the flag, which is used only after the user's yes."""
    if not approved:
        raise SystemExit("refused: validation needs the user's approval of 10_AfterOnset_Amendment.md sections 6 and 9")
    if (config.RESULTS / "data_intelligence" / "phase4_after_onset_validation.json").exists():
        raise SystemExit("refused: validation has already been scored; read the saved result")
    spec = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    per = {r: score_set(spec, [f"team_v41_{r}_val{i}" for i in SEEDS]) for r in REGIMES}
    res = dict(label=config.SYNTHETIC_LABEL, rules=validation_rules(per), regimes=per)
    P.save("after_onset_validation", res)
    print(json.dumps(dict(rules=res["rules"], central={k: per["central"][k] for k in ("original", "candidate", "mcnemar_p")}), indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = {"controls": main_controls, "candidates": main_candidates, "transfer": main_transfer, "drivers": main_drivers,
            "paired": main_paired, "freeze": main_freeze, "validation-report": main_validation_report,
            "sealed-test-report": main_sealed_report}
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=[*cmds, "validate", "sealed-test"])
    ap.add_argument("--approved-by-user", action="store_true")
    a = ap.parse_args()
    gated = {"validate": main_validate, "sealed-test": main_sealed_test}
    gated[a.cmd](a.approved_by_user) if a.cmd in gated else cmds[a.cmd]()

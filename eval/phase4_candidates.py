"""Phase 4.2: visibility check and candidates on generator-v3.1 DEVELOPMENT data. SYNTHETIC DATA ONLY.

  python -m eval.phase4_candidates visibility
  python -m eval.phase4_candidates candidates
  python -m eval.phase4_candidates diagnostics     # ablation and false-alarm cost; not candidates
  python -m eval.phase4_candidates controls        # positive controls and a generator property
  python -m eval.phase4_candidates ceiling         # same-regime fit; not a candidate

Pre-registration: deliverables/data_intelligence/09_Experiment_Register.md (indicators, order, gate). Everything fitted or
chosen for seed s uses CENTRAL development data of the other seeds only. Experiment only: nothing here is in the product
path. Validation and test datasets cannot be named. Hidden truth is joined after the indicators are built.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from eval import benchmark as B
from eval import early_eval as E
from eval import event_features as F
from washeej import config

REGIMES = ("pessimistic", "central", "optimistic", "favourable")
SEEDS = (1, 2, 3)
OUT = config.RESULTS / "data_intelligence"
WINDOW, FIRST_MI, SUPPRESS = E.WINDOW_BY_GROUP["v4"], E.ELIGIBLE_FROM, 3
LOW = {"payer_count_ratio", "collections_ratio", "bal_mean_ratio", "bal_min_ratio", "buffer_ratio", "pay_benef_ratio", "pay_files_ratio",
       "card_ratio", "logins_ratio", "users_ratio", "inflow_ratio", "outflow_ratio", "m_balance_ratio", "headcount_ratio", "payroll_amt_ratio"}
BINARY = {c for c in F.ALL if c.startswith("note_")} | {"fac_early_repay", "fac_renewal"}
EXPLAINS = {"fac_renewal", "note_seasonal_explanation"}                 # benign explanations: never a warning rule
BUDGET_G1, BUDGET_G2 = 15, 8
FIT_BUDGET = 5                                                          # G2 scaled to the two fitting seeds
NAMES = {"fac_early_repay": "facility repaid early"}


# ===================================================================================== data
def name(regime: str, seed: int) -> str:
    assert regime in REGIMES and seed in SEEDS                          # development sets only
    return f"team_v41_{regime}_dev{seed}"


_CACHE: dict = {}


def load(regime: str, seed: int) -> dict:
    key = (regime, seed)
    if key not in _CACHE:
        n = name(regime, seed)
        truth, cust, _, _ = E._public(n)
        truth = E.with_onset(E.prefix(truth, n), "primary")
        f = F.features(n)
        f = E.prefix(f[f.mi >= FIRST_MI], n).reset_index(drop=True)
        t = truth.set_index("customer_id")
        f["role"] = t.role.reindex(f.customer_id).to_numpy()
        onset = t.change_onset_month.reindex(f.customer_id)
        avail = f.month + pd.DateOffset(months=1)
        f["lead"] = (onset.to_numpy() - avail.to_numpy()) / np.timedelta64(1, "D")
        rel = (f.month.dt.year - onset.dt.year.to_numpy()) * 12 + f.month.dt.month - onset.dt.month.to_numpy()
        f["early_ok"] = (f.role == "decline") & (f.lead >= 60) & (rel >= -WINDOW)          # a flag here counts as 60 days early
        orig = E.prefix(E.load_scored(n)["flags"]["WASHEEJ warning"], n)[["customer_id", "month"]]
        _CACHE[key] = dict(name=n, f=f, truth=truth, orig=orig, cust=E.prefix(cust, n))
    return _CACHE[key]


def pool(regime: str, seeds, part: str) -> pd.DataFrame:
    return pd.concat([load(regime, s)[part] for s in seeds], ignore_index=True)


# ===================================================================================== scoring
def outcomes(fires: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    return E.customer_outcomes(fires, truth, E.GROUPS["v4"], None, E.SNAPSHOT_DAY, WINDOW)


def suppress3(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cid, g in raw.sort_values("month").groupby("customer_id", sort=False):
        last = None
        for m in g.month:
            if last is None or m >= last + pd.DateOffset(months=SUPPRESS):
                rows.append((cid, m))
                last = m
    return pd.DataFrame(rows, columns=["customer_id", "month"])


def union(*fires) -> pd.DataFrame:
    return pd.concat([x[["customer_id", "month"]] for x in fires if len(x)], ignore_index=True).drop_duplicates()


def compare(extra_by_seed: dict, regime: str = "central", drop_by_seed: dict | None = None) -> dict:
    """Original warnings against original (minus `drop`) plus the candidate's flags, on the same customers."""
    truth, orig = pool(regime, SEEDS, "truth"), pool(regime, SEEDS, "orig")
    cust = pool(regime, SEEDS, "cust")
    extra = union(*extra_by_seed.values()) if any(len(v) for v in extra_by_seed.values()) else orig.iloc[0:0]
    kept = orig
    if drop_by_seed:
        drop = union(*drop_by_seed.values())
        kept = orig.merge(drop.assign(d=1), on=["customer_id", "month"], how="left")
        kept = kept[kept.d.isna()][["customer_id", "month"]]
    cand_fires = union(kept, extra)
    o, c = outcomes(orig, truth), outcomes(cand_fires, truth)
    res = {}
    for k, x, fl in (("original", o, orig), ("candidate", c, cand_fires)):
        pm = E.primary_metrics(x)
        d, h = x[x.role == "decline"], x[x.role == "healthy"]
        res[k] = dict(early60=pm["recall_early60"], early30=pm["recall_early30"], early90=pm["recall_early90"], w90=pm["recall_w90"],
                      chance60=E.chance_early(fl, x, truth, WINDOW)["early60"], precision=pm["precision"]["rate"],
                      precision_without_S09=pm["precision_without_S09"]["rate"], healthy=E._ci(h.any_flag.sum(), len(h)),
                      early60_n=int(d.early60.sum()), healthy_n=int(h.any_flag.sum()))
    j = o.set_index("customer_id")[["role", "scenario", "early60", "any_flag", "w90"]].join(
        c.set_index("customer_id")[["early60", "any_flag", "w90"]].add_suffix("_c")).join(
        truth.set_index("customer_id").scenario_secondary).join(cust.set_index("customer_id").sector)
    d, h = j[j.role == "decline"], j[j.role == "healthy"]
    res["added_early"] = int((d.early60_c & ~d.early60).sum())
    res["lost_early"] = int((~d.early60_c & d.early60).sum())
    res["added_healthy"] = int((h.any_flag_c & ~h.any_flag).sum())
    res["removed_healthy"] = int((~h.any_flag_c & h.any_flag).sum())
    res["by_pathway"] = {s: dict(n=int(len(g)), early60=[int(g.early60.sum()), int(g.early60_c.sum())], w90=[int(g.w90.sum()), int(g.w90_c.sum())])
                         for s, g in d.groupby("scenario")}
    twins = {}
    for t in sorted(set(h.scenario)):
        g = h[(h.scenario == t) | (h.scenario_secondary == t)]
        twins[t] = dict(n=int(len(g)), warned=[int(g.any_flag.sum()), int(g.any_flag_c.sum())])
    res["by_twin"] = twins
    return res


def gate(per_regime: dict) -> dict:
    c = per_regime["central"]
    o, k = c["original"], c["candidate"]
    g4_path = [s for s, v in c["by_pathway"].items() if v["n"] >= 20 and (v["w90"][0] - v["w90"][1]) / v["n"] > 0.10]
    g5 = [t for t, v in c["by_twin"].items() if v["warned"][1] - v["warned"][0] >= 5 and (v["warned"][1] - v["warned"][0]) / v["n"] > 0.05]
    out = dict(G1=k["early60_n"] - o["early60_n"] >= BUDGET_G1, G2=k["healthy_n"] - o["healthy_n"] <= BUDGET_G2,
               G3=(o["precision"] - k["precision"] <= 0.03) and (o["precision_without_S09"] - k["precision_without_S09"] <= 0.03),
               G4=not g4_path and all(v["candidate"]["early60_n"] >= v["original"]["early60_n"] for v in per_regime.values()), G5=not g5)
    return out | dict(passed=all(out.values()), failing_pathways=g4_path, failing_twins=g5)


# ===================================================================================== the healthy comparison window
def healthy_window(regime: str, f: pd.DataFrame) -> pd.DataFrame:
    """Healthy rows inside the early window of a pseudo-onset drawn from the decliner onsets of the same dataset, so that
    healthy customers get as many chances to score high as decliners do."""
    rng = np.random.default_rng(E.CHANCE_SEED)
    pseudo = {}
    for s in SEEDS:
        t = load(regime, s)["truth"]
        onsets = t[t.role == "decline"].change_onset_month.dropna().to_numpy()
        healthy = sorted(t[t.role == "healthy"].customer_id)
        pseudo |= dict(zip(healthy, rng.choice(onsets, size=len(healthy))))
    h = f[f.role == "healthy"]
    on = pd.to_datetime(h.customer_id.map(pseudo))
    lead = (on.to_numpy() - (h.month + pd.DateOffset(months=1)).to_numpy()) / np.timedelta64(1, "D")
    rel = ((h.month.dt.year - on.dt.year) * 12 + h.month.dt.month - on.dt.month).to_numpy()
    return h[(lead >= 60) & (rel >= -WINDOW)]


# ===================================================================================== visibility check (error analysis)
def thresholds(f: pd.DataFrame, cols, q: float) -> dict:
    h = f[f.role == "healthy"]
    out = {}
    for c in cols:
        if c in BINARY:
            out[c] = 1.0
        else:
            v = h[c].dropna()
            out[c] = float(v.quantile(1 - q if c in LOW else q))
    return out


def crosses(f: pd.DataFrame, col: str, thr: float) -> pd.Series:
    x = f[col]
    if col in BINARY:
        return x >= thr
    return (x < thr) if col in LOW else (x > thr)


def visibility(regime: str, q: float = 0.99) -> pd.DataFrame:
    """Decliners with a precursor of 60+ days (hidden truth, used for grouping only): share whose indicator crosses the
    healthy-quantile threshold 60+ days before onset, beside healthy customers at pseudo-onsets (same window)."""
    f, truth = pool(regime, SEEDS, "f"), pool(regime, SEEDS, "truth")
    target = set(truth[(truth.role == "decline") & truth.has_footprint.astype(bool) & (truth.lead_days_planned >= 60)].customer_id)
    h_win = healthy_window(regime, f)
    h = f[f.role == "healthy"]
    d_win = f[f.early_ok & f.customer_id.isin(target)]
    thr = thresholds(f, F.ALL, q)
    n_h = h.customer_id.nunique()
    rows = []
    for c in F.ALL:
        dk = d_win[crosses(d_win, c, thr[c])].customer_id.nunique()
        hk = h_win[crosses(h_win, c, thr[c])].customer_id.nunique()
        rows.append(dict(indicator=c, threshold=thr[c], decliners_hit=dk, decliners=len(target), decliner_rate=dk / max(len(target), 1),
                         healthy_rate=hk / n_h, lift=(dk / max(len(target), 1)) / max(hk / n_h, 1 / n_h)))
    return pd.DataFrame(rows).sort_values("lift", ascending=False)


# ===================================================================================== C1: rules
def rule_raw(f: pd.DataFrame, rule: tuple) -> pd.DataFrame:
    col, thr, persist = rule
    x = crosses(f, col, thr).fillna(False)
    if persist == 2:
        x = x & x.groupby(f.customer_id).shift(1, fill_value=False).astype(bool)
    return f.loc[x, ["customer_id", "month", "early_ok", "role"]]


def fit_rules(seeds, cols, budget: int = FIT_BUDGET, max_rules: int = 3) -> list[tuple]:
    f, truth, orig = pool("central", seeds, "f"), pool("central", seeds, "truth"), pool("central", seeds, "orig")
    base = outcomes(orig, truth)
    warned_h = set(base[(base.role == "healthy") & base.any_flag].customer_id)
    caught = set(base[(base.role == "decline") & base.early60].customer_id)
    options = []
    for q in (0.98, 0.99, 0.995, 0.998):
        for c, thr in thresholds(f, [c for c in cols if c not in EXPLAINS], q).items():
            if c in BINARY and q != 0.98:
                continue
            for persist in (1, 2):
                r = rule_raw(f, (c, thr, persist))
                dec = set(r[r.early_ok].customer_id) - caught
                hl = set(r[r.role == "healthy"].customer_id) - warned_h
                if dec and len(hl) <= budget:
                    options.append(((c, thr, persist), dec, hl))
    chosen, got_d, got_h = [], set(), set()
    for _ in range(max_rules):
        best = None
        for rule, dec, hl in options:
            nd, nh = len(dec - got_d), len(got_h | hl)
            if nh <= budget and nd > 0:
                key = (nd / (nh - len(got_h) + 1), nd)
                if best is None or key > best[0]:
                    best = (key, rule, dec, hl)
        if best is None:
            break
        chosen.append(best[1]); got_d |= best[2]; got_h |= best[3]
    return chosen


def rule_fires(regime: str, seed: int, rules: list) -> pd.DataFrame:
    f = load(regime, seed)["f"]
    if not rules:
        return f.iloc[0:0][["customer_id", "month"]]
    return suppress3(union(*[rule_raw(f, r) for r in rules]))


# ===================================================================================== C2 / C3: scores
def matrix(f: pd.DataFrame, cols) -> pd.DataFrame:
    X = f[cols].copy()
    for c in cols:
        neutral = 1.0 if c.endswith("_ratio") and c not in ("collections_ratio", "card_ratio", "inflow_ratio", "outflow_ratio") else 0.0
        X[c] = X[c].fillna(neutral)
    return X


def make(kind: str):
    if kind == "hgb":
        return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, min_samples_leaf=40,
                                              class_weight="balanced", random_state=0)
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000))


def fit_model(seeds, cols, kind: str, regime: str = "central"):
    f = pool(regime, seeds, "f")                                          # candidates: central only (protocol 06, Q3)
    ok = f.received & (f.role.isin(["healthy", "recovery"]) | f.early_ok)
    return make(kind).fit(matrix(f[ok], cols), f[ok].early_ok.astype(int))


def prob(model, regime: str, seed: int, cols) -> pd.DataFrame:
    f = load(regime, seed)["f"]
    return f.assign(p=np.where(f.received, model.predict_proba(matrix(f, cols))[:, 1], 0.0))


def fit_threshold(seeds, cols, kind: str, budget: int = FIT_BUDGET, citable: dict | None = None) -> float:
    """Chosen on out-of-fold scores inside the fitting seeds: the lowest threshold adding at most `budget` healthy customers."""
    parts = [prob(fit_model([k for k in seeds if k != s], cols, kind), "central", s, cols) for s in seeds]
    sc = pd.concat(parts, ignore_index=True)
    orig, truth = pool("central", seeds, "orig"), pool("central", seeds, "truth")
    base = outcomes(orig, truth)
    warned = set(base[(base.role == "healthy") & base.any_flag].customer_id)
    h = sc[(sc.role == "healthy") & ~sc.customer_id.isin(warned)]
    if citable is not None:
        h = h[citable_mask(h, citable)]
    top = h.groupby("customer_id").p.max().sort_values(ascending=False)
    return float(top.iloc[budget]) if len(top) > budget else 0.0          # flags are p > threshold


def citable_mask(f: pd.DataFrame, thr: dict) -> np.ndarray:
    m = np.zeros(len(f), dtype=bool)
    for c, t in thr.items():
        m |= crosses(f, c, t).fillna(False).to_numpy()
    return m


def score_fires(regime: str, seed: int, model, cols, thr: float, citable: dict | None = None) -> pd.DataFrame:
    sc = prob(model, regime, seed, cols)
    x = sc.p > thr
    if citable is not None:
        x &= citable_mask(sc, citable)
    return suppress3(sc.loc[x, ["customer_id", "month"]])


def renewal_drops(regime: str, seed: int) -> pd.DataFrame:
    d = load(regime, seed)
    f = d["f"]
    return d["orig"].merge(f[f.fac_renewal >= 1][["customer_id", "month"]], on=["customer_id", "month"])


def window_scores(model, regime: str, seed: int, cols) -> tuple[pd.Series, pd.Series]:
    """Best score per customer inside the early window: decliners (before onset) and healthy (before a pseudo-onset)."""
    sc = prob(model, regime, seed, cols)
    h = healthy_window(regime, pool(regime, SEEDS, "f"))
    h = sc[sc.customer_id.isin(h.customer_id) & sc.set_index(["customer_id", "month"]).index.isin(h.set_index(["customer_id", "month"]).index)]
    return sc[sc.early_ok].groupby("customer_id").p.max(), h.groupby("customer_id").p.max()


def matched_auc(model, regime: str, seed: int, cols) -> float:
    d, h = window_scores(model, regime, seed, cols)
    return float(roc_auc_score(np.r_[np.ones(len(d)), np.zeros(len(h))], np.r_[d.to_numpy(), h.to_numpy()]))


# ===================================================================================== diagnostics (not candidates)
def ablation_sets() -> dict:
    cats = F.CATEGORIES
    sets = {"all indicators": F.ALL, "monthly table only": F.MONTHLY_ONLY}
    sets |= {f"only {k}": v for k, v in cats.items()}
    sets |= {f"without {k}": [c for c in F.ALL if c not in v] for k, v in cats.items()}
    sets["without other-lender inquiries"] = [c for c in F.ALL if c != "note_type_lender"]
    return sets


def ablation(kind: str = "lr") -> dict:
    out = {}
    for label, cols in ablation_sets().items():
        models = {s: fit_model([k for k in SEEDS if k != s], cols, kind) for s in SEEDS}
        out[label] = {r: round(float(np.mean([matched_auc(models[s], r, s, cols) for s in SEEDS])), 3) for r in ("central", "favourable")}
        print(f"| {label} | {out[label]['central']:.3f} | {out[label]['favourable']:.3f} |", flush=True)
    return out


def trade_off(kind: str, added=(8, 13, 26, 65, 130, 260)) -> dict:
    """OPTIMISTIC bound: the threshold is read off the held-out seeds themselves. How many more decliners are warned 60 days
    early when a given number of extra healthy customers (pooled, of about 2,600) is allowed."""
    models = {s: fit_model([k for k in SEEDS if k != s], F.ALL, kind) for s in SEEDS}
    out = {}
    for r in ("central", "favourable"):
        sc = pd.concat([prob(models[s], r, s, F.ALL) for s in SEEDS], ignore_index=True)
        truth, orig = pool(r, SEEDS, "truth"), pool(r, SEEDS, "orig")
        base = outcomes(orig, truth)
        warned = set(base[(base.role == "healthy") & base.any_flag].customer_id)
        top = sc[(sc.role == "healthy") & ~sc.customer_id.isin(warned)].groupby("customer_id").p.max().sort_values(ascending=False)
        rows = []
        for n in added:
            thr = float(top.iloc[n])
            c = compare({0: suppress3(sc.loc[sc.p > thr, ["customer_id", "month"]])}, r)
            k = c["candidate"]
            rows.append(dict(added_healthy=c["added_healthy"], added_early_decliners=c["added_early"], early60=k["early60"]["rate"],
                             chance60=k["chance60"]["rate"], precision=k["precision"]))
        out[r] = rows
    return out


def main_diagnostics() -> None:
    print("customer-level AUC, matched windows, logistic (0.5 = no information)\n| indicators | central | favourable |\n|---|---|---|", flush=True)
    res = dict(ablation_lr=ablation("lr"))
    for kind in ("lr", "hgb"):
        res[f"trade_off_{kind}"] = trade_off(kind)
        for r, rows in res[f"trade_off_{kind}"].items():
            print(f"\n{kind} {r}:\n" + pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:.3f}"), flush=True)
    save("diagnostics_dev", res)


# ===================================================================================== controls: can this pipeline see anything?
def control_after_onset(regime: str = "central") -> float:
    """The same indicators, model and held-out seeds, but asked about months AFTER onset (0 to 120 days). If this were also
    near 0.5, the early result would say nothing about the data."""
    f = pool(regime, SEEDS, "f")
    out = []
    for s in SEEDS:
        tr = pool("central", [k for k in SEEDS if k != s], "f")
        post = lambda x: (x.role == "decline") & (x.lead < 0) & (x.lead >= -120)
        ok = tr.received & (tr.role.isin(["healthy", "recovery"]) | post(tr))
        model = make("lr").fit(matrix(tr[ok], F.ALL), post(tr[ok]).astype(int))
        sc = prob(model, regime, s, F.ALL)
        h = healthy_window(regime, f)
        keys = set(zip(h.customer_id, h.month))
        hs = sc[[k in keys for k in zip(sc.customer_id, sc.month)]].groupby("customer_id").p.max()
        ds = sc[post(sc)].groupby("customer_id").p.max()
        out.append(roc_auc_score(np.r_[np.ones(len(ds)), np.zeros(len(hs))], np.r_[ds.to_numpy(), hs.to_numpy()]))
    return round(float(np.mean(out)), 3)


def control_planted_flags(n: int = 20) -> int:
    """A flag planted on n missed decliners, 60+ days early, must be counted as n more early warnings."""
    c = pool("central", SEEDS, "f")
    base = outcomes(pool("central", SEEDS, "orig"), pool("central", SEEDS, "truth"))
    missed = set(base[(base.role == "decline") & ~base.early60].customer_id)
    x = c[c.early_ok & c.customer_id.isin(missed)].groupby("customer_id").month.max().reset_index().head(n)
    return compare({0: x}, "central")["added_early"]


def share_lost_in_time(regime: str) -> dict:
    """GENERATOR property (hidden): for decliners with a precursor of 60+ days, the share of business already lost on the last
    day whose month can still give a 60-day warning. 15% is the onset."""
    from washeej.sim import team_generator_v3 as G
    import json as _json
    vals = []
    for s in SEEDS:
        d = config.SYNTH / name(regime, s)
        cfg = _json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        sim = G.simulate(cfg["seed"], G.V3Config(n_customers=cfg["n_customers"], months=cfg["months"], regime=regime,
                                                 decline_share=cfg["decline_share"]), truth_only=True)
        t = sim["truth"]
        for r in t[(t.role == "decline") & t.has_footprint & (t.lead_days_planned >= 60)].itertuples():
            last = (r.onset_at - pd.Timedelta(days=60)).replace(day=1) - pd.Timedelta(days=1)
            vals.append(float(sim["loss"][r.customer_id][(last - sim["start"]).days]))
    v = np.array(vals)
    return dict(n=int(v.size), median=round(float(np.median(v)), 4), p90=round(float(np.quantile(v, 0.9)), 4),
                share_with_nothing_lost_yet=round(float((v == 0).mean()), 3))


def main_controls() -> None:
    res = dict(after_onset_auc={r: control_after_onset(r) for r in ("central", "favourable")}, planted_20_counted=control_planted_flags(),
               share_lost_when_a_60_day_warning_is_due={r: share_lost_in_time(r) for r in ("central", "optimistic", "favourable")})
    print(json.dumps(res, indent=1))
    save("controls_dev", res)


def main_ceiling() -> None:
    """NOT a candidate: fitted on the SAME regime it is scored on (other seeds), which protocol 06 Q3 forbids for a
    candidate. It answers only whether a regime's data carry early information at all."""
    res = {}
    for regime in ("central", "optimistic", "favourable"):
        for label, cols in (("all indicators", F.ALL), ("without late payroll files", [c for c in F.ALL if c != "pay_late_excess"])):
            aucs, parts = [], []
            for s in SEEDS:
                m = fit_model([k for k in SEEDS if k != s], cols, "lr", regime)
                aucs.append(matched_auc(m, regime, s, cols))
                parts.append(prob(m, regime, s, cols))
            sc = pd.concat(parts, ignore_index=True)
            base = outcomes(pool(regime, SEEDS, "orig"), pool(regime, SEEDS, "truth"))
            warned = set(base[(base.role == "healthy") & base.any_flag].customer_id)
            top = sc[(sc.role == "healthy") & ~sc.customer_id.isin(warned)].groupby("customer_id").p.max().sort_values(ascending=False)
            rows = []
            for n in (8, 26, 130, 260):                                   # optimistic bound, as in trade_off
                c = compare({0: suppress3(sc.loc[sc.p > float(top.iloc[n]), ["customer_id", "month"]])}, regime)
                rows.append((c["added_healthy"], c["added_early"]))
            res[f"{regime}, {label}"] = dict(auc=round(float(np.mean(aucs)), 3), added_healthy_to_added_early=rows)
            print(regime, "|", label, "|", res[f"{regime}, {label}"], flush=True)
    save("ceiling_dev", res)


# ===================================================================================== candidates
def run_candidate(label: str, kind: str, cols, suppress_renewal: bool = False, hybrid: bool = False) -> dict:
    """kind: 'none' (suppression only), 'rules', 'lr', 'hgb'. Fitted per held-out seed on the other seeds, central only."""
    extra = {r: {} for r in REGIMES}
    chosen, auc = {}, []
    for s in SEEDS:
        fit = [k for k in SEEDS if k != s]
        if kind == "rules":
            rules = fit_rules(fit, cols)
            chosen[s] = [(c, round(t, 4), p) for c, t, p in rules]
            for r in REGIMES:
                extra[r][s] = rule_fires(r, s, rules)
        elif kind in ("lr", "hgb"):
            cit = None
            if hybrid:
                f = pool("central", fit, "f")
                cit = thresholds(f, [c for c in cols if c not in EXPLAINS], 0.98)
            model = fit_model(fit, cols, kind)
            thr = fit_threshold(fit, cols, kind, citable=cit)
            chosen[s] = round(thr, 4)
            auc.append(round(matched_auc(model, "central", s, cols), 3))
            for r in REGIMES:
                extra[r][s] = score_fires(r, s, model, cols, thr, cit)
        else:
            for r in REGIMES:
                extra[r][s] = load(r, s)["orig"].iloc[0:0]
    per = {r: compare(extra[r], r, {s: renewal_drops(r, s) for s in SEEDS} if suppress_renewal else None) for r in REGIMES}
    return dict(label=label, kind=kind, indicators=len(cols), suppress_renewal=suppress_renewal, hybrid=hybrid, fitted=chosen,
                customer_auc_by_seed=auc, regimes=per, gate=gate(per))


def line(res: dict) -> str:
    c = res["regimes"]["central"]
    o, k = c["original"], c["candidate"]
    pct = lambda x: f"{100 * x:.1f}%"
    others = " / ".join(f"{res['regimes'][r]['candidate']['early60_n'] - res['regimes'][r]['original']['early60_n']:+d}" for r in REGIMES)
    g = res["gate"]
    fails = ",".join(x for x in ("G1", "G2", "G3", "G4", "G5") if not g[x]) or "-"
    return (f"| {res['label']} | {o['early60_n']} -> {k['early60_n']} | {pct(o['early60']['rate'])} -> {pct(k['early60']['rate'])} ({pct(k['chance60']['rate'])}) | "
            f"{o['healthy_n']} -> {k['healthy_n']} | {pct(o['precision'])} -> {pct(k['precision'])} | {pct(o['w90']['rate'])} -> {pct(k['w90']['rate'])} | "
            f"{others} | {'PASS' if g['passed'] else 'fail ' + fails} |")


HEAD = ("| Candidate | decliners early60 (of 240) | early60 (chance) | healthy warned (n) | precision | within 90 d | "
        "added early, pess / cent / opt / fav | gate |\n|---|---|---|---|---|---|---|---|")


def save(tag: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"phase4_{tag}.json").write_text(json.dumps(B._jsonable(obj), indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def main_visibility() -> None:
    res = {}
    for r in ("central", "favourable"):
        v = visibility(r)
        res[r] = v.to_dict("records")
        print(f"\n{r}: decliners with a precursor of 60+ days = {int(v.decliners.iloc[0])}")
        print(v.head(18).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    save("visibility_dev", res)


def main_candidates() -> None:
    all_cols = F.ALL
    no_notes = [c for c in all_cols if c not in F.CATEGORIES["notes"]]
    runs = [("S0 renewal suppression only", "none", all_cols, True, False),
            ("C1 rules, all indicators", "rules", all_cols, False, False),
            ("C1 rules, no early repayment", "rules", [c for c in all_cols if c != "fac_early_repay"], False, False),
            ("C1 rules, no notes", "rules", no_notes, False, False),
            ("C1 rules + suppression", "rules", all_cols, True, False),
            ("C2 logistic", "lr", all_cols, False, False),
            ("C2 logistic, hybrid (citable)", "lr", all_cols, False, True),
            ("C2 logistic hybrid + suppression", "lr", all_cols, True, True),
            ("C3 boosting", "hgb", all_cols, False, False),
            ("C3 boosting, hybrid (citable)", "hgb", all_cols, False, True)]
    res = []
    print(HEAD)
    for label, kind, cols, sup, hyb in runs:
        res.append(run_candidate(label, kind, cols, sup, hyb))
        print(line(res[-1]), flush=True)
        save("candidates_dev", res)
    for x in res:
        print(x["label"], "| fitted:", x["fitted"], "| AUC by seed:", x["customer_auc_by_seed"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["visibility", "candidates", "diagnostics", "controls", "ceiling"])
    {"visibility": main_visibility, "candidates": main_candidates, "diagnostics": main_diagnostics, "controls": main_controls, "ceiling": main_ceiling}[ap.parse_args().cmd]()

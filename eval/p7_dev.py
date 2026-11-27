"""Program Phase 7, DEVELOPMENT run of the approved protocol (deliverables/data_intelligence/20_Phase7_Protocol.md).
SYNTHETIC DATA ONLY. Development data only (seeds 81001-81003); validation and test are never read here.

  python -m eval.p7_dev run          writes data_intelligence/p7_dev.json

Systems (protocol section 4): S0 today's engine; B1 lag12, B2 Gregorian-only, B3 level6 / level6_sector / RM rules;
C1 logistic per horizon, C2 discrete-time hazard (one-month model, 1-(1-p)^(h/30)), C3 HistGradientBoosting per horizon,
C4 after-onset add-on logistic (Phase 5 form). Monthly track; the weekly 7-day track is eval/p7_weekly.py.
Every candidate is fitted per bank on CENTRAL development seeds, leaving the scored seed out, and scored on that seed in
every regime. Its threshold keeps the stress-set false-positive rate within S0 + 0.5 points (pooled out-of-fold scores,
central). It is evaluated ADDED to S0 (decides) and standalone (reported). Outcomes come from eval/early_eval.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from eval import early_eval as E
from eval import event_features as F
from eval import p6_signals as P6
from eval import p7_harness as H
from eval import phase4_candidates as P4
from washeej import config

BANKS, REGIMES, SEEDS = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable"), (1, 2, 3)
HORIZONS = (30, 60, 90)
WINDOW = E.WINDOW_BY_GROUP["v4"]                    # 9 months before onset in which a warning counts
MIN_HISTORY = 12                                     # months (protocol section 3)
WHOLE, RENEW = ("payer_lost_n", "payer_lost_share"), ("fac_renewal",)
SPEC = json.loads((config.ROOT / "deliverables" / "data_intelligence" / "11_frozen_candidate.json").read_text(encoding="utf-8"))
OUT = config.RESULTS / "data_intelligence"
CACHE = OUT / "p7_features"
BASELINES = ("Detector only: lag12", "Detector only: level6", "Detector only: level6_sector", "RM rule: money in -20%",
             "RM rules combined (any of the four)")


SPLIT = "dev"                                        # set to "val" only by eval/p7_validate.validate (frozen candidates)


def src(b, r, i):
    return f"p6v4_{b}_{r}_{SPLIT}{i}"


def fr(b, r, i):
    return f"p7fr_{src(b, r, i)}"


def spec_cols(bank: str) -> list[str]:
    cols = SPEC.get("columns") or SPEC.get("cols") or SPEC.get("features")
    return [c for c in cols if c in P6.COLS[bank]]


# ===================================================================================== data
def features(b, r, i) -> pd.DataFrame:
    path = CACHE / f"{fr(b, r, i)}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    s, d = config.SYNTH / src(b, r, i), config.SYNTH / fr(b, r, i)
    pub = lambda t: pd.read_parquet(d / "public" / f"{t}.parquet")
    ev = lambda t: pd.read_parquet(s / "events" / f"{t}.parquet") if (s / "events" / f"{t}.parquet").exists() else None
    cov = pub("data_coverage")
    cust = pub("customers")[["customer_id", "sector"]]
    if b == "b":
        f = F.monthly_only(pub("monthly"), cov, cust)
    else:
        dt, o = "datetime64[ns]", "object"
        bal = ev("balances")
        bal = bal[bal.available_at <= bal.date.dt.to_period("M").dt.to_timestamp() + pd.offsets.MonthEnd(0)]
        f = F.build(dict(transactions=ev("transactions"), balances=bal, coverage=cov, monthly=pub("monthly"), customers=cust,
                         payroll_files=ev("payroll_files") if ev("payroll_files") is not None else P6._empty(
                             dict(customer_id=o, cycle=dt, submitted_at=dt, due_date=dt, available_at=dt, beneficiaries=float)),
                         facility_events=ev("facility_events"),
                         interactions=ev("interactions") if ev("interactions") is not None else P6._empty(
                             dict(customer_id=o, available_at=dt, text=o, event_type=o))))
    CACHE.mkdir(parents=True, exist_ok=True)
    f.to_parquet(path, index=False)
    return f


_LOADED: dict = {}


def load(b, r, i) -> dict:
    key = (SPLIT, b, r, i)
    if key not in _LOADED:
        n = fr(b, r, i)
        truth, cust, _, _ = E._public(n)
        truth = E.with_onset(E.prefix(truth, n), "primary")
        f = E.prefix(features(b, r, i), n)
        f = f[f.mi >= MIN_HISTORY].reset_index(drop=True)
        t = truth.set_index("customer_id")
        f["role"] = t.role.reindex(f.customer_id).to_numpy()
        onset = t.change_onset_month.reindex(f.customer_id).to_numpy()
        f["A"] = H.assessment_date(f.month, b)
        f["lead"] = (pd.to_datetime(onset) - f.A.to_numpy()) / np.timedelta64(1, "D")
        f["legacy"] = pd.to_datetime(t.legacy_onset_month.reindex(f.customer_id).to_numpy())
        flags = {k: E.prefix(v, n)[["customer_id", "month"]] for k, v in E.load_scored(n)["flags"].items()}
        _LOADED[key] = dict(f=f, truth=truth, flags=flags, cust=E.prefix(cust, n), name=n)
    return _LOADED[key]


def pool(b, r, part):
    return pd.concat([load(b, r, i)[part] for i in SEEDS], ignore_index=True)


# ===================================================================================== B2 Gregorian-only detector
def gregorian_fires(b, r, i) -> pd.DataFrame:
    """Per customer: log money in ~ trend + 12 calendar months over the previous 24 months (at least 18 received);
    warn when 2 consecutive months fall below the 10th percentile of the prediction (protocol B2)."""
    n = fr(b, r, i)
    d = config.SYNTH / n / "public"
    mo = pd.read_parquet(d / "monthly.parquet", columns=["customer_id", "month", "inflow_amount"]).merge(
        pd.read_parquet(d / "data_coverage.parquet"), on=["customer_id", "month"])
    out = []
    for cid, g in mo.sort_values("month").groupby("customer_id"):
        y = np.log1p(g.inflow_amount.to_numpy(float))
        ok = (g.status == "received").to_numpy()
        mon = g.month.dt.month.to_numpy()
        below = np.zeros(len(g), bool)
        for t in range(24, len(g)):
            w = np.arange(t - 24, t)
            w = w[ok[w]]
            if len(w) < 18 or not ok[t]:
                continue
            X = np.column_stack([np.ones(len(w)), w] + [(mon[w] == k).astype(float) for k in range(2, 13)])
            beta, *_ = np.linalg.lstsq(X, y[w], rcond=None)
            res = y[w] - X @ beta
            sd = res.std(ddof=min(len(w) - 1, X.shape[1]))
            x = np.r_[1.0, t, [(mon[t] == k) * 1.0 for k in range(2, 13)]]
            below[t] = y[t] < x @ beta - 1.2816 * max(sd, 1e-6)
        fire = below[1:] & below[:-1]
        months = g.month.to_numpy()[1:][fire]
        out += [(cid, m) for m in months]
    return E.prefix(pd.DataFrame(out, columns=["customer_id", "month"]), n)


# ===================================================================================== candidates
def e1_rows(f: pd.DataFrame, h: int) -> pd.DataFrame:
    """Pre-onset early-warning rows: healthy and recovery customers, and decliners strictly before onset (censored at onset)."""
    use = f.received & (f.role.isin(["healthy", "recovery"]) | ((f.role == "decline") & (f.lead > 0)))
    return f[use].assign(y=((f.role == "decline") & (f.lead > 0) & (f.lead <= h)).astype(int)[use])


def e2_rows(f: pd.DataFrame) -> pd.DataFrame:
    """After-onset rows, Phase 5 frozen form (labels 'recorded'): the 4 decliner months up to the month the move is complete;
    healthy and recovery customers as negatives."""
    k = (f.month.dt.year - f.legacy.dt.year) * 12 + f.month.dt.month - f.legacy.dt.month
    pos = (f.role == "decline") & (k >= -3) & (k <= 0)
    use = f.received & (pos | f.role.isin(["healthy", "recovery"]))
    return f[use].assign(y=pos.astype(int)[use])


def scores(b: str, kind: str, cols: list[str], target, citable: bool = False) -> dict:
    """{(regime, seed): DataFrame customer_id, month, p}. Fitted on CENTRAL seeds other than the scored one.
    citable (Phase 5 form, C4 only): a month scores only if one indicator is beyond the healthy 98th percentile, so a
    warning can always point to evidence."""
    out = {}
    for i in SEEDS:
        tr = pd.concat([target(load(b, "central", k)["f"]) for k in SEEDS if k != i], ignore_index=True)
        model = P4.make(kind).fit(P4.matrix(tr, cols), tr.y)
        cit = P4.thresholds(tr, [c for c in cols if c not in P4.EXPLAINS], 0.98) if citable else None
        for r in REGIMES:
            f = load(b, r, i)["f"]
            f = f[f.received]
            p = model.predict_proba(P4.matrix(f, cols))[:, 1]
            if cit is not None:
                p = np.where(P4.citable_mask(f, cit), p, -np.inf)
            out[(r, i)] = f[["customer_id", "month"]].assign(p=p)
    return out


def threshold(b: str, sc: dict) -> float:
    truth = pool(b, "central", "truth").set_index("customer_id")
    stress = truth.index[truth.role.isin(["healthy", "recovery"])]
    best = pd.concat([sc[("central", i)] for i in SEEDS]).groupby("customer_id").p.max().reindex(stress).fillna(-np.inf)
    s0 = pd.Series(stress.isin(set(load_flags(b, "central", "WASHEEJ warning").customer_id)), index=stress)
    return H.matched_threshold(best, s0)


def load_flags(b, r, system) -> pd.DataFrame:
    return pd.concat([load(b, r, i)["flags"][system] for i in SEEDS], ignore_index=True)


def fires(sc: dict, r: str, thr: float) -> pd.DataFrame:
    x = pd.concat([sc[(r, i)] for i in SEEDS], ignore_index=True)
    return x.loc[x.p >= thr, ["customer_id", "month"]]


# ===================================================================================== evaluation
def evaluate(fr_: pd.DataFrame, b: str, r: str, detail: bool = False) -> dict:
    truth = pool(b, r, "truth")
    fr_ = fr_.drop_duplicates()
    o = E.customer_outcomes(fr_, truth, E.GROUPS["v4"], None, snapshot_day=H.ASSESS_DAY[b], window_before=WINDOW)
    d, st = o[o.role == "decline"], o[o.role.isin(["healthy", "recovery"])]
    pm = E.primary_metrics(o)
    res = {f"early{n}": E._ci(int(d[f"early{n}"].sum()), len(d)) for n in HORIZONS}
    res |= {f"det{n}": E._ci(int((d.lead_days >= -n).sum()), len(d)) for n in HORIZONS}
    res |= dict(stress_fp=E._ci(int(st.any_flag.sum()), len(st)), healthy_fp=E._ci(int(o[o.role == "healthy"].any_flag.sum()), int((o.role == "healthy").sum())),
                recovery_fp=E._ci(int(o[o.role == "recovery"].any_flag.sum()), int((o.role == "recovery").sum())),
                precision=pm["precision"], precision_without_distress=pm["precision_without_S09"],
                chance=E.chance_early(fr_, o, truth, WINDOW, H.ASSESS_DAY[b]),
                lead_days_detected=dict(zip(("q25", "median", "q75"), [float(x) for x in d.lead_days.dropna().quantile([.25, .5, .75])])) if d.lead_days.notna().any() else None)
    if detail:
        cust = pool(b, r, "cust").set_index("customer_id")
        d = d.assign(sector=d.customer_id.map(cust.sector), size=d.customer_id.map(cust.size_band))
        lk = o[o.role == "healthy"]
        res["by_pathway"] = {s: dict(n=len(g), early60=int(g.early60.sum()), det60=int((g.lead_days >= -60).sum())) for s, g in d.groupby("scenario")}
        res["by_sector"] = {str(s): dict(n=len(g), early60=int(g.early60.sum()), det60=int((g.lead_days >= -60).sum())) for s, g in d.groupby("sector")}
        res["by_size"] = {str(s): dict(n=len(g), early60=int(g.early60.sum()), det60=int((g.lead_days >= -60).sum())) for s, g in d.groupby("size")}
        res["lookalikes_warned"] = {s: [int(g.any_flag.sum()), len(g)] for s, g in lk.groupby("scenario")}
    return res


def gain(base: dict, cand: dict, key: str) -> dict:
    """Added systems contain S0's warnings, so no decliner is lost: the gain is the count of newly detected decliners."""
    k = cand[key]["k"] - base[key]["k"]
    return E._ci(k, base[key]["n"])


def calibration(b: str, kind: str, cols, h: int, sc: dict, hazard: bool = False) -> dict:
    rows = []
    for i in SEEDS:
        f = e1_rows(load(b, "central", i)["f"], h)
        p = f[["customer_id", "month"]].merge(sc[("central", i)], on=["customer_id", "month"]).p.to_numpy()
        rows.append(pd.DataFrame(dict(y=f.y.to_numpy(), p=H.hazard_to_horizon(p, h) if hazard else p)))
    x = pd.concat(rows)
    bins = pd.qcut(x.p.rank(method="first"), 10, labels=False)
    rel = x.groupby(bins).agg(mean_p=("p", "mean"), observed=("y", "mean")).round(4).to_dict("list")
    return dict(brier=round(float(((x.p - x.y) ** 2).mean()), 5), pr_auc=round(float(average_precision_score(x.y, x.p)), 4),
                base_rate=round(float(x.y.mean()), 5), reliability_deciles=rel)


# ===================================================================================== run
def systems_for_bank(b: str) -> dict:
    cols = P6.COLS[b]
    no_whole_renew = [c for c in cols if c not in WHOLE + RENEW]
    plan = {}
    for h in HORIZONS:
        tgt = (lambda hh: (lambda f: e1_rows(f, hh)))(h)
        plan[f"C1 logistic h{h}"] = ("lr", cols, tgt, "E1", h)
        plan[f"C3 boosting h{h}"] = ("hgb", cols, tgt, "E1", h)
        plan[f"C1 logistic h{h} without whole-payer and renewals"] = ("lr", no_whole_renew, tgt, "E1", h)
        plan[f"C3 boosting h{h} without whole-payer and renewals"] = ("hgb", no_whole_renew, tgt, "E1", h)
    sc4 = spec_cols(b)
    plan["C4 after-onset"] = ("lr", sc4, e2_rows, "E2", None)
    plan["C4 after-onset without whole-payer and renewals"] = ("lr", [c for c in sc4 if c not in WHOLE + RENEW], e2_rows, "E2", None)
    return plan


def run() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, protocol="20_Phase7_Protocol.md", banks={})
    for b in BANKS:
        rb = {}
        s0 = {r: load_flags(b, r, "WASHEEJ warning") for r in REGIMES}
        rb["S0"] = {r: evaluate(s0[r], b, r, detail=(r == "central")) for r in REGIMES}
        for sysname in BASELINES:
            rb[sysname] = {r: evaluate(load_flags(b, r, sysname), b, r) for r in REGIMES}
        g = {r: pd.concat([gregorian_fires(b, r, i) for i in SEEDS], ignore_index=True) for r in REGIMES}
        rb["B2 Gregorian-only"] = {r: evaluate(g[r], b, r) for r in REGIMES}
        cal = {}
        for name, (kind, cols, tgt, q, h) in systems_for_bank(b).items():
            sc = scores(b, kind, cols, tgt, citable=(q == "E2"))
            thr = threshold(b, sc)
            rb[name] = dict(question=q, horizon=h, threshold=thr, n_cols=len(cols))
            for r in REGIMES:
                own = fires(sc, r, thr)
                if q == "E2":
                    own = P4.suppress3(own)
                added = pd.concat([s0[r], own], ignore_index=True)
                rb[name][r] = dict(added=evaluate(added, b, r, detail=(r == "central")), standalone=evaluate(own, b, r))
            key = f"early{h}" if q == "E1" else "det60"
            rb[name]["gain_central"] = gain(rb["S0"]["central"], rb[name]["central"]["added"], key)
            if q == "E1" and "without" not in name:
                cal[name] = calibration(b, kind, cols, h, sc)
                if name.startswith("C1") and h == 30:            # C2: the same one-month model, converted to 60 and 90 days
                    for hh in (60, 90):
                        cal[f"C2 hazard h{hh}"] = calibration(b, kind, cols, hh, sc, hazard=True)
            print(b, name, "thr", round(thr, 4) if np.isfinite(thr) else thr, key, rb[name]["central"]["added"][key]["k"], "vs S0",
                  rb["S0"]["central"][key]["k"], "| stress FP", rb[name]["central"]["added"]["stress_fp"]["k"], "vs", rb["S0"]["central"]["stress_fp"]["k"], flush=True)
        rb["calibration_central"] = cal
        res["banks"][b] = rb
        (OUT / "p7_dev.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def halves_scores(b: str, kind: str, cols, target, citable: bool) -> dict:
    """Within-seed check (protocol 20 section 6): central customers of every seed split at random into two halves (fixed
    seed 7); a model fitted on one half of all three seeds scores the other half. Central only. No pass bar was set."""
    rng = np.random.default_rng(7)
    fs = {i: load(b, "central", i)["f"] for i in SEEDS}
    half = {i: pd.Series(rng.integers(0, 2, len(u)), index=u) for i, u in ((i, np.sort(f.customer_id.unique())) for i, f in fs.items())}
    parts = {i: [] for i in SEEDS}
    for h in (0, 1):
        tr = pd.concat([target(f[f.customer_id.map(half[i]) != h]) for i, f in fs.items()], ignore_index=True)
        model = P4.make(kind).fit(P4.matrix(tr, cols), tr.y)
        cit = P4.thresholds(tr, [c for c in cols if c not in P4.EXPLAINS], 0.98) if citable else None
        for i, f in fs.items():
            f = f[f.received & (f.customer_id.map(half[i]) == h)]
            p = model.predict_proba(P4.matrix(f, cols))[:, 1]
            if cit is not None:
                p = np.where(P4.citable_mask(f, cit), p, -np.inf)
            parts[i].append(f[["customer_id", "month"]].assign(p=p))
    return {("central", i): pd.concat(v, ignore_index=True) for i, v in parts.items()}


def false_alerts_per_100(fr_: pd.DataFrame, b: str, r: str) -> dict:
    """Warned months on stress-set customers per 100 stress-set customer-months assessed (received, 12+ months history)."""
    truth = pool(b, r, "truth").set_index("customer_id")
    stress = set(truth.index[truth.role.isin(["healthy", "recovery"])])
    months = sum(int((f.received & f.customer_id.isin(stress)).sum()) for f in (load(b, r, i)["f"] for i in SEEDS))
    k = int(fr_.drop_duplicates()[fr_.drop_duplicates().customer_id.isin(stress)].shape[0])
    return dict(k=k, months=months, per_100=round(100 * k / months, 3) if months else None)


def run_within() -> None:
    """Adds the within-seed check (C4 forms) and false alerts per 100 customer-months to p7_dev.json."""
    res = json.loads((OUT / "p7_dev.json").read_text(encoding="utf-8"))
    for b in BANKS:
        rb = res["banks"][b]
        s0 = load_flags(b, "central", "WASHEEJ warning")
        rb["S0"]["central"]["false_alerts"] = false_alerts_per_100(s0, b, "central")
        plan = systems_for_bank(b)
        for name in ("C4 after-onset", "C4 after-onset without whole-payer and renewals"):
            kind, cols, tgt, q, h = plan[name]
            sc = halves_scores(b, kind, cols, tgt, citable=True)
            thr = threshold(b, sc)
            own = P4.suppress3(fires(sc, "central", thr))
            added = evaluate(pd.concat([s0, own], ignore_index=True), b, "central")
            rb[name]["within_seed_central"] = dict(threshold=thr, det60=added["det60"], stress_fp=added["stress_fp"])
            sc_l = scores(b, kind, cols, tgt, citable=True)
            own_l = P4.suppress3(fires(sc_l, "central", rb[name]["threshold"]))
            rb[name]["central"]["false_alerts_added"] = false_alerts_per_100(pd.concat([s0, own_l], ignore_index=True), b, "central")
            print(b, name, "within-seed det60", added["det60"]["k"], "vs S0", rb["S0"]["central"]["det60"]["k"],
                  "| stress FP", added["stress_fp"]["k"], "vs", rb["S0"]["central"]["stress_fp"]["k"], flush=True)
    (OUT / "p7_dev.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run, "within": run_within}[sys.argv[1]]()

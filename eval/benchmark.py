"""Phase A proof harness: is WASHEEJ better than what a relationship manager already sees? SYNTHETIC DATA ONLY.

  python -m eval.benchmark generate                 # build the 10 benchmark datasets (seeds 1001-1010), once
  python -m eval.benchmark run [--ablation]         # score every system on every seed, pool, write results
  python -m eval.benchmark tieout team_gen_holdout2 # reproduce the published Phase 3 number with this harness

Protocol (fixed before any benchmark seed was scored; frozen at commit da803da, see deliverables/phase_a/00_Protocol.md)
  datasets     10 new datasets from washeej/sim/team_generator.py (unchanged), seeds 1001..1010, 148 customers each.
               Nothing in WASHEEJ is tuned on them. They are a different draw of the SAME generator, so they test
               stability across samples, not realism (that is Phase C).
  groups       decline = S01-S08; non-decline = S10-S13; S09 distress and S14 recovery reported separately.
  systems      WASHEEJ warning (early_warning|high_priority), WASHEEJ any RM case (monitor and above);
               simple "RM view" rules a bank already has, walk-forward, months not received treated as unknown:
                 money in   : mean of the last 3 months <= (1 - d) x mean of the 6 months before them (d = 20%;
                              10% and 30% as a sensitivity check)
                 balance    : same on average balance, d = 30%
                 credit     : days past due >= 30 or limit utilisation >= 95%
                 closure    : any product closed in the month
                 combined   : any of the four above
               detector-only baselines (rule 7): lag12, level6, level6_sector, as in eval/team_eval.py.
               The RM-rule thresholds are ASSUMPTIONS for a benchmark, not STC Bank policy.
  hit window   a decline customer counts as caught "by onset" if the first fire inside [onset - 6, onset] exists;
               "+3m" uses [onset - 6, onset + 3]. A fire earlier than onset - 6 is not an early catch (it is noise
               on that customer) and is counted separately. Non-decline false alarm = any fire in 24 months.
  lead         months between WASHEEJ's first in-window fire and the reference rule's, on customers both caught.
  prevalence   the generated mix is ~43% decline. Customer precision is re-expressed at assumed prevalences of
               2%, 5% and 10% (precision = TPR p / (TPR p + FPR (1 - p))); those prevalences are illustrative.
  Precision@K  each month, the K highest-scoring new flags are "reviewed". A review is useful when the customer
               is S01-S09 and the month is within [onset - 4, onset + 3]. WASHEEJ ranks by concern level, then
               weighted shortfall (the live queue's order); the money-in rule ranks by its SAR shortfall.
               Computed on resampled portfolios at 5% prevalence (all non-decline customers of the 10 seeds plus
               a random draw of S01-S09 customers), 200 draws, K = 5 and 10 per month.
  ablation     one evidence family at a time is removed from the investigation (detection unchanged), then
               diagnosis, gate and concern level are re-run.
  intervals    Wilson 95% for proportions; seed min-max alongside pooled values.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from washeej import config

SEEDS = list(range(1001, 1011))
DECLINE = [f"S0{i}" for i in range(1, 9)]
NON_DECLINE = ["S10", "S11", "S12", "S13"]
RELEVANT = DECLINE + ["S09"]
WINDOW_BEFORE, WINDOW_AFTER = 6, 3
REL_BEFORE, REL_AFTER = 4, 3
PREVALENCES = (0.02, 0.05, 0.10)
KS = (5, 10)
DRAWS = 200
WARN = {"early_warning", "high_priority"}
RM = WARN | {"monitor"}
LEVEL_RANK = {lv: i for i, lv in enumerate(["normal", "contextual_change", "inconclusive", "monitor", "early_warning", "high_priority"])}
FAMILIES = ("money_in", "payroll", "cards", "liquidity", "financing", "products", "engagement", "service", "interactions")
OUT = config.RESULTS / "phase_a"


# =========================================================================================== statistics
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, round(c - h, 4)), min(1.0, round(c + h, 4)))


def precision_at_prevalence(tpr: float, fpr: float, prev: float) -> float | None:
    num = tpr * prev
    den = num + fpr * (1 - prev)
    return None if den == 0 else num / den


def _rate(x: pd.Series) -> dict:
    k, n = int(x.sum()), int(len(x))
    lo, hi = wilson(k, n)
    return dict(k=k, n=n, rate=round(k / n, 3) if n else None, ci95=[lo, hi])


# =========================================================================================== RM-view rules
def _masked(monthly: pd.DataFrame, coverage: pd.DataFrame | None, cols) -> pd.DataFrame:
    m = monthly[["customer_id", "month", *cols]].copy().sort_values(["customer_id", "month"]).reset_index(drop=True)
    if coverage is not None:
        bad = coverage[coverage.status != "received"][["customer_id", "month"]].assign(_bad=True)
        m = m.merge(bad, on=["customer_id", "month"], how="left")
        m.loc[m._bad.fillna(False).astype(bool), list(cols)] = np.nan
        m = m.drop(columns="_bad")
    return m


def _drop_rule(monthly, col, coverage=None, drop=0.20, recent=3, ref=6) -> pd.DataFrame:
    m = _masked(monthly, coverage, [col])
    g = m.groupby("customer_id", sort=False)[col]
    # rolling(min_periods=window) leaves NaN whenever a month in the window is unknown or missing
    rec = g.transform(lambda s: s.rolling(recent, min_periods=recent).mean())
    base = g.transform(lambda s: s.shift(recent).rolling(ref, min_periods=ref).mean())
    ok = rec.notna() & base.notna() & (base > 0)
    fire = ok & (rec <= (1 - drop) * base)
    return pd.DataFrame(dict(customer_id=m.customer_id, month=m.month, fire=fire.astype(bool),
                             shortfall_sar=((base - rec) * recent).where(ok)))


def rule_revenue_drop(monthly, coverage=None, drop=0.20):
    return _drop_rule(monthly, "inflow_amount", coverage, drop)


def rule_balance_drop(monthly, coverage=None, drop=0.30):
    return _drop_rule(monthly, "avg_balance", coverage, drop)


def rule_credit(monthly, coverage=None) -> pd.DataFrame:
    m = _masked(monthly, coverage, ["dpd_days", "utilization"])
    fire = (m.dpd_days >= 30) | (m.utilization >= 0.95)
    return pd.DataFrame(dict(customer_id=m.customer_id, month=m.month, fire=fire.fillna(False).astype(bool),
                             shortfall_sar=m.dpd_days))


def rule_product_closure(products: pd.DataFrame, months) -> pd.DataFrame:
    p = products[products.close_date.notna()]
    m = pd.to_datetime(p.close_date).dt.to_period("M").dt.to_timestamp()
    f = pd.DataFrame(dict(customer_id=p.customer_id.values, month=m.values)).drop_duplicates()
    f = f[f.month.isin(pd.DatetimeIndex(months))]
    return f.assign(fire=True, shortfall_sar=np.nan).reset_index(drop=True)


# =========================================================================================== outcomes
def customer_outcomes(fires: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """fires: one row per (customer, month) where the system flagged. truth: customer_id, scenario_id, change_onset_month."""
    by = fires.groupby("customer_id").month.apply(lambda s: sorted(set(s))).to_dict()
    rows = []
    for r in truth.itertuples():
        ms = by.get(r.customer_id, [])
        on = r.change_onset_month
        first = ms[0] if ms else pd.NaT
        if pd.notna(on):
            lo, hi = on - pd.DateOffset(months=WINDOW_BEFORE), on + pd.DateOffset(months=WINDOW_AFTER)
            inwin = [m for m in ms if lo <= m <= hi]
            fiw = inwin[0] if inwin else pd.NaT
            before = sum(m < lo for m in ms)
        else:
            fiw, before = pd.NaT, 0
        rows.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, onset=on, any_fire=bool(ms), first_fire=first,
                         first_in_window=fiw, fires_before_window=int(before),
                         hit_by_onset=bool(pd.notna(fiw) and fiw <= on), hit_by_onset_3m=bool(pd.notna(fiw)),
                         legacy_hit_by_onset=bool(ms and pd.notna(on) and first <= on)))
    return pd.DataFrame(rows)


def lead_months(a: pd.Series, b: pd.Series) -> pd.Series:
    """How many months earlier `a` fired than reference `b` (positive = a first). NaN unless both fired."""
    idx = a.index.union(b.index)
    a, b = a.reindex(idx), b.reindex(idx)
    out = pd.Series(np.nan, index=idx)
    ok = a.notna() & b.notna()
    out[ok] = [(y.year - x.year) * 12 + (y.month - x.month) for x, y in zip(a[ok], b[ok])]
    return out


def relevant_pairs(truth: pd.DataFrame, months) -> set:
    rel = set()
    for r in truth[truth.scenario_id.isin(RELEVANT)].itertuples():
        on = r.change_onset_month
        for m in months:
            if on - pd.DateOffset(months=REL_BEFORE) <= m <= on + pd.DateOffset(months=REL_AFTER):
                rel.add((r.customer_id, m))
    return rel


def precision_at_k(flags: pd.DataFrame, truth: pd.DataFrame, k: int) -> dict:
    months = sorted(flags.month.unique())
    rel = relevant_pairs(truth, pd.DatetimeIndex(months))
    rows = []
    for m, g in flags.groupby("month"):
        top = g.sort_values("score", ascending=False).drop_duplicates("customer_id").head(k)
        rows.append(dict(month=m, filled=int(len(top)), hits=int(sum((c, m) in rel for c in top.customer_id))))
    bm = pd.DataFrame(rows, columns=["month", "filled", "hits"])
    ht, sf = int(bm.hits.sum()), int(bm.filled.sum())
    return dict(by_month=bm, hits_total=ht, slots_filled=sf, precision=ht / sf if sf else None)


# =========================================================================================== systems
def run_washeej(ctx, ablate: tuple[str, ...] = ()) -> dict[str, pd.DataFrame]:
    """WASHEEJ case table for the full system and, for each family in `ablate`, the same with that family removed."""
    from washeej.diagnose import diagnose
    from washeej.gate import apply_gate
    from washeej.report import template_report
    from washeej.team.concern import _family, assess
    from washeej.tools import run_all
    from washeej.workflow import priority
    out = {v: [] for v in ("full",) + tuple(ablate)}
    for a in ctx.alerts:
        ev = run_all(ctx, a)
        month = pd.Timestamp(a.as_of).to_period("M").to_timestamp()
        for variant in out:
            e = ev if variant == "full" else [x for x in ev if _family(x) != variant]
            dx = diagnose(a, e)
            rep = apply_gate(template_report(a, dx), dx, a).final_report
            s = assess(a, dx, rep)
            out[variant].append(dict(customer_id=a.customer_id, month=month, tier=a.tier, verdict=dx.verdict.value,
                                     concern=s.concern, primary=s.primary_explanation, breadth=s.breadth,
                                     priority=priority(a, dx)))
    return {k: pd.DataFrame(v, columns=["customer_id", "month", "tier", "verdict", "concern", "primary", "breadth", "priority"])
            for k, v in out.items()}


def _wflags(cases: pd.DataFrame, levels) -> pd.DataFrame:
    c = cases[cases.concern.isin(levels)]
    return pd.DataFrame(dict(customer_id=c.customer_id, month=c.month,
                             score=c.concern.map(LEVEL_RANK) * 1e13 + c.priority.fillna(0)))


def _rflags(rule: pd.DataFrame) -> pd.DataFrame:
    r = rule[rule.fire]
    return pd.DataFrame(dict(customer_id=r.customer_id, month=r.month, score=r.shortfall_sar.fillna(0)))


def system_flags(ctx, cases: pd.DataFrame) -> dict[str, pd.DataFrame]:
    from washeej.context import PRIMARY, SECONDARY
    from washeej.detect import breach_table
    from washeej.team.context import LAG
    from washeej.team.monthly import CORE_MEASURES, MONTHLY_DETECT
    mo, cov, months = ctx.monthly, ctx.coverage, sorted(ctx.monthly.month.unique())
    rev = rule_revenue_drop(mo, cov)
    rules = {"RM rule: money in -20%": rev, "RM rule: balance -30%": rule_balance_drop(mo, cov),
             "RM rule: credit (DPD>=30 or limit>=95%)": rule_credit(mo, cov),
             "RM rule: product closed": rule_product_closure(ctx.products, months)}
    f = {"WASHEEJ warning": _wflags(cases, WARN), "WASHEEJ any RM case": _wflags(cases, RM)}
    f.update({k: _rflags(v) for k, v in rules.items()})
    f["RM rules combined (any of the four)"] = pd.concat([_rflags(v) for v in rules.values()]).groupby(
        ["customer_id", "month"], as_index=False).score.max()
    f["RM rule: money in -10% (sensitivity)"] = _rflags(rule_revenue_drop(mo, cov, 0.10))
    f["RM rule: money in -30% (sensitivity)"] = _rflags(rule_revenue_drop(mo, cov, 0.30))
    for key, nm in ((LAG, "Detector only: lag12"), (SECONDARY, "Detector only: level6"), (PRIMARY, "Detector only: level6_sector")):
        p = ctx.preds[key]
        bt = breach_table(p[p.measure.isin(CORE_MEASURES)], MONTHLY_DETECT)
        b = bt[bt.fire]
        f[nm] = pd.DataFrame(dict(customer_id=b.customer_id, month=b.week_start, score=(b.exp_w - b.act_w).fillna(0)))
    return f


# =========================================================================================== datasets
def bench_name(seed: int) -> str:
    return f"team_bench_s{seed}"


def ensure_dataset(seed: int) -> Path:
    from washeej.sim import team_generator as TG
    from washeej.team.load import build
    name = bench_name(seed)
    d = config.SYNTH / name
    if not (d / "public" / "monthly.parquet").exists():
        TG.SEEDS[name] = seed                                   # the generator itself is not modified
        r = TG.generate(name, out_dir=config.SYNTH / "_workbooks" / "bench")
        build(name, r["xlsx"])
    return d


def score_dataset(name: str, ablation: bool = False) -> dict:
    from washeej.team.context import TeamContext
    t0 = time.perf_counter()
    ctx = TeamContext.load(name)
    variants = run_washeej(ctx, FAMILIES if ablation else ())
    cases = variants["full"]
    flags = system_flags(ctx, cases)
    t_sys = time.perf_counter() - t0
    # ---------------------------------------------------------------- truth joined only now
    truth = pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    from eval.team_eval import first_visible_change
    fvc = {r.customer_id: first_visible_change(ctx.monthly[ctx.monthly.customer_id == r.customer_id], r.scenario_id, r.change_onset_month)
           for r in truth.itertuples()}
    outcomes = {k: customer_outcomes(v, truth) for k, v in flags.items()}
    if ablation:
        for fam in FAMILIES:
            outcomes[f"ablation: without {fam}"] = customer_outcomes(_wflags(variants[fam], WARN), truth)
    return dict(name=name, truth=truth, flags=flags, outcomes=outcomes, first_visible_change=fvc, cases=cases,
                seconds=round(t_sys, 1))


# =========================================================================================== pooling
def _system_summary(o: pd.DataFrame, per_seed: list[pd.DataFrame]) -> dict:
    d, nd = o[o.scenario.isin(DECLINE)], o[o.scenario.isin(NON_DECLINE)]
    rec, rec3, fpr = _rate(d.hit_by_onset), _rate(d.hit_by_onset_3m), _rate(nd.any_fire)
    seeds = [dict(rec=x[x.scenario.isin(DECLINE)].hit_by_onset.mean(), rec3=x[x.scenario.isin(DECLINE)].hit_by_onset_3m.mean(),
                  fpr=x[x.scenario.isin(NON_DECLINE)].any_fire.mean()) for x in per_seed]
    rng = {k: [round(float(min(s[k] for s in seeds)), 3), round(float(max(s[k] for s in seeds)), 3)] for k in ("rec", "rec3", "fpr")}
    prec = {}
    for p in PREVALENCES:
        pt = precision_at_prevalence(rec3["rate"], fpr["rate"], p)
        worst = precision_at_prevalence(rec3["ci95"][0], fpr["ci95"][1], p)
        prec[f"{p:.0%}"] = dict(point=None if pt is None else round(pt, 3), conservative=None if worst is None else round(worst, 3))
    s9, s14 = o[o.scenario == "S09"], o[o.scenario == "S14"]
    return dict(caught_by_onset=rec, caught_by_onset_3m=rec3, non_decline_false_alarm=fpr, seed_range=rng,
                decline_fires_before_window=int(d.fires_before_window.sum()),
                customer_precision_at_prevalence=prec,
                S09_distress_flagged=_rate(s9.any_fire) if len(s9) else None,
                S14_recovery_flagged=_rate(s14.any_fire) if len(s14) else None,
                by_scenario=o.groupby("scenario").agg(n=("customer_id", "size"), by_onset=("hit_by_onset", "mean"),
                                                      by_onset_3m=("hit_by_onset_3m", "mean"), any_fire=("any_fire", "mean")
                                                      ).round(3).to_dict("index"))


def _lead_summary(o: pd.DataFrame, ref: pd.DataFrame) -> dict:
    a = o[o.scenario.isin(DECLINE)].set_index("customer_id").first_in_window
    b = ref[ref.scenario.isin(DECLINE)].set_index("customer_id").first_in_window
    lead = lead_months(a, b).dropna()
    both = int(len(lead))
    return dict(both_caught=both, only_washeej=int((a.notna() & b.reindex(a.index).isna()).sum()),
                only_reference=int((b.notna() & a.reindex(b.index).isna()).sum()),
                median_months_earlier=None if not both else float(lead.median()),
                share_earlier=round(float((lead > 0).mean()), 3) if both else None,
                share_same_month=round(float((lead == 0).mean()), 3) if both else None,
                share_later=round(float((lead < 0).mean()), 3) if both else None,
                distribution=lead.value_counts().sort_index().astype(int).to_dict())


def _pak_resampled(flags: pd.DataFrame, truth: pd.DataFrame, prev: float, k: int, rng: np.random.Generator) -> dict:
    neg = truth[truth.scenario_id.isin(NON_DECLINE)]
    pos = truth[truth.scenario_id.isin(RELEVANT)]
    n_pos = int(round(prev / (1 - prev) * len(neg)))
    precs, hits = [], []
    for _ in range(DRAWS):
        pick = pos.sample(n=n_pos, random_state=int(rng.integers(1 << 31)))
        port = pd.concat([neg, pick])
        r = precision_at_k(flags[flags.customer_id.isin(set(port.customer_id))], port, k)
        if r["precision"] is not None:
            precs.append(r["precision"])
        hits.append(r["hits_total"])
    return dict(portfolio=f"{len(neg)} non-decline + {n_pos} S01-S09 customers ({prev:.0%})", k_per_month=k,
                precision_mean=round(float(np.mean(precs)), 3), precision_p2_5_p97_5=[round(float(np.percentile(precs, 2.5)), 3),
                                                                                        round(float(np.percentile(precs, 97.5)), 3)],
                useful_reviews_per_portfolio_mean=round(float(np.mean(hits)), 1))


def pool(results: list[dict]) -> dict:
    systems = list(results[0]["outcomes"])
    pref = lambda r, df, col="customer_id": df.assign(**{col: r["name"] + ":" + df[col].astype(str)})
    pooled_o = {s: pd.concat([pref(r, r["outcomes"][s]) for r in results], ignore_index=True) for s in systems}
    truth = pd.concat([pref(r, r["truth"]) for r in results], ignore_index=True)
    flags = {s: pd.concat([pref(r, r["flags"][s]) for r in results], ignore_index=True) for s in results[0]["flags"]}
    out = dict(label=config.SYNTHETIC_LABEL, datasets=[r["name"] for r in results],
               customers=int(len(truth)), decline=int(truth.scenario_id.isin(DECLINE).sum()),
               non_decline=int(truth.scenario_id.isin(NON_DECLINE).sum()),
               systems={s: _system_summary(pooled_o[s], [r["outcomes"][s] for r in results]) for s in systems})
    ref = "RM rule: money in -20%"
    out["lead_vs_rm_rules"] = {f"{w} vs {r_}": _lead_summary(pooled_o[w], pooled_o[r_])
                               for w in ("WASHEEJ warning", "WASHEEJ any RM case")
                               for r_ in (ref, "RM rules combined (any of the four)", "Detector only: level6")}
    # days from the first visible change (eval.team_eval definition) to WASHEEJ's first in-window warning
    fvc = pd.Series({f"{r['name']}:{k}": v for r in results for k, v in r["first_visible_change"].items()}, dtype="datetime64[ns]")
    w = pooled_o["WASHEEJ warning"].set_index("customer_id")
    d = w[w.scenario.isin(DECLINE) & w.first_in_window.notna()]
    after = lead_months(fvc.reindex(d.index), d.first_in_window).dropna()
    out["months_from_first_visible_change_to_warning"] = dict(n=int(len(after)), median=float(after.median()) if len(after) else None,
                                                              distribution=after.value_counts().sort_index().astype(int).to_dict())
    rng = np.random.default_rng(20261120)
    out["precision_at_k_5pct_prevalence"] = {s: {f"K={k}": _pak_resampled(flags[s], truth, 0.05, k, rng) for k in KS}
                                             for s in ("WASHEEJ warning", "WASHEEJ any RM case", ref,
                                                       "RM rules combined (any of the four)", "Detector only: level6")}
    base = truth.assign(_r=truth.scenario_id.isin(RELEVANT))
    out["precision_at_k_note"] = ("A review is useful when the customer is S01-S09 and the month is within onset-4..onset+3. "
                                  f"Random choice would be useful about {REL_BEFORE + REL_AFTER + 1}/24 of the time on an S01-S09 "
                                  "customer and never on others, so its precision at 5% prevalence is about 1.7%.")
    return out


def _git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=config.ROOT).stdout.strip()
    except Exception:
        return "unknown"


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if np.isnan(x) else float(x)
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    return x


def main_run(ablation: bool) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for s in SEEDS:
        ensure_dataset(s)
        r = score_dataset(bench_name(s), ablation)
        print(f"  scored {r['name']}: {len(r['cases'])} cases, {r['seconds']} s", flush=True)
        results.append(r)
    res = pool(results)
    res["protocol"] = dict(code_commit=_git_head(), seeds=SEEDS, window=[WINDOW_BEFORE, WINDOW_AFTER], relevance=[REL_BEFORE, REL_AFTER],
                           prevalences=list(PREVALENCES), ks=list(KS), draws=DRAWS, ablation=ablation)
    tag = "with_ablation" if ablation else "main"
    (OUT / f"benchmark_{tag}.json").write_text(json.dumps(_jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    pd.concat([r["outcomes"][s].assign(dataset=r["name"], system=s) for r in results for s in r["outcomes"]]).to_csv(
        OUT / f"customer_outcomes_{tag}.csv", index=False)
    return res


def tieout(name: str) -> dict:
    """Reproduce the published Phase 3 'warning by onset' on a frozen dataset with this harness's case table."""
    r = score_dataset(name)
    o = r["outcomes"]["WASHEEJ warning"]
    d = o[o.scenario.isin(DECLINE)]
    pub = json.loads((config.RESULTS / "phase3" / f"phase3_eval_{name}.json").read_text(encoding="utf-8"))
    return dict(dataset=name, legacy_warning_by_onset=round(float(d.legacy_hit_by_onset.mean()), 3),
                published_warning_by_onset=pub["warning_by_onset"],
                windowed_warning_by_onset=round(float(d.hit_by_onset.mean()), 3),
                non_decline_with_warning=round(float(o[o.scenario.isin(NON_DECLINE)].any_fire.mean()), 3),
                published_non_decline_with_warning=pub["non_decline_with_warning"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["generate", "run", "tieout"])
    ap.add_argument("dataset", nargs="?")
    ap.add_argument("--ablation", action="store_true")
    a = ap.parse_args()
    if a.cmd == "generate":
        for s in SEEDS:
            print(ensure_dataset(s), flush=True)
    elif a.cmd == "run":
        print(json.dumps(_jsonable(main_run(a.ablation)), indent=1, ensure_ascii=False, default=str))
    else:
        print(json.dumps(tieout(a.dataset or "team_gen_holdout2"), indent=1))

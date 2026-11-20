"""Early-detection research (READ-ONLY). SYNTHETIC DATA ONLY. No production logic is changed by this module.

  python -m eval.research_early build  <dataset> [...]     # per-month case table + walk-forward feature panel per dataset
  python -m eval.research_early hypotheses --discover d1 d2 --confirm r1 r2
  python -m eval.research_early missed <holdout datasets>

Walk-forward rule: every feature for customer c at data month t uses only months <= t. A month whose feed was not received
is unknown (NaN), never zero. Hidden truth is joined only in the evaluation step.
Baseline per measure: median of months t-9..t-4 (a lag of 4 months so a slow slide does not drag its own baseline down);
r3 = mean of months t-2..t over that baseline; at least 4 baseline months are required.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from eval import benchmark as B
from eval import loop_eval as L
from washeej import config

OUT = config.RESULTS / "early_research"
MEAS = {"inflow": "inflow_amount", "balance": "avg_balance", "card": "card", "payroll_amt": "payroll_amount", "payroll_emp": "payroll_employees",
        "logins": "digital_logins", "users": "active_users", "outflow": "outflow_amount", "own_xfer": "own_transfer_out_other_banks",
        "failed": "failed_txn_count", "loan": "loan_outstanding", "count_in": "inflow_count"}
RISK, PRICE, SERVICE = {"exit_signal", "external_offer"}, {"price_negotiation"}, {"service_failure", "complaint"}


# ================================================================================================ build
def case_table(ctx) -> pd.DataFrame:
    from washeej.agent import investigate
    from washeej.team.concern import assess
    from washeej.team.tools import _trigger
    rows = []
    for a in ctx.alerts:
        inv = investigate(ctx, a, mode="template")
        dx = inv.diagnosis
        s = assess(a, dx, inv.report)
        sc = {h.name: h.score for h in dx.hypotheses}
        per = next((e.values for e in dx.evidence if e.tool == "persistence_check" and e.available), {})
        sec = next((e.values for e in dx.evidence if e.tool == "sector_compare" and e.available and "divergence_pts" in e.values), {})
        meas = _trigger(a)
        trig = next((m.change_pct for m in a.measures if m.measure == meas), None)
        money = [m.change_pct for m in a.measures if m.measure in ("inflow_amount", "card_sales", "payroll_amount")]
        rows.append(dict(customer_id=a.customer_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(), tier=a.tier, trigger=a.trigger_measure,
                         verdict=dx.verdict.value, confidence=dx.confidence, concern=s.concern, rule=s.rule[:2], breadth=s.breadth,
                         families=",".join(s.families), primary=s.primary_explanation, seasonal=sc.get("seasonal"), contraction=sc.get("contraction"),
                         deterioration=sc.get("deterioration"), months_below=per.get("months_below_range"), last_z=per.get("last_month_z"),
                         divergence=sec.get("divergence_pts"), trigger_change=trig, worst_money_change=min(money) if money else None))
    return pd.DataFrame(rows)


def feature_panel(ctx) -> pd.DataFrame:
    mo = ctx.monthly.copy().sort_values(["customer_id", "month"]).reset_index(drop=True)
    mo["card"] = mo.pos_volume + mo.ecom_volume
    if ctx.coverage is not None:
        bad = ctx.coverage[ctx.coverage.status != "received"][["customer_id", "month"]].assign(_bad=True)
        mo = mo.merge(bad, on=["customer_id", "month"], how="left")
        cols = [c for c in MEAS.values()]
        mo.loc[mo._bad.fillna(False).astype(bool), cols] = np.nan
        mo = mo.drop(columns="_bad")
    g = mo.groupby("customer_id", sort=False)
    f = mo[["customer_id", "month"]].copy()
    for k, col in MEAS.items():
        base = g[col].transform(lambda s: s.shift(4).rolling(6, min_periods=4).median())
        r3 = g[col].transform(lambda s: s.rolling(3, min_periods=3).mean())
        f[f"{k}_base"] = base
        f[f"{k}_r3"] = (r3 / base).where(base > 0)
        f[f"{k}_now"] = mo[col]
    lx = np.log(mo.inflow_amount.clip(lower=1))
    d = lx.groupby(mo.customer_id).diff()
    f["vol_recent"] = d.groupby(mo.customer_id).transform(lambda s: s.rolling(6, min_periods=5).std())
    f["vol_earlier"] = d.groupby(mo.customer_id).transform(lambda s: s.shift(6).rolling(9, min_periods=6).std())
    x = mo.inflow_amount
    f["three_falls"] = (x < g.inflow_amount.shift(1)) & (g.inflow_amount.shift(1) < g.inflow_amount.shift(2))
    # interaction notes in the trailing 90 days (WASHEEJ's own reading of the Arabic text)
    ev = ctx.events.assign(event_date=pd.to_datetime(ctx.events.event_date))
    for name, intents in (("risk_notes", RISK), ("price_notes", PRICE), ("service_notes", SERVICE)):
        e = ev[ev.intent.isin(intents)]
        cnt = []
        by = e.groupby("customer_id").event_date.apply(lambda s: np.sort(s.to_numpy())).to_dict()
        for cid, m in zip(f.customer_id, f.month):
            dts = by.get(cid)
            if dts is None:
                cnt.append(0)
                continue
            end = np.datetime64(m + pd.offsets.MonthEnd(0))
            cnt.append(int(np.searchsorted(dts, end, side="right") - np.searchsorted(dts, end - np.timedelta64(90, "D"), side="right")))
        f[name] = cnt
    return f


def signals(f: pd.DataFrame) -> dict[str, pd.Series]:
    r = lambda k: f[f"{k}_r3"]
    down = lambda k, t: (r(k) <= t).fillna(False)
    diffuse = sum(down(k, 0.90).astype(int) for k in ("inflow", "balance", "card", "payroll_amt", "logins", "outflow"))
    s = {
        "money in -20% (existing simple rule, reference)": down("inflow", 0.80),
        "H1 diffuse: 3+ measures each down 10%+": diffuse >= 3,
        "H1b diffuse, mostly non-money: 2+ of card/payroll/logins/balance down 10%+ and money in down 5%+":
            (sum(down(k, 0.90).astype(int) for k in ("card", "payroll_amt", "logins", "balance")) >= 2) & down("inflow", 0.95),
        "H2 volatility rise: money-in month-to-month spread x1.8 vs earlier": (f.vol_recent >= 1.8 * f.vol_earlier).fillna(False),
        "H3 sustained slide: 3 consecutive monthly falls and money in down 8%+": f.three_falls & down("inflow", 0.92),
        "H4 engagement before money: logins down 30%+ while money in is within 15%": down("logins", 0.70) & (r("inflow") > 0.85).fillna(False),
        "H5 service: failed transactions x2 (3+/month) or 2+ complaints in 90 days":
            ((r("failed") >= 2.0) & (f.failed_now >= 3)).fillna(False) | (f.service_notes >= 2),
        "H6 risk note: exit or outside-offer note in 90 days": f.risk_notes >= 1,
        "H6b price note: fee or price negotiation in 90 days": f.price_notes >= 1,
        "H8 balance before money: balance down 30%+ while money in is within 10%": down("balance", 0.70) & (r("inflow") >= 0.90).fillna(False),
        "H9 average ticket change (count vs amount) 15%+": ((f.inflow_now / f.count_in_now) / (f.inflow_base / f.count_in_base)).sub(1).abs().ge(0.15).fillna(False),
        "H10 transfers out to own accounts x2 and 2%+ of usual money in":
            ((r("own_xfer") >= 2.0) & ((f.own_xfer_now - f.own_xfer_base) >= 0.02 * f.inflow_base)).fillna(False),
    }
    lead = s["H4 engagement before money: logins down 30%+ while money in is within 15%"] | s["H5 service: failed transactions x2 (3+/month) or 2+ complaints in 90 days"] \
        | s["H6 risk note: exit or outside-offer note in 90 days"] | s["H10 transfers out to own accounts x2 and 2%+ of usual money in"]
    s["C1 diffuse decline plus one independent leading sign (H1 and H4/H5/H6/H10)"] = s["H1 diffuse: 3+ measures each down 10%+"] & lead
    s["C2 sustained slide plus diffuse decline (H3 and H1)"] = s["H3 sustained slide: 3 consecutive monthly falls and money in down 8%+"] & s["H1 diffuse: 3+ measures each down 10%+"]
    return s


def build(ds: str) -> None:
    from washeej.team.context import TeamContext
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = TeamContext.load(ds)
    case_table(ctx).to_parquet(OUT / f"cases_{ds}.parquet", index=False)
    feature_panel(ctx).to_parquet(OUT / f"features_{ds}.parquet", index=False)
    print(f"  built {ds}", flush=True)


# ================================================================================================ evaluate
def _load(ds):
    c = pd.read_parquet(OUT / f"cases_{ds}.parquet")
    f = pd.read_parquet(OUT / f"features_{ds}.parquet")
    truth = pd.read_parquet(config.SYNTH / ds / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    return c, f, truth


def review_flags(c: pd.DataFrame, sev: float, pers: int) -> pd.DataFrame:
    """REVIEW (research definition): a confirmed (alert-tier) material decline whose cause the diagnosis could not establish.
    Not seasonal, not incomplete data, persistent, customer-specific where the sector check ran."""
    m = (c.tier == "alert") & (c.verdict == "inconclusive") & (c.rule != "R1") & (c.trigger_change.fillna(0) <= -sev) \
        & (c.months_below.fillna(0) >= pers) & (c.last_z.fillna(0) <= -0.5) & (c.seasonal.fillna(0) == 0) & (c.divergence.fillna(-99) <= -15)
    return c[m][["customer_id", "month"]]


def evaluate(datasets: list[str]) -> dict:
    g = L.GROUPS["v2"]
    pre = lambda n, df: df.assign(customer_id=n + ":" + df.customer_id.astype(str))
    parts = [(n,) + _load(n) for n in datasets]
    truth = pd.concat([pre(n, t) for n, _, _, t in parts], ignore_index=True)
    healthy = set(truth[truth.scenario_id.isin(g["healthy"])].customer_id)
    decl = truth[truth.scenario_id.isin(g["decline"])]
    out = {"datasets": datasets, "customers": int(len(truth)), "decline": int(len(decl)), "healthy": int(len(healthy))}
    w_fires = pd.concat([pre(n, c[c.concern.isin(B.WARN)][["customer_id", "month"]]) for n, c, _, _ in parts], ignore_index=True)
    a_fires = pd.concat([pre(n, c[c.concern.isin(B.RM)][["customer_id", "month"]]) for n, c, _, _ in parts], ignore_index=True)
    base = L.summarise_system(w_fires, truth, g["decline"], g["healthy"], g["other"])
    out["WASHEEJ warning (current)"] = _brief(base)
    out["WASHEEJ any RM case (current)"] = _brief(L.summarise_system(a_fires, truth, g["decline"], g["healthy"], g["other"]))
    w_pre = _pre_caught(w_fires, decl)
    w_hl = set(w_fires.customer_id) & healthy
    hm = sum(int(f.customer_id.isin(set(t[t.scenario_id.isin(g["healthy"])].customer_id)).sum()) for _, _, f, t in parts)
    sig_names = list(signals(parts[0][2]).keys())
    out["signals"] = {}
    for sname in sig_names:
        fires = pd.concat([pre(n, f[signals(f)[sname].to_numpy()][["customer_id", "month"]]) for n, _, f, _ in parts], ignore_index=True)
        s = L.summarise_system(fires, truth, g["decline"], g["healthy"], g["other"])
        caught = _pre_caught(fires, decl)
        hl = set(fires.customer_id) & healthy
        hl_months = int(fires.customer_id.isin(healthy).sum())
        out["signals"][sname] = _brief(s) | dict(
            pre90_caught_not_by_warning=len(caught - w_pre), healthy_flagged_not_warned=len(hl - w_hl),
            healthy_flag_rate_per_1000_customer_months=round(1000 * hl_months / max(hm, 1), 1))
    out["review"] = {}
    for sev, pers in ((30, 2), (30, 3), (40, 2), (40, 3)):
        rf = pd.concat([pre(n, review_flags(c, sev, pers)) for n, c, _, _ in parts], ignore_index=True)
        s = L.summarise_system(rf, truth, g["decline"], g["healthy"], g["other"])
        only = set(rf.customer_id) - set(w_fires.customer_id)
        rv_hl = set(rf.customer_id) & healthy
        out["review"][f"severity {sev}%, {pers}+ months"] = _brief(s) | dict(
            declining_reviewed_but_not_warned=len((only) & set(decl.customer_id)),
            healthy_reviewed=len(rv_hl), healthy_reviewed_not_warned=len(rv_hl - w_hl),
            review_fp_by_kind={k: int(v) for k, v in truth[truth.customer_id.isin(rv_hl)].scenario_id.value_counts().items()},
            reviewed_by_scenario={k: int(v) for k, v in truth[truth.customer_id.isin(set(rf.customer_id)) & truth.scenario_id.isin(g["decline"])].scenario_id.value_counts().items()})
    return out


def _pre_caught(fires, decl) -> set:
    by = fires.groupby("customer_id").month.apply(list).to_dict()
    return {r.customer_id for r in decl.itertuples() if L.windows(by.get(r.customer_id, []), r.change_onset_month)["pre90"]}


def _brief(s: dict) -> dict:
    r = s["recall"]
    return dict(pre90=r["pre90"]["rate"], pre90_ci=r["pre90"]["ci95"], w30=r["w30"]["rate"], w90=r["w90"]["rate"], healthy_flagged=s["false_alarm"]["rate"],
                healthy_flagged_ci=s["false_alarm"]["ci95"], precision=s["precision_empirical"]["rate"], est_precision_5pct=s["precision_estimated_at_5pct"],
                median_lead_months=s["timing"]["median_lead_months_when_before"], by_scenario_pre90={k: v["pre90"] for k, v in s["by_scenario"].items()},
                by_scenario_w90={k: v["w90"] for k, v in s["by_scenario"].items()})


# ================================================================================================ missed cases
OBS = {"money in -15%": ("inflow", "le", 0.85), "balance -20%": ("balance", "le", 0.80), "card sales -20%": ("card", "le", 0.80),
       "payroll headcount -15%": ("payroll_emp", "le", 0.85), "logins -30%": ("logins", "le", 0.70), "failed transactions x2": ("failed", "ge", 2.0),
       "own transfers x2": ("own_xfer", "ge", 2.0), "loan down 50%": ("loan", "le", 0.50)}


def observed(f: pd.DataFrame) -> pd.DataFrame:
    o = pd.DataFrame({"customer_id": f.customer_id, "month": f.month})
    for name, (k, op, t) in OBS.items():
        v = f[f"{k}_r3"]
        o[name] = (v <= t if op == "le" else v >= t).fillna(False)
    o["risk or price note"] = (f.risk_notes + f.price_notes) >= 1
    o["service complaints 2+"] = f.service_notes >= 2
    return o


def missed(datasets: list[str]) -> dict:
    rows = []
    for ds in datasets:
        c, f, truth = _load(ds)
        ext = pd.read_parquet(config.SYNTH / ds / "hidden" / "v2_extra_hidden.parquet")[["customer_id", "strength", "strength_value", "ramp_months"]]
        o = observed(f)
        sig_cols = [k for k in o.columns if k not in ("customer_id", "month")]
        dec = truth[truth.scenario_id.isin(L.GROUPS["v2"]["decline"])].merge(ext, on="customer_id")
        cg = c.groupby("customer_id")
        og = o.groupby("customer_id")
        for r in dec.itertuples():
            on = r.change_onset_month
            rel = lambda m: (m.year - on.year) * 12 + m.month - on.month
            cc = cg.get_group(r.customer_id) if r.customer_id in cg.groups else c.iloc[0:0]
            oo = og.get_group(r.customer_id)
            relv = lambda ms: ((ms.dt.year - on.year) * 12 + (ms.dt.month - on.month)).astype(int)
            oo = oo.assign(rel=relv(oo.month))
            cc = cc.assign(rel=relv(cc.month)) if len(cc) else cc.assign(rel=pd.Series(dtype=int))
            win = cc[cc.rel.between(-6, 2)]
            warn_rel = win[win.concern.isin(B.WARN)].rel.min()
            pre = win[win.rel.between(-3, -1)]
            obs_pre = oo[oo.rel.between(-3, -1)]
            sigs_pre = sorted({k for k in sig_cols if obs_pre[k].any()})
            first_obs = oo[(oo[sig_cols].any(axis=1)) & oo.rel.between(-8, 2)].rel.min()
            if pd.notna(warn_rel) and warn_rel <= -1:
                reason = "warned before onset"
            elif pre.empty:
                reason = "no alert raised in the 3 months before onset" + (" although something was observable" if sigs_pre else " and nothing observable")
            elif (pre.concern == "contextual_change").all():
                reason = "alert raised, explained away as normal (contextual change)"
            elif (pre.verdict == "inconclusive").all():
                reason = "alert raised, cause not established (inconclusive)"
            elif pre.concern.isin(["monitor"]).any():
                reason = "alert raised, deterioration read but only one signal family (monitor)"
            else:
                reason = "alert raised, other"
            rows.append(dict(dataset=ds, customer_id=r.customer_id, scenario=r.scenario_id, strength=r.strength, onset=str(on.date()),
                             first_warning_rel=None if pd.isna(warn_rel) else int(warn_rel), first_observable_rel=None if pd.isna(first_obs) else int(first_obs),
                             observable_before_onset=", ".join(sigs_pre), n_observable_before_onset=len(sigs_pre), pre_onset_reason=reason,
                             pre_onset_states="; ".join(f"{int(x.rel)}:{x.concern}/{x.verdict}/b{x.breadth}/{x.trigger}" for x in pre.itertuples())))
    m = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    m.to_csv(OUT / "missed_case_table_holdout.csv", index=False)
    miss = m[m.pre_onset_reason != "warned before onset"]
    res = dict(declining=int(len(m)), warned_before_onset=int((m.pre_onset_reason == "warned before onset").sum()),
               reasons=miss.pre_onset_reason.value_counts().to_dict(),
               reasons_by_scenario=pd.crosstab(miss.scenario, miss.pre_onset_reason).to_dict("index"),
               rm_recognisable_before_onset={"2+ independent observable signs": int((miss.n_observable_before_onset >= 2).sum()),
                                             "1 sign": int((miss.n_observable_before_onset == 1).sum()), "none": int((miss.n_observable_before_onset == 0).sum())},
               by_scenario_signs=miss.groupby("scenario").n_observable_before_onset.apply(lambda s: {"0": int((s == 0).sum()), "1": int((s == 1).sum()), "2+": int((s >= 2).sum())}).to_dict(),
               most_common_pre_onset_signs_in_misses=pd.Series(", ".join(miss.observable_before_onset).split(", ")).replace("", np.nan).dropna().value_counts().head(12).to_dict(),
               first_observable_rel_median_by_scenario=m.groupby("scenario").first_observable_rel.median().to_dict(),
               by_strength=m.assign(w=m.pre_onset_reason == "warned before onset").groupby("strength").w.mean().round(3).to_dict())
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "hypotheses", "missed"])
    ap.add_argument("datasets", nargs="*")
    ap.add_argument("--discover", nargs="*", default=[])
    ap.add_argument("--confirm", nargs="*", default=[])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "build":
        for d in a.datasets:
            build(d)
    elif a.cmd == "hypotheses":
        res = {"label": config.SYNTHETIC_LABEL, "discovery": evaluate(a.discover), "confirmation": evaluate(a.confirm) if a.confirm else None}
        (OUT / "hypotheses.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print("written", OUT / "hypotheses.json")
    else:
        res = missed(a.datasets)
        (OUT / "missed_cases_holdout.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str))

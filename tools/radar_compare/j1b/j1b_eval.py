"""J1b: model as an ungated second trigger (time-disjoint). Offline evaluation only; no product code is modified. Protocol: deliverables/radar_integration/08_J1b_Protocol.md
usage (WASHEEJ venv, repo root): python tools/radar_compare/j1/j1_eval.py <scratch dir> j1,j2,j3
Inputs in <scratch>: radartr_dev_<j>_fires.csv (model trained on the time-cut pool), radartr_x_<j>_fires.csv (model trained on Radar's own file), wcases_wj_<j>.parquet (unchanged engine)."""
import sys, json
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, ".")
import numpy as np
import pandas as pd
from eval import benchmark as B, loop_eval as L
from washeej.agent import investigate
from washeej.context import PRIMARY
from washeej.detect import breach_table
from washeej.team.concern import assess
from washeej.team.context import TeamContext
from washeej.team import monthly as M

SP = Path(sys.argv[1]); NAMES = sys.argv[2].split(","); g = L.GROUPS["v2"]
FIRE_LO = pd.Timestamp("2026-04-01"); ONSET_LO = pd.Timestamp("2026-07-01")
RM_SET = {"early_warning", "high_priority", "monitor"}


def investigate_model_alerts(ctx, fires: pd.DataFrame, bp: pd.DataFrame) -> pd.DataFrame:
    """Turn each model alert (customer, month) into a WASHEEJ alert from the same breach table, then investigate with the template agent."""
    cfg = M.MONTHLY_DETECT; rows = []
    for i, r in enumerate(fires.itertuples(), 1):
        mo = pd.Timestamp(r.month)
        cur = bp[(bp.customer_id == r.customer_id) & (bp.week_start == mo)].copy()
        if not len(cur):
            rows.append(dict(customer_id=r.customer_id, month=mo, investigated=False, concern=None)); continue
        core = cur[cur.core]
        trig = "inflow_amount" if "inflow_amount" in set(core.measure) else (core.loc[core.z_mean.idxmin(), "measure"] if len(core) else cur.loc[cur.z_mean.idxmin(), "measure"])
        cur["fire"] = cur.fire.astype(bool) | (cur.measure == trig)
        a = M._make_alert(i, r.customer_id, mo, cur, ctx.product_stops, cfg, f"model_trigger_v1[{PRIMARY}]")
        a.tier = "alert"
        inv = investigate(ctx, a, mode="template"); s = assess(a, inv.diagnosis, inv.report)
        rows.append(dict(customer_id=r.customer_id, month=mo, investigated=True, concern=s.concern, verdict=inv.diagnosis.verdict.value))
    return pd.DataFrame(rows)


arms = {}; audit = {}; model_only = []
for n in NAMES:
    ds = Path(f"data/processed/synthetic/team_v2x_{n}")
    ctx = TeamContext.load(f"wj_{n}", ds_dir=ds, run_detection=True)
    wc = pd.read_parquet(SP / f"wcases_wj_{n}.parquet")
    now = set((a.customer_id, pd.Timestamp(a.as_of).to_period("M").to_timestamp()) for a in ctx.alerts); was = set(zip(wc.customer_id, wc.month))
    audit[n] = dict(alerts_now=len(now), alerts_saved=len(was), identical=bool(now == was))
    cfg = M.MONTHLY_DETECT; scfg = replace(cfg, material=M.SUPPORT_MATERIAL); pred = ctx.preds[PRIMARY]
    core, sup = pred[pred.measure.isin(M.CORE_MEASURES)], pred[pred.measure.isin(M.SUPPORT_MEASURES)]
    bp = pd.concat([breach_table(core, cfg), breach_table(sup, scfg)], ignore_index=True); bp["core"] = bp.measure.isin(M.CORE_MEASURES)
    W = wc[wc.concern.isin(B.WARN)][["customer_id", "month"]]; WA = wc[wc.concern.isin(B.RM)][["customer_id", "month"]]
    arms.setdefault("W", []).append((n, W)); arms.setdefault("WA", []).append((n, WA))
    for tag, key in (("dev", ""), ("x", "x")):
        mf = pd.read_csv(SP / f"radartr_{tag}_{n}_fires.csv", parse_dates=["month"]); mf = mf[(mf.tier == "alert") & (mf.type == "retention") & (mf.month >= FIRE_LO)][["customer_id", "month"]]
        arms.setdefault("M" + key, []).append((n, mf))
        arms.setdefault("U" + key, []).append((n, pd.concat([W, mf], ignore_index=True)))
        if key == "": arms.setdefault("UA", []).append((n, pd.concat([WA, mf], ignore_index=True)))
        if tag == "dev":          # descriptive: what the investigation says about model alerts WASHEEJ's own detector had not raised in the 3 months before
            have = set(zip(WA.customer_id, WA.month)); mo = mf[[not any((r.customer_id, r.month - pd.DateOffset(months=k)) in have for k in range(3)) for r in mf.itertuples()]]
            inv = investigate_model_alerts(ctx, mo, bp); inv["ds"] = n; model_only.append(inv)
    print(n, audit[n], flush=True)

D_rows, H_rows = [], []
for arm, parts in arms.items():
    for n, f in parts:
        truth = pd.read_parquet(Path(f"data/processed/synthetic/team_v2x_{n}") / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
        f = f[f.month >= FIRE_LO]; by = f.groupby("customer_id").month.apply(list).to_dict()
        for r in truth.itertuples():
            fm = by.get(r.customer_id, []); cid = n + r.customer_id
            if r.scenario_id in g["decline"]:
                if pd.isna(r.change_onset_month) or pd.Timestamp(r.change_onset_month) < ONSET_LO: continue
                w = L.windows(fm, pd.Timestamp(r.change_onset_month))
                D_rows.append(dict(arm=arm, cid=cid, scenario=r.scenario_id, pre90=bool(w["pre90"]), flagged=bool(fm), lead=float(w["lead_months"]) if pd.notna(w["lead_months"]) else np.nan))
            elif r.scenario_id in g["healthy"] or r.scenario_id in g["other"]:
                H_rows.append(dict(arm=arm, cid=cid, scenario=r.scenario_id, flagged=bool(fm)))
D = pd.DataFrame(D_rows); H = pd.DataFrame(H_rows); D.to_csv(SP / "j1b_decline.csv", index=False); H.to_csv(SP / "j1b_healthy.csv", index=False)
def ci(k, n): lo, hi = B.wilson(int(k), int(n)); return f"{100*k/n:5.1f}% [{100*lo:.0f}-{100*hi:.0f}] ({k}/{n})"
res = {}
print("\n===== J1b pooled j4-j9: fires from 2026-04, onsets from 2026-07 =====")
for arm in ("W", "WA", "M", "U", "UA", "Mx", "Ux"):
    d = D[D.arm == arm]; h = H[(H.arm == arm) & H.scenario.isin(g["healthy"])]
    tp, fp = int(d.flagged.sum()), int(h.flagged.sum()); lead = d.lead[d.lead > 0].median()
    res[arm] = dict(pre90=int(d.pre90.sum()), n_decl=len(d), healthy_flagged=fp, n_healthy=len(h), precision=tp / max(tp + fp, 1), median_lead=float(lead))
    print(f"{arm:3s} pre90 {ci(d.pre90.sum(), len(d))}  healthy flagged {ci(fp, len(h))}  precision {tp/max(tp+fp,1):.2f}  median lead {lead:.1f}")
cols = ["W", "WA", "M", "U", "UA", "Mx"]
print("\nper scenario pre-onset % (n):"); t = (D.groupby(["scenario", "arm"]).pre90.mean().unstack()[cols] * 100).round(0); t["n"] = D[D.arm == "W"].groupby("scenario").size(); print(t.to_string())
print("\nhealthy/other flagged % by kind:"); h2 = H.copy(); h2["kind"] = h2.scenario.where(h2.scenario.isin(["S09", "S10", "S11", "S14"]), "look-alikes")
t = (h2.groupby(["kind", "arm"]).flagged.mean().unstack()[cols] * 100).round(1); t["n"] = h2[h2.arm == "W"].groupby("kind").size(); print(t.to_string())
mo = pd.concat(model_only); print("\nmodel alerts WASHEEJ had not raised (descriptive): n =", len(mo), "| investigation concern:", mo.concern.fillna("none").value_counts().to_dict())
# rule
hh = H[H.scenario.isin(g["healthy"])]; w_fl = set(hh[(hh.arm == "W") & hh.flagged].cid); m_fl = set(hh[(hh.arm == "M") & hh.flagged].cid); not_w = set(hh[hh.arm == "W"].cid) - w_fl
s10 = H[(H.arm == "M") & (H.scenario == "S10")]
w, u = res["W"], res["U"]; pc = lambda r: r["pre90"] / r["n_decl"]; hf = lambda r: r["healthy_flagged"] / r["n_healthy"]
rule = dict(r1_U_pre90_ge_W_plus_15pts=pc(u) >= pc(w) + 0.15, r2_U_healthy_le_3pct_and_W_plus_2pts=(hf(u) <= 0.03 and hf(u) <= hf(w) + 0.02),
            r3_M_seasonal_le_5pct=float(s10.flagged.mean()) <= 0.05, r4_M_on_non_W_healthy_le_3pct=(len(m_fl - w_fl) / max(len(not_w), 1)) <= 0.03,
            r5_label_free_unchanged=all(audit[n]["identical"] for n in NAMES))
rule["ADOPT_second_trigger"] = bool(all(rule.values()))
print("\nvalues: U pre90 %.3f vs W %.3f | U hf %.4f vs W %.4f | M seasonal %.3f | M on non-W healthy %.4f" % (pc(u), pc(w), hf(u), hf(w), float(s10.flagged.mean()), len(m_fl - w_fl) / max(len(not_w), 1)))
print("DECISION RULE:", json.dumps(rule))
(SP / "j1b_result.json").write_text(json.dumps(dict(arms=res, rule=rule, audit=audit), default=str, indent=1), encoding="utf-8")

"""J1: model trigger then investigation. Offline evaluation only; no product code is modified. Protocol: deliverables/radar_integration/05_J1_Protocol.md
usage (WASHEEJ venv, repo root): python tools/radar_compare/j1/j1_eval.py <scratch dir> j1,j2,j3
Inputs in <scratch>: radartr_dev_<j>_fires.csv (model trained on pooled dev1-3 labels), radartr_x_<j>_fires.csv (model trained on Radar's own file), wcases_wj_<j>.parquet (unchanged engine)."""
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
FIRE_LO = pd.Timestamp("2025-12-01")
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


arms_fires = {}      # arm -> list of (dataset, fires df)
audit = {}
for n in NAMES:
    ds = Path(f"data/processed/synthetic/team_v2x_{n}")
    ctx = TeamContext.load(f"wj_{n}", ds_dir=ds, run_detection=True)
    wc = pd.read_parquet(SP / f"wcases_wj_{n}.parquet")
    # (d) the label-free path is untouched: same alerts as the saved unchanged-engine case table
    now = set((a.customer_id, pd.Timestamp(a.as_of).to_period("M").to_timestamp()) for a in ctx.alerts)
    was = set(zip(wc.customer_id, wc.month))
    audit[n] = dict(alerts_now=len(now), alerts_saved=len(was), identical=bool(now == was))
    cfg = M.MONTHLY_DETECT; scfg = replace(cfg, material=M.SUPPORT_MATERIAL)
    pred = ctx.preds[PRIMARY]
    core, sup = pred[pred.measure.isin(M.CORE_MEASURES)], pred[pred.measure.isin(M.SUPPORT_MEASURES)]
    bp = pd.concat([breach_table(core, cfg), breach_table(sup, scfg)], ignore_index=True); bp["core"] = bp.measure.isin(M.CORE_MEASURES)
    arms_fires.setdefault("W", []).append((n, wc[wc.concern.isin(B.WARN)][["customer_id", "month"]]))
    arms_fires.setdefault("WA", []).append((n, wc[wc.concern.isin(B.RM)][["customer_id", "month"]]))
    for tag, key in (("dev", ""), ("x", "x")):
        mf = pd.read_csv(SP / f"radartr_{tag}_{n}_fires.csv", parse_dates=["month"]); mf = mf[(mf.tier == "alert") & (mf.type == "retention")][["customer_id", "month"]]
        mf = mf[mf.month >= FIRE_LO]
        inv = investigate_model_alerts(ctx, mf, bp); inv.to_csv(SP / f"j1_inv_{tag}_{n}.csv", index=False)
        arms_fires.setdefault("M" + key, []).append((n, mf))
        ja = inv[inv.concern.isin(RM_SET)][["customer_id", "month"]]; jb = inv[inv.concern.isin(RM_SET | {"inconclusive"})][["customer_id", "month"]]
        arms_fires.setdefault("JA" + key, []).append((n, ja)); arms_fires.setdefault("JB" + key, []).append((n, jb))
        audit[n][f"investigated_{tag}"] = dict(model_alerts=len(inv), not_investigable=int((~inv.investigated).sum()),
                                               concern=inv.concern.fillna("none").value_counts().to_dict())
    print(n, audit[n], flush=True)

D_rows, H_rows = [], []
for arm, parts in arms_fires.items():
    for n, f in parts:
        truth = pd.read_parquet(Path(f"data/processed/synthetic/team_v2x_{n}") / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
        f = f[f.month >= FIRE_LO] if len(f) else f
        by = f.groupby("customer_id").month.apply(list).to_dict()
        for r in truth.itertuples():
            fm = by.get(r.customer_id, []); cid = n + r.customer_id
            if r.scenario_id in g["decline"]:
                if pd.isna(r.change_onset_month): continue
                w = L.windows(fm, pd.Timestamp(r.change_onset_month))
                D_rows.append(dict(arm=arm, cid=cid, scenario=r.scenario_id, pre90=bool(w["pre90"]), flagged=bool(fm), lead=float(w["lead_months"]) if pd.notna(w["lead_months"]) else np.nan))
            elif r.scenario_id in g["healthy"] or r.scenario_id in g["other"]:
                H_rows.append(dict(arm=arm, cid=cid, scenario=r.scenario_id, flagged=bool(fm)))
D = pd.DataFrame(D_rows); H = pd.DataFrame(H_rows)
D.to_csv(SP / "j1_decline.csv", index=False); H.to_csv(SP / "j1_healthy.csv", index=False)


def ci(k, n): lo, hi = B.wilson(int(k), int(n)); return f"{100*k/n:5.1f}% [{100*lo:.0f}-{100*hi:.0f}] ({k}/{n})"


res = {}
print("\n===== J1 pooled (arms: W warning, WA any-RM, M model, JA/JB joint; x = model trained on Radar's own file) =====")
for arm in ("W", "WA", "M", "JA", "JB", "Mx", "JAx", "JBx"):
    d = D[D.arm == arm]; h = H[(H.arm == arm) & H.scenario.isin(g["healthy"])]
    tp, fp = int(d.flagged.sum()), int(h.flagged.sum()); lead = d.lead[d.lead > 0].median()
    res[arm] = dict(pre90=int(d.pre90.sum()), n_decl=len(d), healthy_flagged=fp, n_healthy=len(h), precision=tp / max(tp + fp, 1), median_lead=float(lead))
    print(f"{arm:4s} pre90 {ci(d.pre90.sum(), len(d))}  healthy flagged {ci(fp, len(h))}  precision {tp/max(tp+fp,1):.2f}  median lead {lead:.1f}")
print("\nper scenario pre-onset % (n):")
t = (D.groupby(["scenario", "arm"]).pre90.mean().unstack()[["W", "WA", "M", "JA", "JB", "Mx", "JAx"]] * 100).round(0); t["n"] = D[D.arm == "W"].groupby("scenario").size(); print(t.to_string())
print("\nhealthy/other flagged % by kind:")
h2 = H.copy(); h2["kind"] = h2.scenario.where(h2.scenario.isin(["S09", "S10", "S11", "S14"]), "look-alikes")
t = (h2.groupby(["kind", "arm"]).flagged.mean().unstack()[["W", "WA", "M", "JA", "JB", "Mx", "JAx"]] * 100).round(1); t["n"] = h2[h2.arm == "W"].groupby("kind").size(); print(t.to_string())

# diagnostics (a), (b), (c)
s10 = lambda arm: int(H[(H.arm == arm) & (H.scenario == "S10")].flagged.sum())
a_share = 1 - s10("JA") / max(s10("M"), 1)
m_catch = set(D[(D.arm == "M") & D.scenario.isin(["S03", "S04", "S05", "S06", "S07"]) & D.pre90].cid)
b_keep = len(m_catch & set(D[(D.arm == "JA") & D.pre90].cid)) / max(len(m_catch), 1)
inv_all = pd.concat([pd.read_csv(SP / f"j1_inv_dev_{n}.csv") for n in NAMES]); c_inc = float((inv_all.concern == "inconclusive").sum() / max(inv_all.investigated.sum(), 1))
print(f"\n(a) share of the model's seasonal (S10) false alarms closed by the investigation: {100*a_share:.0f}%  (M {s10('M')} -> JA {s10('JA')} of {int((H[(H.arm=='M')&(H.scenario=='S10')]).shape[0])})")
print(f"(b) share of the model's pre-onset catches on S03-S07 that JA keeps: {100*b_keep:.0f}% ({len(m_catch & set(D[(D.arm=='JA') & D.pre90].cid))}/{len(m_catch)})")
print(f"(c) share of investigated model alerts ending inconclusive: {100*c_inc:.0f}%; not investigable (no baseline row): {int((~inv_all.investigated).sum())}/{len(inv_all)}")
print("(d) label-free path unchanged:", {n: audit[n]["identical"] for n in NAMES})

# preregistered decision rule (05_J1_Protocol.md), applied once
m, ja, w = res["M"], res["JA"], res["W"]
pc = lambda r: r["pre90"] / r["n_decl"]; hf = lambda r: r["healthy_flagged"] / r["n_healthy"]
rule = dict(r1_pre90_ge_M_minus_5pts=pc(ja) >= pc(m) - 0.05, r2_healthy_le_half_of_M=hf(ja) <= 0.5 * hf(m), r3_pre90_ge_W_plus_10pts=pc(ja) >= pc(w) + 0.10, r4_healthy_le_5pct=hf(ja) <= 0.05,
            r5_label_free_unchanged=all(audit[n]["identical"] for n in NAMES))
rule["ADOPT_joint_tier"] = bool(all(rule.values()))
print("\nDECISION RULE:", json.dumps(rule))
(SP / "j1_result.json").write_text(json.dumps(dict(arms=res, rule=rule, a_share=a_share, b_keep=b_keep, c_inconclusive=c_inc, audit=audit), default=str, indent=1), encoding="utf-8")

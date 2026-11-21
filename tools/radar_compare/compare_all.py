"""Scratch: final same-data comparison. One customer-level table per system; every breakdown is a groupby on it, so all numbers share one definition (eval.loop_eval.windows).
usage: compare_all.py <scratch> <set>   set = radar | wj
Windows fixed before scoring: fires counted from Radar's first scored month (FULL); radar set also MATURE (onsets >= 2026-04, fires >= 2026-01)."""
import sys, json
from pathlib import Path
sys.path.insert(0, ".")
import pandas as pd
from eval import loop_eval as L, benchmark as B
SP = Path(sys.argv[1]); which = sys.argv[2]
if which == "radar":
    SETS = [dict(tag="radar_v2c", truth=SP / "wsynth/radar_v2c", wc="radar_v2c", rad="radar_v2c", tr=None, cust=None)]; g = L.GROUPS["v1"]
else:
    SETS = [dict(tag=n, truth=Path(f"data/processed/synthetic/team_v2x_{n}"), wc=f"wj_{n}", rad=f"radar_wj_{n}", tr=f"radartr_wj_{n}", cust=Path(f"data/processed/synthetic/team_v2x_{n}/public/customers.parquet")) for n in ("n1", "n2")]; g = L.GROUPS["v2"]
WINDOWS = {"FULL": (None, None)} if which == "wj" else {"FULL": (None, None), "MATURE": (pd.Timestamp("2026-04-01"), pd.Timestamp("2026-01-01"))}
D_rows, H_rows, cap = [], [], {}
for S in SETS:
    truth = pd.read_parquet(S["truth"] / "hidden/truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    truth["change_onset_month"] = pd.to_datetime(truth.change_onset_month)
    meta = json.load(open(SP / f"{S['rad']}_meta.json")); fs = pd.Timestamp(meta["first_scored"] + "-01")
    wc = pd.read_parquet(SP / f"wcases_{S['wc']}.parquet"); wb = pd.read_parquet(SP / f"wbase_{S['wc']}.parquet")
    rf = pd.read_csv(SP / f"{S['rad']}_fires.csv", parse_dates=["month"]); rf = rf[rf.type == "retention"]
    sysm = {"WASHEEJ warning tier": wc[wc.concern.isin(B.WARN)], "WASHEEJ any RM case": wc[wc.concern.isin(B.RM)]}
    for k, lab in (("RM rule: money in -20%", "Baseline: bank rule, money in -20%"), ("RM rules combined (any of the four)", "Baseline: bank rules combined"), ("Detector only: level6", "Baseline: WASHEEJ detector, own level only"), ("Detector only: lag12", "Baseline: WASHEEJ detector, same months last year")):
        sysm[lab] = wb[wb.system == k]
    sysm["Radar alert tier"] = rf[rf.tier == "alert"]; sysm["Radar watch tier"] = rf[rf.tier == "watch"]; sysm["Baseline: Radar fixed rules"] = rf[rf.tier == "rules"]
    if S["tr"]:
        tf = pd.read_csv(SP / f"{S['tr']}_fires.csv", parse_dates=["month"]); sysm["Radar alert tier, TRANSFER (no labels from this file)"] = tf[tf.tier == "alert"]; sysm["Radar watch tier, TRANSFER (no labels from this file)"] = tf[tf.tier == "watch"]
    cust = pd.read_parquet(S["cust"])[["customer_id", "size_band", "sector"]] if S["cust"] else None
    dec = truth[truth.scenario_id.isin(g["decline"])]; cens = int(dec.change_onset_month.isna().sum()); dec = dec[dec.change_onset_month.notna()]; cap[S["tag"]] = dict(declining_with_known_onset=len(dec), censored_onset_after_data_end_excluded=cens, onset_before_or_at_first_scored=int((dec.change_onset_month <= fs).sum()), first_scored=str(fs)[:7])
    for wname, (olo, flo) in WINDOWS.items():
        fire_lo = flo or fs
        for sname, f in sysm.items():
            f = f[f.month >= fire_lo]; by = f.groupby("customer_id").month.apply(list).to_dict()
            for r in truth.itertuples():
                fm = by.get(r.customer_id, [])
                if r.scenario_id in g["decline"]:
                    if pd.isna(r.change_onset_month): continue          # onset after the end of the data: outcome unknown, cannot be scored
                    if olo is not None and (r.change_onset_month.year * 12 + r.change_onset_month.month) < (olo.year * 12 + olo.month): continue
                    w = L.windows(fm, pd.Timestamp(r.change_onset_month))
                    D_rows.append(dict(set=S["tag"], window=wname, system=sname, cid=S["tag"] + r.customer_id, scenario=r.scenario_id, pre90=bool(w["pre90"]), flagged=bool(fm), lead=float(w["lead_months"]) if pd.notna(w["lead_months"]) else float("nan")))
                elif r.scenario_id in g["healthy"] or r.scenario_id in g["other"]:
                    H_rows.append(dict(set=S["tag"], window=wname, system=sname, cid=S["tag"] + r.customer_id, scenario=r.scenario_id, flagged=bool(fm)))
D = pd.DataFrame(D_rows); H = pd.DataFrame(H_rows)
ORDER = list(dict.fromkeys(D.system))
def ci(k, n): lo, hi = B.wilson(int(k), int(n)); return f"{100*k/n:5.1f}% [{100*lo:.0f}-{100*hi:.0f}] ({k}/{n})"
print("capped (declining customers whose onset is at or before the first scored month cannot earn pre-onset credit):", json.dumps(cap))
for wname in WINDOWS:
    d = D[D.window == wname]; h = H[(H.window == wname) & H.scenario.isin(g["healthy"])]
    print(f"\n===== {wname}: pre-onset coverage (pre90) and healthy flagged =====")
    for s in ORDER:
        a = d[d.system == s]; b = h[h.system == s]
        tp, fp = int(a.flagged.sum()), int(b.flagged.sum()); lead = a.lead[a.lead > 0].median()
        print(f"{s:58s} pre90 {ci(a.pre90.sum(), len(a))}   healthy flagged {ci(b.flagged.sum(), len(b))}   precision {tp/max(tp+fp,1):.2f} ({tp}/{tp+fp})   median lead {lead:.1f} mo (n={int((a.lead>0).sum())})")
d = D[D.window == "FULL"]; h = H[H.window == "FULL"]
print("\n===== FULL: pre-onset coverage by scenario (n per scenario in the last column) =====")
t = (d.groupby(["scenario", "system"]).pre90.mean().unstack()[ORDER] * 100).round(0); t["n"] = d[d.system == ORDER[0]].groupby("scenario").size(); print(t.to_string())
print("\n===== FULL: healthy and other customers flagged (% ) by kind =====")
h2 = h.copy(); h2["kind"] = h2.scenario.where(h2.scenario.isin(["S09", "S10", "S11"]), "look-alikes"); n_k = h2[h2.system == ORDER[0]].groupby("kind").size()
t = (h2.groupby(["kind", "system"]).flagged.mean().unstack()[ORDER] * 100).round(1); t["n"] = n_k; print(t.to_string())
if which == "wj":
    cu = pd.concat([pd.read_parquet(S["cust"]).assign(set=S["tag"]).assign(cid=lambda x: S["tag"] + x.customer_id)[["cid", "size_band", "sector"]] for S in SETS])
    for col in ("size_band", "sector"):
        dd = d.merge(cu, on="cid"); hh = h[h.scenario.isin(g["healthy"])].merge(cu, on="cid")
        print(f"\n===== FULL: pre-onset coverage by {col} (n declining) =====")
        t = (dd.groupby([col, "system"]).pre90.mean().unstack()[ORDER] * 100).round(0); t["n"] = dd[dd.system == ORDER[0]].groupby(col).size(); print(t.to_string())
        print(f"----- healthy flagged by {col} (n healthy) -----")
        t = (hh.groupby([col, "system"]).flagged.mean().unstack()[ORDER] * 100).round(1); t["n"] = hh[hh.system == ORDER[0]].groupby(col).size(); print(t.to_string())
else:
    v = pd.read_csv(SP / "radar_v2c_variants.csv"); v["cid"] = "radar_v2c" + v.client_id
    for wname in WINDOWS:
        dd = D[D.window == wname].merge(v[["cid", "variant"]], on="cid")
        print(f"\n===== {wname}: pre90 by signal variant (abrupt = مفاجئ) =====")
        t = (dd.groupby(["variant", "system"]).pre90.mean().unstack()[ORDER] * 100).round(0); t["n"] = dd[dd.system == ORDER[0]].groupby("variant").size(); print(t.to_string())
out = dict(capped=cap, decline_rows=D.to_dict("records")[:0])
(SP / f"final_{which}.json").write_text(json.dumps(dict(capped=cap), default=str), encoding="utf-8")
D.to_csv(SP / f"final_{which}_decline.csv", index=False); H.to_csv(SP / f"final_{which}_healthy.csv", index=False)

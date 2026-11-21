"""Scratch: per-scenario, healthy look-alike and size-band breakdown for the FULL window (fires from Radar's first scored month). Same definitions as compare2.py."""
import sys, json
from pathlib import Path
sys.path.insert(0, ".")
import pandas as pd
from eval import loop_eval as L, benchmark as B
SP = Path(sys.argv[1]); names = sys.argv[2].split(","); g = L.GROUPS["v2"]
rows = []; healthy_rows = []; seg_rows = []
for name in names:
    ds = Path(f"data/processed/synthetic/team_v2x_{name}")
    truth = pd.read_parquet(ds / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    cust = pd.read_parquet(ds / "public" / "customers.parquet")[["customer_id", "size_band", "sector"]]
    meta = json.load(open(SP / f"radar_wj_{name}_meta.json")); fs = pd.Timestamp(meta["first_scored"] + "-01")
    wc = pd.read_parquet(SP / f"wcases_wj_{name}.parquet"); rf = pd.read_csv(SP / f"radar_wj_{name}_fires.csv", parse_dates=["month"])
    sysm = {"WJ warning": wc[wc.concern.isin(B.WARN)][["customer_id", "month"]], "WJ any-RM": wc[wc.concern.isin(B.RM)][["customer_id", "month"]],
            "Radar alert": rf[(rf.tier == "alert") & (rf.type == "retention")][["customer_id", "month"]], "Radar watch": rf[(rf.tier == "watch") & (rf.type == "retention")][["customer_id", "month"]]}
    for k, f in sysm.items():
        f = f[f.month >= fs]; by = f.groupby("customer_id").month.apply(list).to_dict()
        for r in truth.itertuples():
            fm = by.get(r.customer_id, [])
            if r.scenario_id in g["decline"]:
                w = L.windows(fm, pd.Timestamp(r.change_onset_month))
                rows.append(dict(ds=name, system=k, customer_id=r.customer_id, scenario=r.scenario_id, pre90=bool(w["pre90"])))
            elif r.scenario_id in g["healthy"] or r.scenario_id in g["other"]:
                healthy_rows.append(dict(ds=name, system=k, customer_id=r.customer_id, scenario=r.scenario_id, flagged=bool(fm)))
D = pd.DataFrame(rows); H = pd.DataFrame(healthy_rows)
print("PRE-ONSET COVERAGE by scenario (pooled", names, ")"); print((D.groupby(["scenario", "system"]).pre90.mean().unstack()*100).round(0).to_string())
print("\nHEALTHY / OTHER FLAGGED % by kind (pooled)")
H["kind"] = H.scenario.where(H.scenario.isin(["S09", "S10", "S11"]), "L-lookalikes")
print((H.groupby(["kind", "system"]).flagged.mean().unstack()*100).round(1).to_string())
print("\nlookalikes worst (any system >= 10%)")
x = (H[H.scenario.str.startswith("L")].groupby(["scenario", "system"]).flagged.mean().unstack()*100).round(0); print(x[(x>=10).any(axis=1)].to_string())
cu = pd.concat([pd.read_parquet(f"data/processed/synthetic/team_v2x_{n}/public/customers.parquet")[["customer_id","size_band"]].assign(ds=n) for n in names])
D2 = D.merge(cu, on=["customer_id","ds"]); print("\nPRE-ONSET by size band"); print((D2.groupby(["size_band","system"]).pre90.mean().unstack()*100).round(0).to_string())
H2 = H.merge(cu, on=["customer_id","ds"]); print("\nHEALTHY flagged by size band (S10,S11,L only)"); print((H2[H2.scenario!="S09"].groupby(["size_band","system"]).flagged.mean().unstack()*100).round(1).to_string())

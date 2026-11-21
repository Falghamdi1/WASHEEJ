"""Scratch: extract Radar's alert episodes (alert and watch tiers) and monthly scores from a finished run, without modifying anything."""
import os, sys, json
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from app.pipeline import runner, alerts as al
run, out = sys.argv[1], sys.argv[2]
m = runner._load(run, "model"); t = runner._load(run, "validate")["tables"]
D, W, ev = m["D"], m["W"], m["evaluation"]
thr = ev["thresholds"]; td = ev["distress"]["threshold"]
seg = t["clients"].set_index("client_id")["segment"].to_dict()
rows = []
for tier, th in (("alert", thr), ("watch", dict(alert=thr["watch"], watch=thr["watch"] * .5, critical=thr["critical"]))):
    eps = al.build_episodes(D, W["score"], W["distress"], th, td, seg_map=seg if tier == "alert" else None)
    for e in eps:
        rows.append(dict(customer_id=e["client_id"], month=pd.Timestamp(e["first"]).to_period("M").to_timestamp(), tier=tier, type=e["type"]))
pd.DataFrame(rows).to_csv(out + "_fires.csv", index=False)
sc = D[["client_id", "month"]].assign(score=W["score"], distress=W["distress"], tag=W["tag"])
sc.to_csv(out + "_scores.csv", index=False)
json.dump(dict(first_scored=W["first_scored"], scheme=ev["scheme"], thr={k: float(v) for k, v in thr.items() if k in ("alert","watch","critical")}, wf_models=len(W["models"])), open(out + "_meta.json", "w"))
print("first_scored", W["first_scored"], "episodes", len(rows), {k: v for k, v in pd.DataFrame(rows).groupby(['tier','type']).size().items()})
print("thr", {k: (round(v,3) if isinstance(v,float) else None) for k,v in thr.items() if k in ('alert','watch','critical')})

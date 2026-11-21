"""Scratch: TRANSFER test. Use the production model Radar trained on its OWN 2,000-client file (labels in that file only) and score a WASHEEJ-generator workbook
with NO labels read from it. Thresholds are Radar's own, from its validation period. Episodes built as in Radar (no distress track)."""
import sys, os, json
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from app.pipeline import runner, ingest, validate, nlp, features as feat, alerts as al
train_run, xlsx, out = sys.argv[1], sys.argv[2], sys.argv[3]
emit = lambda *a, **k: None
m = runner._load(train_run, "model"); n0 = runner._load(train_run, "nlp"); names_train = n0["names"]
W, ev = m["W"], m["evaluation"]; model = W["models"][W["production"]]["main"]; thr = ev["thresholds"]
tables, _ = ingest.read_workbook(xlsx, emit); t, _ = validate.validate(tables, emit)
months = sorted(t["snapshot"].snapshot_month.unique())
events, _, _ = nlp.run_nlp(t["events"], pd.Timestamp(months[len(months) // 2]) + pd.offsets.MonthEnd(0), "data/nlp_corpus.csv", emit)
P = feat.Panel(t, events); idx, X, names, ref = feat.build_features(P)
pos = {n: i for i, n in enumerate(names)}
Xf = np.full((X.shape[0], len(names_train)), np.nan, dtype=np.float32)
for j, n in enumerate(names_train):
    if n in pos: Xf[:, j] = X[:, pos[n]]
score = np.full(len(idx), np.nan); ok = idx.sufficient.values
score[ok] = model.predict(Xf[ok])
D = idx[["client_id", "month"]].copy(); D["confirmed"] = False
seg = t["clients"].set_index("client_id")["segment"].to_dict()
rows = []
for tier, th in (("alert", thr), ("watch", dict(alert=thr["watch"], watch=thr["watch"] * .5, critical=thr["critical"]))):
    for e in al.build_episodes(D, score, None, th, 0.5, seg_map=seg if tier == "alert" else None):
        rows.append(dict(customer_id=e["client_id"], month=pd.Timestamp(e["first"]).to_period("M").to_timestamp(), tier=tier, type=e["type"]))
pd.DataFrame(rows).to_csv(out + "_fires.csv", index=False)
json.dump(dict(first_scored=str(pd.Timestamp(idx.loc[ok, "month"].min()))[:7], scheme="transfer", missing_features=int(sum(n not in pos for n in names_train)), n_features=len(names_train),
               thr={k: float(v) for k, v in thr.items() if k in ("alert", "watch", "critical")}, scored_rows=int(ok.sum())), open(out + "_meta.json", "w"))
print(out, "episodes", pd.DataFrame(rows).groupby("tier").size().to_dict(), "missing features", sum(n not in pos for n in names_train), "of", len(names_train))

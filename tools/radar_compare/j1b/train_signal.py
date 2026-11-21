"""J1b: train Radar's 'blend' model family offline under decision D1, using Radar's own modules unchanged. Run in the Radar venv from the Radar folder.
usage: python train_signal.py <training workbook> <artifact.pkl>
Threshold rule = Radar's fallback when no validation period exists: out-of-fold predictions (3 folds grouped by customer); alert = max F0.5, watch = max F1 capped at 0.7*alert."""
import sys, pickle
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from app.pipeline import ingest, validate, nlp, features as feat, modeling as mdl
xlsx, out = sys.argv[1], sys.argv[2]
emit = lambda *a, **k: None
tables, _ = ingest.read_workbook(xlsx, emit); t, _ = validate.validate(tables, emit)
months = sorted(t["snapshot"].snapshot_month.unique())
events, _, _ = nlp.run_nlp(t["events"], pd.Timestamp(months[len(months) // 2]) + pd.offsets.MonthEnd(0), "data/nlp_corpus.csv", emit)
P = feat.Panel(t, events); idx, X, names, ref = feat.build_features(P)
D = mdl.prepare_targets(idx, t["labels"])
rows = (D.sufficient & D.y90.notna()).values
spec = next(s for s in mdl.candidate_specs(names, True) if s["key"] == "blend")
ids = D.client_id.values; uniq = np.unique(ids[rows]); rng = np.random.RandomState(0); rng.shuffle(uniq)
fold = {c: k % 3 for k, c in enumerate(uniq)}; fk = np.array([fold.get(c, -1) for c in ids]); oof = np.full(len(D), np.nan)
for k in range(3):
    a = rows & (fk != k); b = rows & (fk == k)
    m, _, _ = mdl.fit_spec(spec, X, D, a); oof[b] = m.predict(X[b])
y = D.y90.values[rows]; p = oof[rows]
t_alert, at = mdl.best_threshold(y, p, .5); t_watch, wt = mdl.best_threshold(y, p, 1.0)
if t_watch > t_alert * .7: t_watch = t_alert * .7
t_crit = mdl.threshold_for_precision(y, p, .95) or t_alert
final, n, npos = mdl.fit_spec(spec, X, D, rows)
thr = dict(alert=float(t_alert), watch=float(t_watch), critical=float(max(t_crit, t_alert)))
pickle.dump(dict(model=final, names=names, thr=thr, manifest=dict(rows=int(n), positives=int(npos), labelled_months=[str(m)[:7] for m in sorted(D.loc[rows, 'month'].unique())],
            oof_alert=at, features=len(names), cv="3-fold grouped by customer", spec=spec["key"])), open(out, "wb"))
print("trained", dict(rows=int(n), positives=int(npos), thr=thr, oof_alert=at))

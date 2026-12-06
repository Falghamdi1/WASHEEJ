"""Program Stage 2: Brier score and calibration of the E2 LightGBM score on DEVELOPMENT data (user request 6 Dec 2026, before the freeze).
SYNTHETIC DATA ONLY. Writes stage2/dev_calibration.json. Nothing here is a probability of anything real and nothing is shown on screen.

The frozen E2 candidate warns when the RAW LightGBM score reaches a threshold; calibration is NOT part of the decision. The numbers below say
how far the raw score is from a probability on the development training population (E2 rows: all eligible months of healthy and recovery
customers plus a decliner's months in the 60 days after onset; the positive share is a property of that sampling, not of any bank).
  raw          the LightGBM score as it comes out (unweighted logistic loss, so it targets that population's rate)
  isotonic     fold-wise isotonic calibration (the calibrator for seed i is fitted on the other seeds' out-of-fold scores)
  platt        fold-wise Platt scaling, the same way
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from eval import s2_dev as S
from eval import s2_models as M
from washeej import config

OUT = config.RESULTS / "stage2" / "dev_calibration.json"


def run() -> dict:
    res = dict(label=config.SYNTHETIC_LABEL, population="E2 rows, central development seeds, out-of-fold", banks={})
    for b in S.BANKS:
        D = S.load_bank(b)
        cols = S.cols_for(b, D[("central", 1)])
        info = json.loads((S.OUT / f"{b}.json").read_text(encoding="utf-8"))["questions"]["e2"]["info"]
        leaves = info["G_hyper"]["value"]
        sc = S.oof(D, "G", "y_e2", cols, leaves)
        rows = {i: D[("central", i)][["customer_id", "month", "y_e2"]].merge(sc[("central", i)], on=["customer_id", "month"]) for i in S.SEEDS}
        rows = {i: r[r.y_e2.notna()] for i, r in rows.items()}
        y_all = np.concatenate([rows[i].y_e2.to_numpy(int) for i in S.SEEDS])
        p_raw = np.concatenate([rows[i].p.to_numpy() for i in S.SEEDS])
        out = dict(n_rows=int(len(y_all)), positives=int(y_all.sum()), base_rate=round(float(y_all.mean()), 5),
                   brier_constant_base_rate=round(float(y_all.mean() * (1 - y_all.mean())), 6))
        cal = {"raw": p_raw}
        for kind in ("isotonic", "platt"):
            parts = []
            for i in S.SEEDS:
                others = [k for k in S.SEEDS if k != i]
                f = M.calibrator(kind, np.concatenate([rows[k].p.to_numpy() for k in others]), np.concatenate([rows[k].y_e2.to_numpy(int) for k in others]))
                parts.append(f(rows[i].p.to_numpy()))
            cal[kind] = np.concatenate(parts)
        for name, p in cal.items():
            q = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False)
            rel = pd.DataFrame(dict(p=p, y=y_all)).groupby(q).agg(mean_predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
            out[name] = dict(brier=round(M.brier(p, y_all), 6), brier_skill_vs_constant=round(1 - M.brier(p, y_all) / (y_all.mean() * (1 - y_all.mean())), 4),
                             mean_predicted=round(float(p.mean()), 5),
                             reliability_deciles=rel.round(5).reset_index(drop=True).to_dict("list"))
        res["banks"][b] = out
        print(b, {k: (v["brier"], v["brier_skill_vs_constant"]) for k, v in out.items() if isinstance(v, dict) and "brier" in v}, flush=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run()

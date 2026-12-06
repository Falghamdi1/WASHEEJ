"""Program Stage 2: post-mortem of the FAILED V1 validation (rule 2 in banks B and C). SYNTHETIC DATA ONLY. Written AFTER the V2 candidate was frozen; NOT used for V2.
Reads the V1 validation datasets only to describe why V1's operating point moved. It applies V1's frozen models and thresholds; it never scores V2 on these seeds
(that would be a repeated evaluation against the same validation seeds) and nothing here feeds a candidate.

  python -m eval.s2_v1_postmortem      writes stage2/v1_postmortem.json
"""
from __future__ import annotations

import json
import pickle
import re
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from eval import early_eval as E
from eval import s2_features as S2
from eval import s2_freeze as FZ
from eval import s2_validate as V1
from eval import s2_v2_dev as VD
from washeej import config

OUT = config.RESULTS / "stage2" / "v1_postmortem.json"


def stress_info(b: str, i: int, bst, spec_b: dict) -> dict:
    n = f"p6v4_{b}_central_val{i}"
    fr = V1.fr(n)
    ft = S2.table(n, fr, b)
    d = ft[ft.received & (ft.mi >= 12)].copy()
    d["customer_id"] = fr + ":" + d.customer_id
    d["p"] = bst.predict(d[spec_b["columns"]])
    truth, cu, _, _ = E._public(fr)
    truth = E.prefix(truth, fr)
    stress = truth.customer_id[truth.role.isin(["healthy", "recovery"])]
    m = d.groupby("customer_id").p.max().reindex(stress).fillna(-np.inf)
    s0 = set(E.prefix(E.load_scored(fr)["flags"]["WASHEEJ warning"][["customer_id", "month"]], fr).customer_id)
    s0f = pd.Series(stress.isin(s0).to_numpy(), index=stress)
    thr = spec_b["threshold"]
    added = (m >= thr) & ~s0f
    mm = m[np.isfinite(m)]
    tr = truth.set_index("customer_id")
    return dict(n_stress=int(len(m)), s0_rate=float(s0f.mean()), increase_pts=100.0 * float(((s0f | (m >= thr)).mean() - s0f.mean())),
                added=int(added.sum()), quantiles={q: round(float(np.quantile(mm, q)), 4) for q in (0.5, 0.9, 0.99, 0.999)}, share_over_threshold_pct=round(100 * float((m >= thr).mean()), 3),
                share_over_0_3_pct=round(100 * float((mm >= 0.3).mean()), 2), added_by_pattern=tr.loc[m.index[added]].scenario_id.value_counts().to_dict(),
                n_by_pattern=tr.loc[m.index].scenario_id.value_counts().to_dict())


def main() -> None:
    v1 = json.loads(FZ.SPEC.read_text(encoding="utf-8"))
    dev = json.loads((VD.OUT / "diagnostics.json").read_text(encoding="utf-8"))["banks"]
    out = dict(label=config.SYNTHETIC_LABEL, note="V1 post-mortem on validation (seeds 82004-82006); written after the V2 freeze; not used for V2", banks={})
    for b in "abcd":
        spec_b = v1["banks"][b]["full"]
        bst = lgb.Booster(model_file=str(config.ROOT / spec_b["model_file"]))
        out["banks"][b] = {i: stress_info(b, i, bst, spec_b) for i in (4, 5, 6)}
        out["banks"][b]["frozen_threshold"] = spec_b["threshold"]
        print(b, {i: (round(v["increase_pts"], 3), v["share_over_threshold_pct"]) for i, v in out["banks"][b].items() if isinstance(v, dict)}, flush=True)
    OUT.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

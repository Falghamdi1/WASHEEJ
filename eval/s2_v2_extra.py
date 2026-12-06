"""Program Stage 2 E2 V2: development-only evaluation of the selected configuration (segments, full metrics) and comparisons. SYNTHETIC DATA ONLY.
Development seeds 81001-81003 only. Reads the cached out-of-fold scores of eval/s2_v2_dev.py. Nothing here reads validation data.

  python -m eval.s2_v2_extra     writes stage2/v2/selected_evaluation.json

For the selected candidate and beta*, each held-out seed uses the threshold matched on the other two seeds (the transfer rule), so every figure is an honest
held-out development figure, not an in-sample one.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from eval import early_eval as E
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import s2_dev as S
from eval import s2_v2_dev as V
from washeej import config


def nested_fires(b: str, scores: pd.DataFrame, ctx: V.Ctx, cand: str, variant: str, beta: float) -> tuple[pd.DataFrame, dict]:
    kind, k2 = V.CANDS[cand]
    col = f"{kind}|{variant}"
    ser = {i: V.customer_series(scores, col, i, k2) for i in V.SEEDS}
    out, thr = [], {}
    for i in V.SEEDS:
        others = [k for k in V.SEEDS if k != i]
        t = H.matched_threshold(pd.concat([ctx.stress_max(k, ser[k]) for k in others]), pd.concat([ctx.s0_flag(k) for k in others]), beta / 100.0)
        thr[i] = float(t)
        out.append(V.fires_at(scores, col, i, k2, t))
    return pd.concat(out, ignore_index=True), thr


def detail(b: str, scores: pd.DataFrame, ctx: V.Ctx, cand: str, variant: str, beta: float) -> dict:
    """Full held-out metrics (pooled over the three held-out seeds) for S0 plus the candidate: P7/S2 `evaluate2` metrics and per-decliner detection for segments."""
    fires, thr = nested_fires(b, scores, ctx, cand, variant, beta)
    s0 = pd.concat([ctx.seed[i]["s0"] for i in V.SEEDS], ignore_index=True)
    res0, vec0 = S.evaluate2(s0, b, "central")
    res1, vec1 = S.evaluate2(pd.concat([s0, fires], ignore_index=True), b, "central")
    return dict(thresholds=thr, s0=res0, candidate=res1, vec0=vec0, vec1=vec1)


def segments(parts: dict, which: str = "det60") -> dict:
    out = {}
    rows = []
    for b, p in parts.items():
        d0 = p["vec0"][p["vec0"].role == "decline"].set_index("customer_id")[which]
        d1 = p["vec1"][p["vec1"].role == "decline"].set_index("customer_id")[which].reindex(d0.index)
        for i in V.SEEDS:
            fr = P7.fr(b, "central", i)
            cu = pd.read_parquet(config.SYNTH / fr / "public" / "customers.parquet")[["customer_id", "sector", "size_band"]]
            tr = pd.read_parquet(config.SYNTH / fr / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id"]]
            m = cu.merge(tr, on="customer_id").assign(customer_id=lambda x, fr=fr: fr + ":" + x.customer_id)
            m = m[m.customer_id.isin(d0.index)]
            rows.append(m.assign(bank=b, s0=d0.reindex(m.customer_id).to_numpy(), cand=d1.reindex(m.customer_id).to_numpy()))
    x = pd.concat(rows)
    for key in ("sector", "size_band", "scenario_id", "bank"):
        out[key] = {str(k): dict(n=int(len(g)), s0=int(g.s0.sum()), candidate=int(g.cand.sum()), gain_pts=round(100 * float(g.cand.sum() - g.s0.sum()) / len(g), 1)) for k, g in x.groupby(key)}
    return out


def main() -> None:
    sel = json.loads((V.OUT / "transfer_results.json").read_text(encoding="utf-8"))["selection"]
    cand = sel["selected"]
    if cand is None:
        raise SystemExit("no eligible candidate: nothing to evaluate in detail")
    beta = sel["per_candidate"][cand]["beta_star"]
    out = dict(label=config.SYNTHETIC_LABEL, candidate=cand, beta_star=beta, banks={})
    parts = {}
    for b in V.BANKS:
        sc, ctx = V.oof_scores(b), V.Ctx(b)
        d = detail(b, sc, ctx, cand, "full", beta)
        parts[b] = d
        out["banks"][b] = dict(thresholds=d["thresholds"], s0=d["s0"], candidate=d["candidate"])
        print(b, "det60", d["s0"]["det60"]["k"], "->", d["candidate"]["det60"]["k"], "stress", d["s0"]["stress_fp"]["k"], "->", d["candidate"]["stress_fp"]["k"], flush=True)
    out["segments_det60"] = segments(parts)
    (V.OUT / "selected_evaluation.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

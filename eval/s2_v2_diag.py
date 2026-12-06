"""Program Stage 2: E2 V1 development-only diagnostics D1-D5 (protocol docs/program/05_Stage2_E2_V2_Development_Protocol.md section 6).
SYNTHETIC DATA ONLY. Development seeds 81001-81003 only; reads the cached out-of-fold scores of eval/s2_v2_dev.py. Nothing here reads validation data.

  python -m eval.s2_v2_diag          writes stage2/v2/diagnostics.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from eval import early_eval as E
from eval import p7_dev as P7
from eval import p7_harness as H
from eval import s2_dev as S
from eval import s2_v2_data as DATA
from eval import s2_v2_dev as V
from washeej import config

STARTS = {1: "2023-02-01", 2: "2023-05-01", 3: "2022-11-01"}          # generator development calendars by seed (simgen.generator_v4.STARTS, seed % 3)
GROUPS_DROP = {"whole_payer": ("payer_lost_n", "payer_lost_share"), "renewals": ("fac_renewal",), "payers_other": ("payer_count_ratio", "collections_ratio"),
               "own_account": ("own_out_ratio", "own_out_excess_share", "m_own_ratio"), "payroll": ("pay_benef_ratio", "pay_files_ratio", "pay_late_excess", "headcount_ratio", "payroll_amt_ratio"),
               "balances": ("bal_mean_ratio", "bal_min_ratio", "buffer_ratio", "m_balance_ratio"), "engagement": ("logins_ratio", "users_ratio", "failed_ratio"),
               "trend": ("inflow_ratio_own", "inflow_ratio_3m", "inflow_slope_6m", "months_below_expected", "inflow_vol_12m"), "monthly_flow": ("inflow_ratio", "outflow_ratio", "card_ratio"),
               "coverage_calendar": ("months_received_12m", "prev_month_late", "prev_month_missing", "ramadan_share_m", "ramadan_share_next", "products_held_change_12m"),
               "notes": tuple(S.NOTES)}


def d2_score_distribution(b, sc, ctx) -> dict:
    """D2: maximum E2 score of stress-set customers per seed (quantiles) and S0's own stress-set rate per seed."""
    out = {}
    for i in V.SEEDS:
        m = ctx.stress_max(i, V.customer_series(sc, "G|full", i, False))
        m = m[np.isfinite(m)]
        s0 = ctx.s0_flag(i)
        out[i] = dict(calendar_start=STARTS[i], n_stress=int(ctx.seed[i]["n_stress"]), s0_stress_rate=float(s0.mean()),
                      score_quantiles={q: round(float(np.quantile(m, q)), 5) for q in (0.5, 0.9, 0.95, 0.99, 0.999)}, share_scored_over_0_3=float((m >= 0.3).mean()))
    return out


def d3_composition(b, sc, ctx) -> dict:
    """D3: who the added false positives are, at V1's operating rule (one threshold per bank, +0.5 on pooled out-of-fold scores)."""
    ser = {i: V.customer_series(sc, "G|full", i, False) for i in V.SEEDS}
    pooled = pd.concat([ctx.stress_max(i, ser[i]) for i in V.SEEDS])
    thr = H.matched_threshold(pooled, pd.concat([ctx.s0_flag(i) for i in V.SEEDS]), 0.005)
    rows = []
    for i in V.SEEDS:
        held, s0h = ctx.stress_max(i, ser[i]), ctx.s0_flag(i)
        new = held.index[(held >= thr) & ~s0h]
        cu = pd.read_parquet(config.SYNTH / P7.fr(b, "central", i) / "public" / "customers.parquet").assign(customer_id=lambda x, i=i: P7.fr(b, "central", i) + ":" + x.customer_id)
        tr = ctx.seed[i]["truth"][["customer_id", "role", "scenario_id"]]
        allst = cu.merge(tr, on="customer_id")
        allst = allst[allst.customer_id.isin(ctx.seed[i]["stress"])]
        allst["added_fp"] = allst.customer_id.isin(new)
        rows.append(allst.assign(seed=i))
    d = pd.concat(rows)
    out = dict(threshold=float(thr), added_total=int(d.added_fp.sum()), stress_total=int(len(d)))
    for key in ("role", "scenario_id", "sector", "size_band"):
        g = d.groupby(key).added_fp.agg(["sum", "count"])
        out[f"by_{key}"] = {str(k): dict(added=int(r["sum"]), n=int(r["count"]), rate_pct=round(100 * float(r["sum"]) / max(int(r["count"]), 1), 2)) for k, r in g.iterrows()}
    return out


def d5_discrimination(b, sc) -> dict:
    out = {}
    lab = pd.concat([pd.read_parquet(config.RESULTS / "stage2" / "labels" / f"{P7.fr(b, 'central', i)}.parquet").assign(
        customer_id=lambda x, i=i: P7.fr(b, "central", i) + ":" + x.customer_id) for i in V.SEEDS])
    x = sc.merge(lab[["customer_id", "month", "y_e2"]], on=["customer_id", "month"], how="left")
    x = x[x.y_e2.notna()]
    y = x.y_e2.to_numpy(int)
    for col in [c for c in sc.columns if "|" in c]:
        p = x[col].to_numpy()
        out[col] = dict(pr_auc=round(float(average_precision_score(y, p)), 4), roc_auc=round(float(roc_auc_score(y, p)), 4), brier=round(float(np.mean((p - y) ** 2)), 6),
                        base_rate=round(float(y.mean()), 5), mean_score=round(float(p.mean()), 5))
    return out


def d4_group_drop(b, D, ctx) -> dict:
    """D4: LightGBM without one feature group at a time; nested transfer at beta 0.50: realized increase (mean, SD, max over 3 held-out seeds) and detection gain."""
    info = json.loads((S.OUT / f"{b}.json").read_text(encoding="utf-8"))["questions"]["e2"]["info"]
    leaves = info["G_hyper"]["value"]
    base_cols = S.cols_for(b, D[("central", 1)])
    res = {}
    for name, drop in [("none", ())] + list(GROUPS_DROP.items()):
        cols = [c for c in base_cols if c not in drop]
        if name != "none" and len(cols) == len(base_cols):
            continue
        parts = []
        for i in V.SEEDS:
            tr, y = S._y(pd.concat([D[("central", k)] for k in V.SEEDS if k != i], ignore_index=True), "y_e2")
            te = D[("central", i)]
            parts.append(te[["customer_id", "month", "months_below_expected"]].assign(seed=i, **{"G|x": V.fit_score("G", tr, y, cols, leaves)(te)}))
        sc = pd.concat(parts, ignore_index=True)
        ser = {i: V.customer_series(sc, "G|x", i, False) for i in V.SEEDS}
        r, det, s0d, n = [], 0, 0, 0
        for i in V.SEEDS:
            others = [k for k in V.SEEDS if k != i]
            thr = H.matched_threshold(pd.concat([ctx.stress_max(k, ser[k]) for k in others]), pd.concat([ctx.s0_flag(k) for k in others]), 0.005)
            held, s0h = ctx.stress_max(i, ser[i]), ctx.s0_flag(i)
            r.append(100.0 * float(((s0h | (held >= thr)).mean() - s0h.mean())))
            sd = ctx.seed[i]
            both = pd.concat([sd["s0"], V.fires_at(sc, "G|x", i, False, thr)], ignore_index=True)
            det += int(ctx.det(i, both).sum()); s0d += int(sd["det_s0"].sum()); n += len(sd["decl"])
        res[name] = dict(n_columns=len(cols), realized_mean=round(float(np.mean(r)), 3), realized_sd=round(float(np.std(r, ddof=1)), 3), realized_max=round(float(np.max(r)), 3),
                         gain_pts=round(100 * (det - s0d) / n, 2))
        print(b, "drop", name, res[name], flush=True)
    return res


def main() -> None:
    out = dict(label=config.SYNTHETIC_LABEL, banks={})
    for b in V.BANKS:
        sc, ctx = V.oof_scores(b), V.Ctx(b)
        D = DATA.load_central(b)
        out["banks"][b] = dict(d2_stress_score_distribution=d2_score_distribution(b, sc, ctx), d3_added_false_positives=d3_composition(b, sc, ctx),
                               d5_discrimination_calibration=d5_discrimination(b, sc), d4_feature_group_drop=d4_group_drop(b, D, ctx))
        (V.OUT / "diagnostics.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
        print(b, "diagnostics done", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

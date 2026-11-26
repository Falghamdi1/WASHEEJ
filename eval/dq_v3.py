"""Data-quality, realism and shortcut report for generator-v3 datasets. SYNTHETIC DATA. Reads hidden truth (eval only).

  python -m eval.dq_v3 team_v4_central_dev1 team_v4_pessimistic_dev1 team_v4_optimistic_dev1

Checks follow deliverables/data_intelligence/02_Improved_Data_Architecture.md sections 6 and 7. No detection engine output
is used anywhere: the generator is validated before any engine metric on it is looked at.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline

from washeej import config
from washeej.sim import team_generator_v3 as V3

OUT = config.RESULTS / "data_intelligence"
MOVE_FIELDS = [("inflow_amount", -1), ("payroll_employees", -1), ("pos_volume", -1), ("avg_balance", -1),
               ("self_transfer_out_amount", +1), ("own_transfer_out_other_banks", +1), ("loan_outstanding", -1),
               ("digital_logins", -1), ("failed_txn_count", +1)]


def load(name: str) -> dict:
    d = config.SYNTH / name
    return dict(
        monthly=pd.read_parquet(d / "public" / "monthly.parquet"), customers=pd.read_parquet(d / "public" / "customers.parquet"),
        products=pd.read_parquet(d / "public" / "products.parquet"), events=pd.read_parquet(d / "public" / "events.parquet"),
        coverage=pd.read_parquet(d / "public" / "data_coverage.parquet"),
        tx=pd.read_parquet(d / "events" / "transactions.parquet"), balances=pd.read_parquet(d / "events" / "balances.parquet"),
        payroll=pd.read_parquet(d / "events" / "payroll_files.parquet"), truth=pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet"),
        note_kinds=pd.read_parquet(d / "hidden" / "v3_note_kinds_hidden.parquet"),
        meta=json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8")),
        validation=json.loads((d / "meta" / "validation_report.json").read_text(encoding="utf-8")))


# ===================================================================================== consistency and chronology
def consistency(x: dict) -> dict:
    tx, bal, pay, t = x["tx"], x["balances"], x["payroll"], x["truth"]
    signed = tx.assign(v=np.where(tx.direction == "in", tx.amount, -tx.amount)).groupby(["customer_id", "date"]).v.sum()
    b = bal.sort_values(["customer_id", "date"])
    flows = signed.reindex(pd.MultiIndex.from_frame(b[["customer_id", "date"]]), fill_value=0.0).to_numpy()
    cum = pd.Series(flows, index=b.index).groupby(b.customer_id).cumsum()
    err = np.abs(b.eod_balance - b.opening_balance - cum)
    a = pay.groupby("customer_id").amount.sum()
    c = tx[tx.flow == "payroll"].groupby("customer_id").amount.sum()
    dec = t[t.role == "decline"]
    return dict(
        balance_identity_max_abs_error=round(float(err.max()), 2),
        negative_balances=int((b.eod_balance < -1).sum()),
        payroll_files_vs_transactions_max_rel_error=float(np.abs(a - c.reindex(a.index)).div(a).max()),
        transactions_outside_the_data_months=int(((tx.date < x["monthly"].month.min())
                                                   | (tx.date > x["monthly"].month.max() + pd.offsets.MonthEnd(0))).sum()),
        available_before_occurred=int((tx.available_at < tx.date).sum()),
        onset_before_driver=int((dec.onset_at < dec.driver_at).sum()),
        outcome_before_onset=int((dec.outcome_at < dec.onset_at).sum()),
        validation_failures=x["validation"]["failures"], validation_warnings=x["validation"]["warnings"])


# ===================================================================================== distributions and diversity
def distributions(x: dict) -> dict:
    m = x["monthly"].merge(x["coverage"][["customer_id", "month", "status"]], on=["customer_id", "month"])
    m = m[m.status == "received"].sort_values(["customer_id", "month"])
    li = np.log(m.inflow_amount.replace(0, np.nan))
    spread = li.groupby(m.customer_id).diff()
    tx = x["tx"]
    col = tx[tx.flow == "collection"].groupby(["customer_id", "counterparty_id"]).amount.sum()
    top = col.groupby(level=0).max() / col.groupby(level=0).sum()
    n_pay = col.groupby(level=0).size()
    held = x["products"].groupby("customer_id").product_code.nunique()
    cu = x["customers"]
    return dict(
        monthly_log_inflow_change_sd_median=round(float(spread.groupby(m.customer_id).std().median()), 3),
        missing_customer_months=int((x["coverage"].status != "received").sum()),
        payers_per_customer_quartiles=[int(v) for v in n_pay.quantile([0.25, 0.5, 0.75])],
        top_payer_share_quartiles=[round(float(v), 3) for v in top.quantile([0.25, 0.5, 0.75])],
        products_per_customer={str(k): int(v) for k, v in held.value_counts().sort_index().items()},
        sectors={k: int(v) for k, v in cu.sector.value_counts().items()},
        sizes={k: int(v) for k, v in cu.size_band.value_counts().items()},
        min_sector_by_size_cell=int(cu.groupby(["sector", "size_band"]).size().reindex(
            pd.MultiIndex.from_product([cu.sector.unique(), cu.size_band.unique()]), fill_value=0).min()),
        within_customer_cv_of_amount_per_item_median=round(float((x["monthly"].inflow_amount / x["monthly"].inflow_count.replace(0, np.nan))
                                                                 .groupby(x["monthly"].customer_id).agg(lambda v: v.std() / v.mean()).median()), 3))


def coverage_table(x: dict) -> dict:
    t = x["truth"]
    return dict(roles={k: int(v) for k, v in t.role.value_counts().items()},
                scenarios={k: int(v) for k, v in t.scenario_id.value_counts().sort_index().items()},
                with_a_second_pattern=int((t.scenario_secondary != "").sum()))


# ===================================================================================== shortcut tests
def _auc(X, y, seed=0) -> float:
    cv = StratifiedKFold(5, shuffle=True, random_state=seed)
    model = X[0] if isinstance(X, tuple) else LogisticRegression(max_iter=1000, C=0.5)
    data = X[1] if isinstance(X, tuple) else X
    p = cross_val_predict(model, data, y, cv=cv, method="predict_proba")[:, 1]
    return round(float(roc_auc_score(y, p)), 3)


def shortcuts(parts: list[dict]) -> dict:
    """Pooled over datasets (decline against healthy only). AUC near 0.5 means the information does not give the answer away."""
    frames, texts, ys, dom, kinds = [], [], [], [], []
    rng = np.random.default_rng(0)
    for k, x in enumerate(parts):
        t = x["truth"].set_index("customer_id")
        ids = t.index[t.role.isin(["decline", "healthy"])]
        cu = x["customers"].set_index("customer_id").loc[ids]
        start = x["monthly"].month.min()
        held = x["products"][x["products"].open_date < start]
        prods = pd.crosstab(held.customer_id, held.product_code).reindex(ids, fill_value=0)
        f = pd.get_dummies(cu[["sector", "size_band", "service_model"]].astype(str))
        f["emp"] = np.log1p(cu.employees_count.astype(float))
        f["banks"] = cu.other_banks_count.astype(float)
        f["group"] = cu.stc_group_customer.astype(int)
        f["tenure"] = (start - cu.onboard_date).dt.days / 365.0
        frames.append(f.join(prods.add_prefix("prod_")))
        # cut every customer's notes at its onset; healthy customers get a pseudo-onset drawn from the decliners' onsets
        onsets = t.loc[ids, "onset_at"].where(t.loc[ids, "role"] == "decline")
        pool = onsets.dropna().to_numpy()
        onsets.loc[onsets.isna()] = rng.choice(pool, size=int(onsets.isna().sum()))
        ev = x["events"][x["events"].customer_id.isin(ids)]
        ev_pre = ev[ev.event_date < ev.customer_id.map(onsets)]
        texts += list(ev_pre.groupby("customer_id").text_ar.apply(" ".join).reindex(ids, fill_value="").to_numpy())
        nk = x["note_kinds"][x["note_kinds"].customer_id.isin(ids)]
        nk = nk[nk.available_at < nk.customer_id.map(onsets)]
        kinds.append(nk.assign(customer_id=f"{k}:" + nk.customer_id, role=nk.customer_id.map(t.role)))
        ys += list((t.loc[ids, "role"] == "decline").astype(int))
        e = ev[ev.customer_id.isin(ids)]
        dom.append(e.assign(decline=e.customer_id.map(t.role) == "decline"))
    X = pd.concat(frames).fillna(0.0).astype(float)
    X = (X - X.mean()) / X.std().replace(0, 1)
    y = np.array(ys)
    text_model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=5), LogisticRegression(max_iter=1000))
    e = pd.concat(dom)
    nk = pd.concat(kinds)
    n_role = dict(decline=int(np.sum(ys)), healthy=int(len(ys) - np.sum(ys)))
    per_kind = {kind: {r: round(g[g.role == r].customer_id.nunique() / n_role[r], 3) for r in n_role}
                for kind, g in nk.groupby("kind")}
    exclusive = sorted(k_ for k_, v in per_kind.items() if min(v.values()) == 0)
    day = e.event_date.dt.day
    month_end_share = e.groupby("decline").apply(lambda g: float((g.event_date.dt.day > 25).mean()), include_groups=False)
    return dict(n_decline=int(y.sum()), n_healthy=int((1 - y).sum()),
                static_attributes_auc=_auc(X.to_numpy(), y), static_limit=0.60,
                note_text_only_auc_before_onset=_auc((text_model, np.array(texts, dtype=object)), y),
                note_kinds_found_in_one_role_only=exclusive,
                share_with_a_note_before_onset_by_kind_decline_vs_healthy={k_: [v["decline"], v["healthy"]] for k_, v in per_kind.items()},
                share_of_notes_after_day_25={str(k): round(v, 3) for k, v in month_end_share.items()},
                median_note_day_of_month={str(k): float(v) for k, v in day.groupby(e.decline).median().items()})


# ===================================================================================== regimes and early observability
def observed_move(x: dict, cid_onsets: pd.Series, months_before: int = 6, after: bool = False) -> pd.Series:
    """Oracle over the PUBLIC monthly data: did any relevant field move (15% fall or doubling, two months running, against the
    customer's own months onset-12..onset-7) in months that were available BEFORE the onset day? A chance move counts too,
    which is why the same rate on healthy customers (at pseudo-onsets) is reported beside it."""
    m = x["monthly"].merge(x["coverage"][["customer_id", "month", "status"]], on=["customer_id", "month"])
    m = m[m.status == "received"]
    cols = [(c, s) for c, s in MOVE_FIELDS if c in m.columns]
    out = {}
    groups = dict(tuple(m.groupby("customer_id")))
    for cid, onset in cid_onsets.items():
        g = groups[cid].set_index("month").sort_index()
        om = onset.to_period("M").to_timestamp()
        base = g[(g.index >= om - pd.DateOffset(months=12)) & (g.index <= om - pd.DateOffset(months=7))]
        if after:                                                                              # sanity check: onset .. onset+3
            win = g[(g.index >= om) & (g.index <= om + pd.DateOffset(months=3))]
        else:
            win = g[(g.index >= om - pd.DateOffset(months=months_before)) & (g.index < om)]   # months complete before onset
        hit = False
        for c, s in cols:
            b = base[c].median()
            if s < 0 and b > 0:
                h = win[c] <= 0.85 * b
            elif s > 0 and b == b:
                h = win[c] >= 2 * max(b, 1.0)
            else:
                continue
            if (h & h.shift(1, fill_value=False)).any():
                hit = True
                break
        out[cid] = hit
    return pd.Series(out, dtype=bool)


def payer_loss(x: dict, cid_onsets: pd.Series, min_value_share: float = 0.05) -> pd.Series:
    """Event-level oracle: do payers who paid in at least 4 of the 6 months before the window, and then paid nothing in the
    last 2 complete months before onset, account for at least `min_value_share` of the earlier collections? Ordinary payer
    churn produces the same pattern in healthy customers."""
    tx = x["tx"][x["tx"].flow == "collection"]
    tx = tx.assign(m=tx.date.dt.to_period("M").dt.to_timestamp())
    by = tx.groupby(["customer_id", "counterparty_id", "m"]).amount.sum()
    ids = set(by.index.get_level_values(0))
    out = {}
    for cid, onset in cid_onsets.items():
        if cid not in ids:
            out[cid] = False
            continue
        om = onset.to_period("M").to_timestamp()
        s = by.loc[cid]
        w = s.unstack("m", fill_value=0.0)
        base = w.reindex(columns=pd.date_range(om - pd.DateOffset(months=8), om - pd.DateOffset(months=3), freq="MS"), fill_value=0.0)
        last = w.reindex(columns=pd.date_range(om - pd.DateOffset(months=2), om - pd.DateOffset(months=1), freq="MS"), fill_value=0.0)
        regular = (base > 0).sum(axis=1) >= 4
        stopped = regular & (last.sum(axis=1) == 0)
        total = base.to_numpy().sum()
        out[cid] = bool(total > 0 and base[stopped].to_numpy().sum() / total >= min_value_share)
    return pd.Series(out, dtype=bool)


def regime_report(x: dict, seed: int = 0) -> dict:
    t = x["truth"]
    d = t[(t.role == "decline")]
    spec = V3.REGIMES[x["meta"]["regime"]]
    rng = np.random.default_rng(seed)
    h = t[t.role == "healthy"]
    pseudo = pd.Series(rng.choice(d.onset_at.to_numpy(), size=len(h)), index=h.customer_id.to_numpy())
    obs_d = observed_move(x, d.set_index("customer_id").onset_at)
    obs_h = observed_move(x, pseudo)
    post_d = observed_move(x, d.set_index("customer_id").onset_at, after=True)
    post_h = observed_move(x, pseudo, after=True)
    pl_d, pl_h = payer_loss(x, d.set_index("customer_id").onset_at), payer_loss(x, pseudo)
    coll = d.scenario_id.isin([k for k, v in V3.DECLINE.items() if "collections" in v[2]])
    gradual = d[~d.scenario_id.isin([k for k, v in V3.DECLINE.items() if v[3]])]
    return dict(regime=x["meta"]["regime"], decline_n=int(len(d)),
                latent_no_precursor_share=round(float((~d.has_footprint).mean()), 3),
                latent_no_precursor_share_excluding_abrupt=round(float((~gradual.has_footprint).mean()), 3),
                target_excluding_abrupt=spec["p_none"],
                precursor_lead_days_median=float(d[d.has_footprint].lead_days_planned.median()) if d.has_footprint.any() else None,
                decliners_with_precursor_at_least_60_days=round(float((d.lead_days_planned >= 60).mean()), 3),
                decliners_with_precursor_at_least_90_days=round(float((d.lead_days_planned >= 90).mean()), 3),
                observed_move_before_onset_decline=round(float(obs_d.mean()), 3),
                observed_move_before_onset_healthy=round(float(obs_h.mean()), 3),
                observed_move_after_onset_decline=round(float(post_d.mean()), 3),
                observed_move_after_onset_healthy=round(float(post_h.mean()), 3),
                event_payer_loss_decline=round(float(pl_d.mean()), 3),
                event_payer_loss_decline_collection_pathways=round(float(pl_d.reindex(d[coll].customer_id).mean()), 3),
                event_payer_loss_healthy=round(float(pl_h.mean()), 3))


def report(names: list[str]) -> str:
    parts = {n: load(n) for n in names}
    cons = {n: consistency(x) for n, x in parts.items()}
    dist = {n: distributions(x) for n, x in parts.items()}
    cov = {n: coverage_table(x) for n, x in parts.items()}
    reg = {n: regime_report(x) for n, x in parts.items()}
    short = {r: shortcuts([x for x in parts.values() if x["meta"]["regime"] == r])
             for r in sorted({x["meta"]["regime"] for x in parts.values()})}
    res = dict(label=config.SYNTHETIC_LABEL, datasets=names, consistency=cons, distributions=dist, scenario_coverage=cov, regimes=reg, shortcuts=short)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dq_v3.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")

    def table(d: dict) -> str:
        keys = list(next(iter(d.values())))
        head = "| Measure | " + " | ".join(d) + " |\n|---|" + "---|" * len(d)
        return head + "\n" + "\n".join(f"| {k} | " + " | ".join(json.dumps(d[n][k], ensure_ascii=False) for n in d) + " |" for k in keys)

    flat_cov = {n: {k: v for k, v in c.items() if k != "scenarios"} for n, c in cov.items()}
    md = [f"# Data-quality report, generator v3 ({config.SYNTHETIC_LABEL})", "", f"Datasets: {', '.join(names)}.",
          "Produced by `python -m eval.dq_v3`. No detection-engine output is used.", "",
          "## Consistency and chronology", table(cons), "", "## Distributions and diversity", table(dist), "",
          "## Scenario coverage", table(flat_cov), "", "Scenario counts (first dataset): `" + json.dumps(next(iter(cov.values()))["scenarios"]) + "`", "",
          "## Lead-time regimes, measured", table(reg), "", "## Shortcut tests (decline against healthy, pooled by regime)", table(short), ""]
    return "\n".join(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    md = report(sys.argv[1:])
    (OUT / "DQ_Report_v3.md").write_text(md + "\n", encoding="utf-8")
    print(md)

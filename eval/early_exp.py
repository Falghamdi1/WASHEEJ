"""Early-detection experiments (v3): candidate signals scored with the preregistered harness. SYNTHETIC DATA ONLY.

  python -m eval.early_exp c1 --datasets team_v2s_dev1 team_v2s_dev2 --groups v2s --tag c1_dev

A candidate here is a SET OF EXTRA FLAGS (customer, data month) computed from the public monthly table only, added to the
frozen WASHEEJ warning-tier flags. The original flags are never changed. If a candidate passes the protocol (00_Protocol.md
section 5) on validation it is wired into the engine behind a flag in a later step; failing candidates stay here.
Truth is joined only by eval.early_eval, after prediction.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from eval import early_eval as E
from washeej import config

FAMILIES = ("headcount", "transfers", "balance", "failed_txn")


def _base(s: pd.Series) -> pd.Series:
    """Customer's own usual level: median of months t-8..t-3 (the product's level6 window), data before t only."""
    return s.shift(3).rolling(6, min_periods=4).median()


def _two(x: pd.Series) -> pd.Series:
    return (x & x.shift(1, fill_value=False)).astype(bool)


def family_flags(m: pd.DataFrame, p: dict) -> pd.DataFrame:
    """Per customer-month: which specific families have moved two months running (all data up to that month)."""
    out = []
    for cid, g in m.sort_values("month").groupby("customer_id", sort=False):
        g = g.set_index("month")
        inflow_b = _base(g.inflow_amount)
        hc, hb = g.payroll_employees, _base(g.payroll_employees)
        f_hc = (hb > 0) & (hc <= (1 - p["hc_drop"]) * hb) & ((hb - hc) >= p["hc_min"])
        tr, tb = g.own_transfer_out_other_banks, _base(g.own_transfer_out_other_banks)
        f_tr = (tr >= p["tr_mult"] * np.maximum(tb, 1.0)) & ((tr - tb) >= p["tr_share"] * inflow_b)
        bl, bb = g.avg_balance, _base(g.avg_balance)
        f_bal = (bb > 0) & (bl <= (1 - p["bal_drop"]) * bb)
        ft, fb = g.failed_txn_count, _base(g.failed_txn_count)
        f_ft = (ft >= np.maximum(p["ft_mult"] * np.maximum(fb, 0.5), p["ft_min"]))
        d = pd.DataFrame(dict(headcount=_two(f_hc.fillna(False)), transfers=_two(f_tr.fillna(False)),
                              balance=_two(f_bal.fillna(False)), failed_txn=_two(f_ft.fillna(False))), index=g.index)
        d["customer_id"] = cid
        out.append(d.reset_index())
    return pd.concat(out, ignore_index=True)


def combo_fires(fam: pd.DataFrame, p: dict) -> pd.DataFrame:
    """A flag when at least `k` distinct families (from `use`) were active within the last 3 data months."""
    rows = []
    use = list(p["use"])
    for cid, g in fam.sort_values("month").groupby("customer_id", sort=False):
        g = g.set_index("month")[use]
        recent = g.rolling(3, min_periods=1).max().astype(bool)          # a family active at any month of the window
        k = recent.sum(axis=1)
        hit = k >= p["k"]
        last = None
        for mo in g.index[hit.values]:
            if last is not None and mo < last + pd.DateOffset(months=3):          # same 3-month suppression as the product
                continue
            last = mo
            rows.append((cid, mo))
    return pd.DataFrame(rows, columns=["customer_id", "month"])


DEFAULT = dict(hc_drop=0.10, hc_min=2, tr_mult=2.0, tr_share=0.03, bal_drop=0.15, ft_mult=2.5, ft_min=3.0,
               use=("headcount", "transfers", "balance", "failed_txn"), k=2)


def _masked(n: str) -> pd.DataFrame:
    """Months the bank did not receive are NaN, never zero (as the product does)."""
    pub = config.SYNTH / n / "public"
    m = pd.read_parquet(pub / "monthly.parquet")
    cov = pd.read_parquet(pub / "data_coverage.parquet")[["customer_id", "month", "status"]]
    m = m.merge(cov, on=["customer_id", "month"], how="left")
    cols = [c for c in m.columns if c not in ("customer_id", "month", "status", "data_origin")]
    m.loc[m.status.ne("received"), cols] = np.nan
    return m.drop(columns="status")


def _costcut_months() -> dict:
    from washeej.sim import team_generator_v2 as G
    return {t for _, t in G.TXT["costcut"]}


def apply_notes(fires: pd.DataFrame, events: pd.DataFrame, months: int = 4) -> pd.DataFrame:
    """A recorded staff-cut note ('cutting staff, no change of bank') within `months` before the flag explains a headcount
    move (the same logic as the product's renewal notes). Customer IDs are raw (one dataset)."""
    cc = events[events.text_ar.isin(_costcut_months())]
    if fires.empty or cc.empty:
        return fires
    keep = []
    for r in fires.itertuples():
        d = cc[cc.customer_id == r.customer_id].event_date
        keep.append(not ((d <= r.month + pd.offsets.MonthEnd(0)) & (d >= r.month - pd.DateOffset(months=months))).any())
    return fires[keep]


def candidate_fires(datasets: list[str], p: dict) -> pd.DataFrame:
    parts = []
    for n in datasets:
        fires = combo_fires(family_flags(_masked(n), p), p)
        if p.get("costcut_note"):
            ev = pd.read_parquet(config.SYNTH / n / "public" / "events.parquet", columns=["customer_id", "event_date", "text_ar"])
            fires = apply_notes(fires, ev)
        parts.append(E.prefix(fires, n))
    return pd.concat(parts, ignore_index=True)


def score(datasets: list[str], groups: str, extra: pd.DataFrame | None, tag: str | None = None, workers: int = 3) -> dict:
    """Original warning-tier flags, optionally plus extra flags, under the v3 harness. Returns the summary dict."""
    roles = E.GROUPS[groups]
    todo = [n for n in datasets if not E.cache_ready(n)]
    if len(todo) > 1 and workers > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=min(workers, len(todo))) as ex:
            list(ex.map(E.load_scored, todo))
    truth, ev, base = [], [], []
    for n in datasets:
        t, _, _, e = E._public(n)
        truth.append(E.prefix(t, n)); ev.append(E.prefix(e, n))
        fl = E.load_scored(n)["flags"]["WASHEEJ warning"]
        base.append(E.prefix(fl, n)[["customer_id", "month"]])
    truth, ev, base = (pd.concat(x, ignore_index=True) for x in (truth, ev, base))
    fires = base if extra is None else pd.concat([base, extra[["customer_id", "month"]]], ignore_index=True).drop_duplicates()
    o = E.customer_outcomes(fires, truth, roles, ev)
    pm = E.primary_metrics(o)
    hl = o[o.role == "healthy"]
    cm = hl.shape[0] * 24
    return dict(tag=tag, primary=pm, healthy_fp=E._ci(int(hl.any_flag.sum()), len(hl)), outcomes=o,
                extra_alerts_on_healthy=0 if extra is None else int(extra.customer_id.isin(set(hl.customer_id)).sum()),
                timing=E.timing_summary(o), customer_months_healthy=cm)


def line(name: str, r: dict) -> str:
    p, f = r["primary"], r["healthy_fp"]
    pct = lambda x: f"{100 * x['rate']:.1f}%"
    return (f"{name:34s} early30 {pct(p['recall_early30'])}  early60 {pct(p['recall_early60'])} [{100*p['recall_early60']['ci95'][0]:.1f}-{100*p['recall_early60']['ci95'][1]:.1f}]  "
            f"early90 {pct(p['recall_early90'])}  w90 {pct(p['recall_w90'])}  prec {pct(p['precision'])} (no S09 {pct(p['precision_without_S09'])})  "
            f"healthyFP {pct(f)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["c1"])
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--groups", default="v2s")
    ap.add_argument("--params", default=None, help="JSON overrides of DEFAULT")
    a = ap.parse_args()
    p = DEFAULT | (json.loads(a.params) if a.params else {})
    base = score(a.datasets, a.groups, None)
    cand = score(a.datasets, a.groups, candidate_fires(a.datasets, p))
    print(line("original", base)); print(line("original + C1", cand))


# ===================================================================================== C2: service signal plus a complaint note
def c2_fires(datasets: list[str], p: dict) -> pd.DataFrame:
    """Failed transactions at least `ft_mult` x the customer's usual level (and at least `ft_min`) two months running, together
    with at least one complaint or outage interaction in the three months up to the flag."""
    parts = []
    for n in datasets:
        fam = family_flags(_masked(n), p)[["customer_id", "month", "failed_txn"]]
        ev = pd.read_parquet(config.SYNTH / n / "public" / "events.parquet", columns=["customer_id", "event_date", "event_type"])
        ev = ev[ev.event_type.isin(["complaint", "service_outage"])]
        rows = []
        by = ev.groupby("customer_id").event_date.apply(list).to_dict()
        for cid, g in fam.sort_values("month").groupby("customer_id", sort=False):
            last = None
            for mo in g.month[g.failed_txn.values]:
                d = by.get(cid, [])
                if not any(mo - pd.DateOffset(months=2) <= x < mo + pd.DateOffset(months=1) for x in d):
                    continue
                if last is not None and mo < last + pd.DateOffset(months=3):
                    continue
                last = mo
                rows.append((cid, mo))
        parts.append(E.prefix(pd.DataFrame(rows, columns=["customer_id", "month"]), n))
    return pd.concat(parts, ignore_index=True)

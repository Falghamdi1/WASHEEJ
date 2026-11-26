"""How do HEALTHY customers behave in generator v3, in the older generator, and in the public Berka panel? SYNTHETIC and
public data only. No detection engine is used.

  python -m eval.realism_v3 team_v4_central_dev1 [more v3 datasets] [--tag NAME]

All sources are cut to a 24-month window per customer, so longer histories do not look worse by exposure alone. A "move"
is measured against the customer's own median of months t-8..t-3. Berka is a Czech retail panel from the 1990s: it gives a
loose band for balance and transfer behaviour, not a corporate banking truth.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from washeej import config

WINDOW = 24
OLD = ("team_v2x_dev1", "team_v2x_dev2", "team_v2s_dev1", "team_v2s_dev2")
OLD_HEALTHY = ["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 17)]
BERKA = config.ROOT / "data" / "external" / "berka_pkdd99" / "processed" / "berka_account_month_panel.csv"


def patterns(m: pd.DataFrame) -> dict:
    """m: customer_id, month, inflow, balance, own (transfers out to other banks); optional headcount, cards, logins, failed,
    loan. One row per customer and month, already cut to the window."""
    m = m.sort_values(["customer_id", "month"]).reset_index(drop=True)
    g = m.groupby("customer_id")
    n = m.customer_id.nunique()

    def base(col):
        return g[col].transform(lambda s: s.shift(3).rolling(6, min_periods=6).median())

    def two(x):
        return x & x.groupby(m.customer_id).shift(1, fill_value=False)

    def ever(x):
        return round(m[x].customer_id.nunique() / n, 3)

    bi, bo, bb = base("inflow"), base("own"), base("balance")
    surge = (m.own >= 3 * bo.clip(lower=1)) & (m.own >= 0.10 * bi) & bi.notna() & bo.notna()
    low_in = (m.inflow < 0.85 * bi) & bi.notna()
    out = dict(customers=int(n),
               own_transfer_surge_ever=ever(surge), own_transfer_surge_two_months=ever(two(surge)),
               own_transfers_share_of_money_in_median=round(float((g.own.sum() / g.inflow.sum().replace(0, np.nan)).median()), 3),
               balance_25pct_below_two_months=ever(two((m.balance <= 0.75 * bb) & bb.notna())),
               money_in_months_15pct_below=round(float(low_in[bi.notna()].mean()), 3),
               money_in_15pct_below_two_months=ever(two(low_in)))
    if "headcount" in m:
        b = base("headcount")
        out["payroll_headcount_down_two_months"] = ever(two((b > 0) & (m.headcount <= 0.85 * b) & (b - m.headcount >= 2)))
        b = base("cards")
        out["card_sales_15pct_below_two_months"] = ever(two((b > 0) & (m.cards <= 0.85 * b)))
        b = base("logins")
        out["logins_25pct_below_two_months"] = ever(two((b > 0) & (m.logins <= 0.75 * b)))
        b = base("failed")
        out["failed_transactions_high_two_months"] = ever(two(b.notna() & (m.failed >= np.maximum(3.0, 2.5 * b.clip(lower=0.5)))))
        b = base("loan")
        out["financing_15pct_below_two_months"] = ever(two((b > 0) & (m.loan <= 0.85 * b)))
    return out


def team_frame(name: str, healthy_ids: set) -> pd.DataFrame:
    d = config.SYNTH / name / "public"
    m = pd.read_parquet(d / "monthly.parquet")
    m = m[m.customer_id.isin(healthy_ids)]
    cov = pd.read_parquet(d / "data_coverage.parquet")[["customer_id", "month", "status"]]
    m = m.merge(cov, on=["customer_id", "month"], how="left")
    months = sorted(m.month.unique())
    start = 12 if len(months) >= 12 + WINDOW else 0                  # the same 24 months for every customer of a dataset
    m = m[m.month.isin(months[start:start + WINDOW])]
    out = pd.DataFrame(dict(customer_id=name + ":" + m.customer_id.astype(str), month=m.month, inflow=m.inflow_amount,
                            balance=m.avg_balance, own=m.own_transfer_out_other_banks, headcount=m.payroll_employees,
                            cards=m.pos_volume + m.ecom_volume, logins=m.digital_logins, failed=m.failed_txn_count,
                            loan=m.loan_outstanding)).astype({c: float for c in
                                                             ("inflow", "balance", "own", "headcount", "cards", "logins", "failed", "loan")})
    missing = (m.status.to_numpy() != "received")
    out.loc[missing, [c for c in out.columns if c not in ("customer_id", "month")]] = np.nan
    return out


def v3_healthy(name: str) -> set:
    t = pd.read_parquet(config.SYNTH / name / "hidden" / "v3_truth_hidden.parquet")
    return set(t[t.role == "healthy"].customer_id)


def old_healthy(name: str) -> set:
    t = pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet")
    return set(t[t.scenario_id.isin(OLD_HEALTHY)].customer_id)


def berka_frame() -> pd.DataFrame:
    p = pd.read_csv(BERKA)
    p = p[p.groupby("account_id").month.transform("size") >= WINDOW]
    p = p.sort_values(["account_id", "month"]).groupby("account_id").tail(WINDOW)
    return pd.DataFrame(dict(customer_id=p.account_id.astype(str), month=p.month, inflow=p.inflow, balance=p.end_balance.clip(lower=0),
                             own=p.out_other_bank))


def report(names: list[str]) -> dict:
    v3 = pd.concat([team_frame(n, v3_healthy(n)) for n in names], ignore_index=True)
    old = pd.concat([team_frame(n, old_healthy(n)) for n in OLD], ignore_index=True)
    return dict(label=config.SYNTHETIC_LABEL, window_months=WINDOW, v3_datasets=names,
                v3=patterns(v3), older_generator=patterns(old), berka_public=patterns(berka_frame()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("datasets", nargs="+")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    res = report(a.datasets)
    if a.tag:
        out = config.RESULTS / "data_intelligence"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"realism_{a.tag}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    keys = list(res["v3"])
    print("| Healthy customers, 24-month window | v3 | older generator | Berka (public) |\n|---|---:|---:|---:|")
    for k in keys:
        print(f"| {k.replace('_', ' ')} | {res['v3'][k]} | {res['older_generator'].get(k, '-')} | {res['berka_public'].get(k, '-')} |")

"""Program Phase 7 harness (protocol: deliverables/data_intelligence/20_Phase7_Protocol.md). SYNTHETIC DATA ONLY.

Building blocks only; no candidate is fitted or scored here until the protocol is approved.
  first_release(src, dst)   a copy of a dataset whose monthly table holds each month as FIRST released (protocol section 2)
  e1_frame(...)             early-warning rows and targets per horizon (section 3); decliners censored at onset
  hazard_to_horizon(p, h)   1 - (1 - p) ** (h / 30): one-month hazard to an h-day probability, covariates held constant
  matched_threshold(...)    lowest threshold keeping the stress-set false-positive rate within S0 + 0.5 points (section 5)
  engine_results(names)     today's engine through eval/early_eval (the reference S0)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from eval import early_eval as E
from simgen.generator_v4 import BUSINESS_IN, BUSINESS_OUT
from washeej import config

FP_BUDGET = 0.005
ASSESS_DAY = {"a": 1, "c": 1, "d": 1, "e": 1, "b": 6}  # day of the next month on which month m is assessed (bank B: batch due on the 5th)
HIDDEN_FIELDS = {"role", "scenario_id", "onset_at", "has_footprint", "lead_days_planned", "driver_at", "footprint_start_at",
                 "outcome_at", "outcome_confirmed_at", "recovery_at", "severity", "regime", "variant", "scenario_secondary", "first_observable_at"}
TRUTH_FILES = ("truth_hidden.parquet", "v3_truth_hidden.parquet")
VALUE_COLS = ["avg_balance", "eom_balance", "inflow_count", "inflow_amount", "outflow_count", "outflow_amount", "own_transfer_out_other_banks",
              "payroll_employees", "payroll_amount", "pos_volume", "ecom_volume", "active_pos_terminals", "loan_outstanding", "utilization",
              "dpd_days", "digital_logins", "active_users", "failed_txn_count", "bank_revenue"]


def assessment_date(month: pd.Series, bank: str) -> pd.Series:
    return month + pd.offsets.MonthBegin(1) + pd.Timedelta(days=ASSESS_DAY[bank] - 1)


def first_release(src: Path, dst: Path) -> Path:
    """Copy `src` to `dst`, recomputing every transaction-, payroll- and balance-derived monthly column from rows available
    BEFORE the month's assessment date. A month with nothing available is marked missing (zero values, as the team schema
    does), never read as zero activity in a received month. Hidden truth is copied for evaluation only."""
    src, dst = Path(src), Path(dst)
    prof = json.loads((src / "meta" / "bank_profile.json").read_text(encoding="utf-8"))
    bank = prof["bank"]
    for sub in ("public", "meta"):
        shutil.copytree(src / sub, dst / sub, dirs_exist_ok=True)
    (dst / "hidden").mkdir(parents=True, exist_ok=True)
    for f in TRUTH_FILES:
        shutil.copy2(src / "hidden" / f, dst / "hidden" / f)
    mo = pd.read_parquet(src / "public" / "monthly.parquet")
    cov = pd.read_parquet(src / "public" / "data_coverage.parquet")
    key = ["customer_id", "month"]
    A = assessment_date(mo.month, bank)
    if bank == "b":
        mf = pd.read_parquet(src / "events" / "monthly_flows.parquet")
        got = mf.groupby(key).available_at.max().rename("avail").reset_index()
        m2 = mo.merge(got, on=key, how="left")
        on_time = m2.avail < assessment_date(m2.month, bank)
        available = pd.Series(on_time.to_numpy(), index=pd.MultiIndex.from_frame(mo[key]))
    else:
        tx = pd.read_parquet(src / "events" / "transactions.parquet", columns=["customer_id", "date", "flow", "count", "amount", "available_at"])
        tx["month"] = tx.date.dt.to_period("M").dt.to_timestamp()
        tx = tx[tx.available_at < assessment_date(tx.month, bank)]
        g = lambda flows, col="amount": tx[tx.flow.isin(flows)].groupby(key)[col].sum()
        idx = pd.MultiIndex.from_frame(mo[key])
        new = {"inflow_amount": g(BUSINESS_IN), "inflow_count": g(BUSINESS_IN, "count"), "outflow_amount": g(BUSINESS_OUT),
               "outflow_count": g(BUSINESS_OUT, "count"), "own_transfer_out_other_banks": g(("own_out",)), "payroll_amount": g(("payroll",)),
               "payroll_employees": g(("payroll",), "count"), "pos_volume": g(("pos",)), "ecom_volume": g(("ecom",))}
        bal = pd.read_parquet(src / "events" / "balances.parquet", columns=["customer_id", "date", "eod_balance", "available_at"])
        bal["month"] = bal.date.dt.to_period("M").dt.to_timestamp()
        bal = bal[bal.available_at < assessment_date(bal.month, bank)].sort_values("date")
        bg = bal.groupby(key).eod_balance
        new |= {"avg_balance": bg.mean(), "eom_balance": bg.last()}
        mo = mo.set_index(key)
        for c, s in new.items():
            mo[c] = np.round(s.reindex(idx).fillna(0).clip(lower=0).to_numpy()).astype("int64")
        mo["bank_revenue"] = np.round(mo.inflow_amount * 0.004 + mo.loan_outstanding * 0.006 / 12).astype("int64")
        mo = mo.reset_index()
        available = tx.groupby(key).size().reindex(idx).fillna(0) > 0
    cov = cov.set_index(key)
    lost = cov.status.eq("received") & ~available.reindex(cov.index).fillna(False).to_numpy()
    cov.loc[lost, "status"] = "missing"
    mo = mo.set_index(key)
    mo.loc[cov.index[cov.status != "received"], [c for c in VALUE_COLS if c in mo.columns]] = 0
    mo.reset_index().to_parquet(dst / "public" / "monthly.parquet", index=False)
    cov.reset_index().to_parquet(dst / "public" / "data_coverage.parquet", index=False)
    (dst / "meta" / "first_release.json").write_text(json.dumps(dict(source=src.name, bank=bank, assess_day=ASSESS_DAY[bank],
                                                                     months_made_missing=int(lost.sum()))), encoding="utf-8")
    return dst


def e1_frame(rows: pd.DataFrame, truth: pd.DataFrame, horizons=(30, 60, 90)) -> pd.DataFrame:
    """rows: customer_id, t (assessment date). Keeps rows before onset only (decliners and distress censored at onset);
    target_h = onset in (t, t + h]. Targets use onset_at only."""
    t = truth.set_index("customer_id")
    onset = rows.customer_id.map(t.onset_at.where(t.role.isin(["decline", "distress"])))
    keep = onset.isna() | (rows.t < onset)
    out = rows[keep].copy()
    on = onset[keep]
    for h in horizons:
        out[f"y{h}"] = ((on > out.t) & (on <= out.t + pd.Timedelta(days=h))).fillna(False).astype(int)
    out["role"] = out.customer_id.map(t.role)
    return out


def hazard_to_horizon(p, h: int):
    return 1 - (1 - np.asarray(p, dtype=float)) ** (h / 30)


def matched_threshold(score: pd.Series, s0_flag: pd.Series, budget: float = FP_BUDGET) -> float:
    """score, s0_flag: one value per STRESS-SET customer (max score over the data window; S0 warned at any time).
    Lowest threshold at which the share warned by (S0 or score >= thr) stays within S0's share + budget."""
    s0 = s0_flag.reindex(score.index).fillna(False).astype(bool)
    limit = s0.mean() + budget
    best = np.inf
    for thr in np.sort(score.unique())[::-1]:
        if (s0 | (score >= thr)).mean() <= limit + 1e-12:
            best = float(thr)
        else:
            break
    return best


def engine_results(names: list[str], onset: str = "primary") -> dict:
    return E.evaluate(names, "v4", workers=1, onset=onset)

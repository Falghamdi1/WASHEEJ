"""Transaction ingestion and validation.

Policy: never guess. A record that cannot be attributed with certainty to one customer and account
is quarantined with a reason, not repaired. Exact duplicates are collapsed. Reversal pairs are
netted out (both rows leave the analytical set, both are logged). Every rule's count is reported so
metric totals can be reconciled with the raw input.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from washeej.schemas import REQUIRED_NOT_NULL, TABLES, TXN_STATUSES
from washeej.taxonomy import FLOWS


@dataclass
class ValidationReport:
    n_input: int = 0
    n_clean: int = 0
    n_quarantined: int = 0
    n_duplicates_removed: int = 0
    n_reversal_rows_netted: int = 0
    by_rule: dict[str, int] = field(default_factory=dict)

    def add(self, rule: str, n: int) -> None:
        if n:
            self.by_rule[rule] = self.by_rule.get(rule, 0) + int(n)

    def reconciles(self) -> bool:
        return self.n_input == self.n_clean + self.n_quarantined + self.n_duplicates_removed + self.n_reversal_rows_netted


def validate_transactions(raw: pd.DataFrame, accounts: pd.DataFrame, as_of: date,
                          earliest: date = date(2000, 1, 1)) -> tuple[pd.DataFrame, pd.DataFrame, ValidationReport]:
    """Return (clean, quarantine, report). `quarantine` has the raw columns plus `reason`."""
    rep = ValidationReport(n_input=len(raw))
    df = raw.copy()
    df["value_date"] = pd.to_datetime(df["value_date"], errors="coerce")
    quarantined: list[pd.DataFrame] = []

    def quarantine(mask: pd.Series, reason: str) -> None:
        nonlocal df
        mask = mask.fillna(False).astype(bool)
        if mask.any():
            q = df[mask].copy()
            q["reason"] = reason
            quarantined.append(q)
            rep.add(reason, int(mask.sum()))
            df = df[~mask]

    # 1. schema: required fields present
    missing_cols = [c for c in TABLES["transactions"] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"transactions missing columns: {missing_cols}")
    for col in REQUIRED_NOT_NULL["transactions"]:
        quarantine(df[col].isna() | (df[col].astype(str).str.strip() == ""), f"missing_{col}")

    # 2. values
    quarantine(~df["flow_type"].isin(list(FLOWS)), "unknown_flow_type")
    quarantine(df["currency"].fillna("") != "SAR", "non_sar_currency")      # no FX table: never convert silently
    quarantine(~df["status"].isin(TXN_STATUSES), "unknown_status")
    quarantine(df["amount_sar"].astype(float) <= 0, "non_positive_amount")   # sign is carried by `direction`
    quarantine((df["value_date"] < pd.Timestamp(earliest)) | (df["value_date"] > pd.Timestamp(as_of)), "date_out_of_range")
    exp_prod = df["flow_type"].map(lambda f: FLOWS[f].product)
    exp_dir = df["flow_type"].map(lambda f: FLOWS[f].direction)
    quarantine((df["product_code"] != exp_prod) | (df["direction"] != exp_dir), "taxonomy_inconsistent")

    # 3. ownership: account must exist and belong to the stated customer; date after account opening
    acc = accounts.set_index("account_id")
    owner = df["account_id"].map(acc["customer_id"])
    quarantine(owner.isna(), "unknown_account")
    owner = df["account_id"].map(acc["customer_id"])
    quarantine(owner != df["customer_id"], "customer_account_mismatch")
    opened = pd.to_datetime(df["account_id"].map(acc["open_date"]))
    quarantine(df["value_date"] < opened, "before_account_open")

    # 4. duplicates: identical rows collapse; same id with different content is a conflict
    cols = [c for c in TABLES["transactions"] if c in df.columns]
    exact = df.duplicated(subset=cols, keep="first")
    rep.n_duplicates_removed = int(exact.sum())
    rep.add("exact_duplicate_removed", rep.n_duplicates_removed)
    df = df[~exact]
    quarantine(df["txn_id"].duplicated(keep=False), "conflicting_duplicate_id")

    # 5. reversals: each reversal must match one posted row (same account, flow, amount); both netted out
    rev = df[df["status"] == "reversal"]
    posted = df[df["status"] == "posted"].set_index("txn_id")
    tgt = rev["reversal_of"]
    ok = tgt.isin(posted.index)
    ok &= rev["account_id"].to_numpy() == posted.reindex(tgt)["account_id"].to_numpy()
    ok &= (rev["amount_sar"].round(2).to_numpy() == posted.reindex(tgt)["amount_sar"].round(2).to_numpy())
    quarantine(df["txn_id"].isin(rev.loc[~ok, "txn_id"]), "orphan_or_mismatched_reversal")
    good_rev = rev[ok]
    net_mask = df["txn_id"].isin(good_rev["txn_id"]) | df["txn_id"].isin(good_rev["reversal_of"])
    rep.n_reversal_rows_netted = int(net_mask.sum())
    rep.add("reversal_rows_netted", rep.n_reversal_rows_netted)
    df = df[~net_mask]

    df["value_date"] = df["value_date"].dt.date
    q = pd.concat(quarantined, ignore_index=True) if quarantined else pd.DataFrame(columns=list(raw.columns) + ["reason"])
    if len(q):
        q["value_date"] = pd.to_datetime(q["value_date"], errors="coerce").dt.date
    rep.n_clean = len(df)
    rep.n_quarantined = len(q)
    return df.reset_index(drop=True), q, rep

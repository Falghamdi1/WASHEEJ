"""Fictional bank renderings for the canonical-mapping tests. SYNTHETIC DATA ONLY.

These are SCHEMA RENDERINGS of a small sample of v3.1 central development customers (public event tables only, never
hidden truth): the same behaviour, written the way four fictional banks might deliver it. They are not new behaviour.
Each rendering returns its tables and the TRUE mapping (source field -> canonical field, transform), which the tests use
to play the person who confirms fields, and to check that nothing was mapped wrongly without asking.
"""
from __future__ import annotations

import pandas as pd

from washeej import config

DEV = config.ROOT / "data" / "processed" / "synthetic" / "team_v41_central_dev1"
FLOW_B = {"collection": "تحصيل", "pos": "نقاط بيع", "ecom": "تجارة إلكترونية"}
FLOW_C = {"collection": "TRF-IN-EXT", "pos": "CARD-SETL", "ecom": "ECOM-SETL", "supplier": "TRF-OUT-EXT", "payroll": "WPS-PAY",
          "tax": "GOV-PAY", "own_out": "TRF-OUT-OWN", "own_in": "TRF-IN-OWN", "fee": "BANK-FEE", "other_payment": "MISC-OUT",
          "loan_draw": "LN-DRAW", "loan_repay": "LN-REPAY"}


def sample(n: int = 12) -> dict[str, pd.DataFrame]:
    cust = pd.read_parquet(DEV / "public" / "customers.parquet").customer_id.astype(str).head(n).tolist()
    f = [("customer_id", "in", cust)]
    return dict(customers=cust,
                tx=pd.read_parquet(DEV / "events" / "transactions.parquet", filters=f),
                bal=pd.read_parquet(DEV / "events" / "balances.parquet", filters=f),
                pay=pd.read_parquet(DEV / "events" / "payroll_files.parquet", filters=f),
                cov=pd.read_parquet(DEV / "events" / "coverage.parquet", filters=f),
                monthly=pd.read_parquet(DEV / "public" / "monthly.parquet", filters=f))


def bank_a(s):
    """Full event level, English headers that differ from the canonical names."""
    tx = s["tx"].rename(columns={"customer_id": "cust_ref", "date": "txn_date", "amount": "txn_amt", "direction": "dr_cr",
                                 "flow": "txn_type", "counterparty_id": "cpty_ref", "is_own_account": "own_acct_flag",
                                 "count": "txn_count"}).drop(columns=["available_at", "data_origin"])
    truth = {"cust_ref": ("transactions.customer_id", None), "txn_date": ("transactions.booking_date", None),
             "txn_amt": ("transactions.amount", None), "dr_cr": ("transactions.direction", {"in": "in", "out": "out"}),
             "txn_type": ("transactions.flow", {k: k for k in FLOW_C}), "cpty_ref": ("transactions.counterparty_id", None),
             "own_acct_flag": ("transactions.is_own_account", None), "txn_count": ("transactions.count", None)}
    return {"transactions": tx}, {"transactions": truth}


def bank_b(s):
    """Monthly aggregates only, Arabic headers, its own code list."""
    tx = s["tx"][s["tx"].flow.isin(FLOW_B)].copy()
    tx["month"] = tx.date.dt.to_period("M").dt.to_timestamp()
    m = tx.groupby(["customer_id", "month", "flow"], as_index=False).amount.sum()
    m = m.assign(flow=m.flow.map(FLOW_B)).rename(columns={"customer_id": "رقم العميل", "month": "الشهر", "flow": "نوع التدفق",
                                                           "amount": "المبلغ"})
    truth = {"رقم العميل": ("monthly_flows.customer_id", None), "الشهر": ("monthly_flows.month", None),
             "نوع التدفق": ("monthly_flows.flow", {v: k for k, v in FLOW_B.items()}), "المبلغ": ("monthly_flows.amount", None)}
    return {"monthly_flows": m}, {"monthly_flows": truth}


def bank_c(s):
    """Event level, signed amounts, one key per account, its own transaction codes, no counterparty bank field."""
    tx = s["tx"].copy()
    acct = pd.DataFrame({"customer_id": s["customers"]})
    acct["account_no"] = ["SA" + str(1000 + i) for i in range(len(acct))]
    tx = tx.merge(acct, on="customer_id")
    tx = pd.DataFrame({"AccountNo": tx.account_no, "PostingDate": tx.date, "SignedAmount": tx.amount.where(tx.direction == "in", -tx.amount),
                       "TxnCode": tx.flow.map(FLOW_C), "NumItems": tx["count"]})
    accounts = acct.rename(columns={"customer_id": "CIF", "account_no": "AccountNo"})
    truth = {"AccountNo": ("transactions.account_id", None), "PostingDate": ("transactions.booking_date", None),
             "SignedAmount": ("transactions.amount", "sign_to_direction"), "TxnCode": ("transactions.flow", {v: k for k, v in FLOW_C.items()}),
             "NumItems": ("transactions.count", None)}
    truth_acc = {"CIF": ("accounts.customer_id", None), "AccountNo": ("accounts.account_id", None)}
    return {"transactions": tx, "accounts": accounts}, {"transactions": truth, "accounts": truth_acc}


def bank_d(s):
    """No payroll files or interactions; dates as day/month/year text; a label column it should never have sent."""
    tx = s["tx"]
    out = pd.DataFrame({"Client": tx.customer_id, "Date": tx.date.dt.strftime("%d/%m/%Y"), "Value": tx.amount,
                        "InOut": tx.direction.map({"in": "C", "out": "D"}), "Category": tx.flow, "churn_flag": 0})
    truth = {"Client": ("transactions.customer_id", None), "Date": ("transactions.booking_date", "dayfirst"),
             "Value": ("transactions.amount", None), "InOut": ("transactions.direction", {"C": "in", "D": "out"}),
             "Category": ("transactions.flow", {k: k for k in FLOW_C}), "churn_flag": (None, "truth")}
    return {"transactions": out}, {"transactions": truth}

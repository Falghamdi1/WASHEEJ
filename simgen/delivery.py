"""Bank-format delivery files for generator v4 (C12). SYNTHETIC DATA ONLY; every bank is fictional.

Each fictional bank delivers its tables in its own schema: field names, codes, signs, date formats and keys. The answer key
(source field -> canonical field and transform) is written to hidden/, so mapping can be scored but never read by it.
About 0.5% of transaction rows are delivered twice (a common feed fault); their positions are recorded in hidden/.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

FLOW_B = {"collection": "تحصيل", "pos": "نقاط بيع", "ecom": "تجارة إلكترونية", "supplier": "موردون", "payroll": "رواتب",
          "tax": "ضرائب", "own_out": "تحويل لحساب خاص", "own_in": "تحويل من حساب خاص", "fee": "رسوم", "other_payment": "مدفوعات أخرى",
          "loan_draw": "سحب تمويل", "loan_repay": "سداد تمويل"}
FLOW_C = {"collection": "TRF-IN-EXT", "pos": "CARD-SETL", "ecom": "ECOM-SETL", "supplier": "TRF-OUT-EXT", "payroll": "WPS-PAY",
          "tax": "GOV-PAY", "own_out": "TRF-OUT-OWN", "own_in": "TRF-IN-OWN", "fee": "BANK-FEE", "other_payment": "MISC-OUT",
          "loan_draw": "LN-DRAW", "loan_repay": "LN-REPAY"}
FLOW_E = {"collection": "ENCAISSEMENT", "pos": "TPE", "ecom": "VAD", "supplier": "FOURNISSEUR", "payroll": "PAIE", "tax": "IMPOT",
          "own_out": "VIR-SORT-PROPRE", "own_in": "VIR-ENTR-PROPRE", "fee": "FRAIS", "other_payment": "AUTRE", "loan_draw": "TIRAGE",
          "loan_repay": "REMBOURSEMENT"}
IDENT = {k: k for k in FLOW_C}


def _dups(df: pd.DataFrame, rng: np.random.Generator, share: float = 0.005) -> tuple[pd.DataFrame, np.ndarray]:
    pick = np.nonzero(rng.random(len(df)) < share)[0]
    return pd.concat([df, df.iloc[pick]], ignore_index=True), pick


def render_from_disk(out: Path) -> None:
    """Re-render the delivery files of a generated dataset from its own event tables (no re-simulation)."""
    prof = json.loads((out / "meta" / "bank_profile.json").read_text(encoding="utf-8"))
    ev = lambda t: pd.read_parquet(out / "events" / f"{t}.parquet").drop(columns=["data_origin"], errors="ignore")
    sim = dict(truth=pd.read_parquet(out / "hidden" / "v3_truth_hidden.parquet"))
    for t in ("transactions", "accounts", "monthly_flows"):
        if (out / "events" / f"{t}.parquet").exists():
            sim[t] = ev(t)
    render(sim, prof["bank"], out)


def render(sim: dict, bank: str, out: Path) -> None:
    rng = np.random.default_rng([int(sim["truth"].customer_id.str.extract(r"(\d+)")[0].astype(int).sum()) % 2 ** 31, ord(bank)])
    d = out / "delivery"
    d.mkdir(exist_ok=True)
    tx = sim["transactions"].reset_index(drop=True) if "transactions" in sim else pd.DataFrame()
    ref = pd.Series([f"R{bank.upper()}{i:010d}" for i in range(len(tx))], dtype=object)   # the bank's own transaction reference
    files: dict[str, pd.DataFrame] = {}
    key: dict[str, dict] = {}
    if bank == "a":
        files["transactions"] = tx.rename(columns={"customer_id": "cust_ref", "account_id": "acct_no", "date": "txn_date", "amount": "txn_amt",
                                                   "direction": "dr_cr", "flow": "txn_type", "counterparty_id": "cpty_ref",
                                                   "is_own_account": "own_acct_flag", "count": "txn_count", "available_at": "load_date"}).drop(columns=["revision"]).assign(txn_id=ref)
        key["transactions"] = {"cust_ref": ["transactions.customer_id", None], "acct_no": ["transactions.account_id", None],
                               "txn_date": ["transactions.booking_date", None], "txn_amt": ["transactions.amount", None],
                               "dr_cr": ["transactions.direction", {"in": "in", "out": "out"}], "txn_type": ["transactions.flow", IDENT],
                               "cpty_ref": ["transactions.counterparty_id", None], "own_acct_flag": ["transactions.is_own_account", None],
                               "txn_count": ["transactions.count", None], "load_date": ["transactions.available_at", None],
                               "txn_id": ["transactions.transaction_ref", None]}
    elif bank == "b":
        mf = sim["monthly_flows"]
        files["monthly_flows"] = pd.DataFrame({"رقم العميل": mf.customer_id, "الشهر": mf.month, "نوع التدفق": mf.flow.map(FLOW_B),
                                               "المبلغ": mf.amount, "العدد": mf["count"]})
        key["monthly_flows"] = {"رقم العميل": ["monthly_flows.customer_id", None], "الشهر": ["monthly_flows.month", None],
                                "نوع التدفق": ["monthly_flows.flow", {v: k for k, v in FLOW_B.items()}], "المبلغ": ["monthly_flows.amount", None],
                                "العدد": ["monthly_flows.count", None]}
    elif bank == "c":
        files["transactions"] = pd.DataFrame({"AccountNo": tx.account_id, "PostingDate": tx.date,
                                              "SignedAmount": tx.amount.where(tx.direction == "in", -tx.amount),
                                              "TxnCode": tx.flow.map(FLOW_C), "NumItems": tx["count"], "ExtractDate": tx.available_at, "TxnRef": ref})
        files["accounts"] = sim["accounts"].rename(columns={"customer_id": "CIF", "account_id": "AccountNo", "product": "ProductCode"})
        key["transactions"] = {"AccountNo": ["transactions.account_id", None], "PostingDate": ["transactions.booking_date", None],
                               "SignedAmount": ["transactions.amount", "sign_to_direction"],
                               "TxnCode": ["transactions.flow", {v: k for k, v in FLOW_C.items()}], "NumItems": ["transactions.count", None],
                               "ExtractDate": ["transactions.available_at", None], "TxnRef": ["transactions.transaction_ref", None]}
        key["accounts"] = {"CIF": ["accounts.customer_id", None], "AccountNo": ["accounts.account_id", None],
                           "ProductCode": ["accounts.product", None]}
    elif bank == "d":
        files["transactions"] = pd.DataFrame({"Client": tx.customer_id, "Date": tx.date.dt.strftime("%d/%m/%Y"), "Value": tx.amount,
                                              "InOut": tx.direction.map({"in": "C", "out": "D"}), "Category": tx.flow, "Ref": ref})
        key["transactions"] = {"Client": ["transactions.customer_id", None], "Date": ["transactions.booking_date", "dayfirst"],
                               "Value": ["transactions.amount", None], "InOut": ["transactions.direction", {"C": "in", "D": "out"}],
                               "Category": ["transactions.flow", IDENT], "Ref": ["transactions.transaction_ref", None]}
    elif bank == "e":                                     # unseen schema: generated with the sealed test only
        j = tx.merge(sim["accounts"], on=["account_id", "customer_id"])
        files["mouvements"] = pd.DataFrame({"NumeroCompte": j.account_id, "IdTiers": j.customer_id, "DateOperation": j.date,
                                            "Montant": j.amount, "Sens": j.direction.map({"in": "CR", "out": "DB"}),
                                            "CodeOperation": j.flow.map(FLOW_E), "TypeCompte": j["product"], "NumPiece": ref})
        key["mouvements"] = {"NumeroCompte": ["transactions.account_id", None], "IdTiers": ["transactions.customer_id", None],
                             "DateOperation": ["transactions.booking_date", None], "Montant": ["transactions.amount", None],
                             "Sens": ["transactions.direction", {"CR": "in", "DB": "out"}],
                             "CodeOperation": ["transactions.flow", {v: k for k, v in FLOW_E.items()}], "TypeCompte": [None, "ignore"],
                             "NumPiece": ["transactions.transaction_ref", None]}
    dups = {}
    for name, df in files.items():
        if name in ("transactions", "mouvements"):
            df, pick = _dups(df, rng)
            dups[name] = pick
        df.to_parquet(d / f"{name}.parquet", index=False)
    (out / "hidden" / "delivery_mapping_hidden.json").write_text(json.dumps(dict(bank=bank, key=key), ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame([(n, int(i)) for n, p in dups.items() for i in p], columns=["file", "row"]).to_parquet(
        out / "hidden" / "delivery_duplicates_hidden.parquet", index=False)

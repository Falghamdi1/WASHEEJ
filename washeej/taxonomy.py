"""Banking product taxonomy and flow catalogue.

This is a *candidate* taxonomy for corporate / SME banking, built from generic product categories
(business accounts, local transfers, POS acquiring, e-commerce gateway, payroll, government payments,
working-capital and POS financing, letters of guarantee and credit). It is NOT STC Bank's internal
product catalogue: product codes, names and flow types are WASHEEJ's own and are configurable.

Each transaction carries a `flow_type`. Each flow belongs to exactly one product and has a fixed
direction. Analytics group flows into *measures* (what the detector watches) and *signal roles*
(what diagnosis evidence tools look at).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Family(str, Enum):
    ACCOUNTS_PAYMENTS = "accounts_payments"
    MERCHANT = "merchant_services"
    PAYROLL = "payroll_payouts"
    FINANCING = "financing"
    TRADE = "trade_finance"


class Lifecycle(str, Enum):
    """Holding lifecycle. Stored states come from product records; usage states are computed."""
    ELIGIBLE = "eligible"
    OFFERED = "offered"
    ADOPTED = "adopted"          # contract signed
    ACTIVE = "active"            # computed: recent usage within the product's expected cadence
    DECLINING = "declining"      # computed: usage persistently below the customer's own baseline
    DORMANT = "dormant"          # computed: no usage for longer than the dormancy window
    CLOSED = "closed"            # stored: contract ended


@dataclass(frozen=True)
class Product:
    code: str
    family: Family
    name: str
    dormancy_days: int           # no usage for this long -> dormant (assumption, configurable)


@dataclass(frozen=True)
class Flow:
    flow_type: str
    product: str
    direction: str               # "in" (credit to the customer's account) or "out" (debit)
    role: str                    # signal role used by diagnosis, see ROLES


PRODUCTS: dict[str, Product] = {p.code: p for p in [
    Product("CASA", Family.ACCOUNTS_PAYMENTS, "Business current account", 60),
    Product("XFER", Family.ACCOUNTS_PAYMENTS, "Local transfers (IBAN / SARIE)", 45),
    Product("POS", Family.MERCHANT, "POS acquiring and settlement", 21),
    Product("ECOM", Family.MERCHANT, "E-commerce payment gateway", 30),
    Product("PAYROLL", Family.PAYROLL, "Payroll / WPS salary processing", 70),
    Product("GOVPAY", Family.ACCOUNTS_PAYMENTS, "Government and utility payments", 120),
    Product("WCF", Family.FINANCING, "Working-capital facility", 120),
    Product("POSFIN", Family.FINANCING, "POS-based financing", 60),
    Product("LG", Family.TRADE, "Letters of guarantee", 270),
    Product("LC", Family.TRADE, "Letters of credit", 270),
]}

# Roles: collections = money the business earns arriving at this bank; operating_out = money the
# business spends through this bank; own_transfer_out / own_transfer_in = moves between the
# customer's own accounts here and at other banks; financing / trade = credit products.
ROLES = ("collections", "operating_out", "payroll", "own_transfer_out", "own_transfer_in",
         "financing_in", "financing_out", "trade", "refund", "fee")

FLOWS: dict[str, Flow] = {f.flow_type: f for f in [
    Flow("pos_settlement", "POS", "in", "collections"),
    Flow("pos_refund", "POS", "out", "refund"),
    Flow("ecom_settlement", "ECOM", "in", "collections"),
    Flow("transfer_collection", "XFER", "in", "collections"),
    Flow("supplier_payment", "XFER", "out", "operating_out"),
    Flow("own_account_out", "XFER", "out", "own_transfer_out"),
    Flow("own_account_in", "XFER", "in", "own_transfer_in"),
    Flow("payroll_run", "PAYROLL", "out", "payroll"),
    Flow("government_payment", "GOVPAY", "out", "operating_out"),
    Flow("wcf_drawdown", "WCF", "in", "financing_in"),
    Flow("wcf_repayment", "WCF", "out", "financing_out"),
    Flow("posfin_drawdown", "POSFIN", "in", "financing_in"),
    Flow("posfin_repayment", "POSFIN", "out", "financing_out"),
    Flow("lg_issuance_fee", "LG", "out", "trade"),
    Flow("lc_issuance_fee", "LC", "out", "trade"),
    Flow("account_fee", "CASA", "out", "fee"),
]}

# Measures the detector monitors per customer (weekly value in SAR). Each measure is a set of flows.
MEASURES: dict[str, tuple[str, ...]] = {
    "collections_total": ("pos_settlement", "ecom_settlement", "transfer_collection"),
    "pos_collections": ("pos_settlement",),
    "transfer_collections": ("transfer_collection",),
    "operating_out": ("supplier_payment", "government_payment"),
    "payroll": ("payroll_run",),
    "own_transfer_out": ("own_account_out",),
}
# Measures on which a *decline* is a candidate relationship signal (detector raises alerts on these).
DECLINE_MEASURES = ("collections_total", "pos_collections", "transfer_collections", "operating_out", "payroll")

OUR_BANK = "WSJ"  # fictional code for "this bank" in the synthetic ledger
OTHER_BANKS = ("BKA", "BKB", "BKC", "BKD", "BKE")  # fictional; not real Saudi bank codes


def flows_for_product(code: str) -> list[str]:
    return [f.flow_type for f in FLOWS.values() if f.product == code]


def validate_taxonomy() -> None:
    for f in FLOWS.values():
        assert f.product in PRODUCTS, f"flow {f.flow_type} has unknown product {f.product}"
        assert f.direction in ("in", "out"), f.flow_type
        assert f.role in ROLES, f"flow {f.flow_type} has unknown role {f.role}"
    for m, fl in MEASURES.items():
        for x in fl:
            assert x in FLOWS, f"measure {m} uses unknown flow {x}"
    for m in DECLINE_MEASURES:
        assert m in MEASURES

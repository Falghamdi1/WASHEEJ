from datetime import date

import pandas as pd
import pytest

from washeej.schemas import TABLES


def make_txn(txn_id, account_id, customer_id, value_date, flow_type="transfer_collection", amount=100.0, **kw):
    from washeej.taxonomy import FLOWS
    f = FLOWS.get(flow_type)
    row = dict(txn_id=txn_id, account_id=account_id, customer_id=customer_id, value_date=value_date,
               flow_type=flow_type, product_code=f.product if f else "X", direction=f.direction if f else "in",
               amount_sar=amount, currency="SAR", n_items=1, status="posted", reversal_of=None,
               counterparty_id="P-1", counterparty_bank="BKA", is_own_account=False, source_system="test")
    row.update(kw)
    return row


def frame(rows):
    return pd.DataFrame(rows, columns=list(TABLES["transactions"]))


@pytest.fixture
def accounts():
    return pd.DataFrame([
        dict(account_id="A1", customer_id="C1", account_type="operating", open_date=date(2023, 1, 1), close_date=None),
        dict(account_id="A2", customer_id="C2", account_type="operating", open_date=date(2023, 1, 1), close_date=None),
        dict(account_id="A1b", customer_id="C1", account_type="collections", open_date=date(2023, 1, 1), close_date=None),
    ])


@pytest.fixture
def customers():
    return pd.DataFrame([
        dict(customer_id="C1", sector="logistics", size_band="M", rm_id="RM-01", onboard_date=date(2023, 1, 1), region="Riyadh"),
        dict(customer_id="C2", sector="logistics", size_band="S", rm_id="RM-01", onboard_date=date(2023, 1, 1), region="Riyadh"),
    ])


@pytest.fixture
def holdings():
    rows = []
    for c, acct in (("C1", "A1"), ("C2", "A2")):
        for p in ("CASA", "XFER", "GOVPAY"):
            rows.append(dict(customer_id=c, product_code=p, account_id=acct, eligible_date=date(2023, 1, 1),
                             offered_date=date(2023, 1, 1), adopted_date=date(2023, 1, 1), closed_date=None))
    rows.append(dict(customer_id="C1", product_code="POS", account_id="A1b", eligible_date=date(2023, 1, 1),
                     offered_date=date(2023, 1, 1), adopted_date=date(2023, 1, 1), closed_date=None))
    rows.append(dict(customer_id="C2", product_code="POS", account_id=None, eligible_date=date(2023, 1, 1),
                     offered_date=None, adopted_date=None, closed_date=None))   # eligible, never adopted
    return pd.DataFrame(rows)


@pytest.fixture(scope="session")
def small_ctx(tmp_path_factory):
    from washeej.context import DataContext
    from washeej.pipeline import build
    from washeej.sim.generator import generate
    d = tmp_path_factory.mktemp("e2e")
    generate("dev", 60, d)
    build("dev", d)
    return DataContext.load("dev", d)

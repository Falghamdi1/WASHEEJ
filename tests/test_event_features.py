"""Phase 4.2 indicators: replay (no look-ahead), opaque counterparty IDs, no hidden inputs. SYNTHETIC DATA ONLY."""
import inspect

import numpy as np
import pandas as pd
import pytest

from eval import event_features as F
from washeej.sim import team_generator_v3 as G


@pytest.fixture(scope="module")
def data():
    sim = G.simulate(71009, G.V3Config(n_customers=40, months=30))
    it = sim["interactions"].drop(columns=["kind"])
    return dict(transactions=sim["transactions"], balances=sim["balances"], payroll_files=sim["payroll_files"],
                facility_events=sim["facility_events"], interactions=it, coverage=sim["coverage"],
                monthly=sim["monthly"].rename(columns={"self_transfer_out_amount": "own_transfer_out_other_banks"}),
                customers=sim["customers"][["customer_id", "sector"]])


@pytest.fixture(scope="module")
def full(data):
    return F.build(data)


def test_deleting_later_rows_does_not_change_earlier_values(data, full):
    months = np.sort(data["coverage"].month.unique())
    cut = pd.Timestamp(months[19]) + pd.offsets.MonthEnd(0)
    when = dict(transactions="available_at", balances="date", payroll_files="available_at", facility_events="available_at",
                interactions="available_at", coverage="month", monthly="month")
    early = {k: (v[v[when[k]] <= cut] if k in when else v) for k, v in data.items()}
    part = F.build(early)
    a = full[full.month <= cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(a[part.columns], part.reset_index(drop=True), check_dtype=False)


def test_relabelling_counterparties_changes_nothing(data, full):
    tx = data["transactions"].copy()
    codes = pd.factorize(tx.counterparty_id)[0]
    tx["counterparty_id"] = [f"X{c}" for c in np.random.default_rng(1).permutation(codes.max() + 1)[codes]]
    pd.testing.assert_frame_equal(full, F.build(data | dict(transactions=tx)))


def test_every_registered_indicator_is_built(full):
    assert set(F.ALL) <= set(full.columns)


def test_nothing_hidden_is_read():
    src = inspect.getsource(F)
    assert '"hidden"' not in src and "truth_hidden" not in src and "team_generator" not in src

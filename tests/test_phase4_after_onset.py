"""After-onset study: training windows, the gate as registered, monthly-only features. SYNTHETIC DATA ONLY."""
import numpy as np
import pandas as pd
import pytest

from eval import event_features as F
from eval import phase4_after_onset as A
from washeej.sim import team_generator_v3 as G


def test_training_positives_are_the_90_days_after_onset():
    f = pd.DataFrame(dict(customer_id="a", month=pd.date_range("2025-01-01", periods=5, freq="MS"), role="decline", received=True,
                          lead=[30.0, -1.0, -60.0, -90.0, -91.0]))
    out = A.labelled(f, None, "onset")
    assert list(out.y) == [0, 1, 1, 1, 0]
    assert list(out.use) == [False, True, True, True, False]          # earlier and later decliner months are not negatives


def test_recorded_labels_use_only_the_completed_move():
    f = pd.DataFrame(dict(customer_id="a", month=pd.date_range("2025-01-01", periods=7, freq="MS"), role="decline", received=True, lead=0.0))
    truth = pd.DataFrame(dict(customer_id=["a"], legacy_onset_month=[pd.Timestamp("2025-05-01")]))
    assert list(A.labelled(f, truth, "recorded").y) == [0, 1, 1, 1, 1, 0, 0]


def test_artifact_indicators_are_excluded():
    assert not set(A.ARTIFACTS) & (set(A.CLEAN) | set(A.MONTHLY))


def _regime(det, healthy, early=3):
    side = lambda d, h, e: dict(det60=d, healthy_n=h, early60_n=e, precision=0.2, precision_without_S09=0.18)
    return dict(original=side(75, 330, 3), candidate=side(det, healthy, early), by_pathway={}, by_twin={})


@pytest.mark.parametrize("det,healthy,early,passed", [(90, 338, 3, True), (89, 338, 3, False), (90, 339, 3, False), (90, 338, 2, False)])
def test_gate_limits(det, healthy, early, passed):
    assert A.gate({r: _regime(det, healthy, early) for r in A.REGIMES})["passed"] is passed


def test_monthly_only_features_match_the_event_build():
    sim = G.simulate(71009, G.V3Config(n_customers=40, months=30))
    monthly = sim["monthly"].rename(columns={"self_transfer_out_amount": "own_transfer_out_other_banks"})
    customers = sim["customers"][["customer_id", "sector"]]
    full = F.build(dict(transactions=sim["transactions"], balances=sim["balances"], payroll_files=sim["payroll_files"],
                        facility_events=sim["facility_events"], interactions=sim["interactions"].drop(columns=["kind"]),
                        coverage=sim["coverage"], monthly=monthly, customers=customers))
    part = F.monthly_only(monthly, sim["coverage"], customers)
    assert list(part.customer_id) == list(full.customer_id)
    for c in F.MONTHLY_ONLY:
        np.testing.assert_allclose(part[c], full[c], rtol=1e-3, atol=1e-3, equal_nan=True, err_msg=c)

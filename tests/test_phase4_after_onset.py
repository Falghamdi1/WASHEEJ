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


def test_validation_refuses_without_approval():
    with pytest.raises(SystemExit, match="refused"):
        A.main_validate(False)


def test_frozen_specification_matches_the_code():
    import json
    spec = json.loads(A.SPEC_FILE.read_text(encoding="utf-8"))
    assert spec["columns"] == A.SPEC_COLS and spec["healthy_budget"] == A.SPEC_BUDGET and spec["labels"] == "recorded"
    assert len(spec["coef"]) == len(spec["mean"]) == len(spec["scale"]) == len(spec["columns"]) == 21
    assert all("_dev" in n for n in spec["trained_on"])


@pytest.mark.parametrize("det,rate,p,passed", [(87, 0.131, 0.001, True), (86, 0.131, 0.001, False), (87, 0.132, 0.001, False),
                                              (87, 0.131, 0.06, False)])
def test_validation_rules(det, rate, p, passed):
    side = lambda d, r: dict(det60=d, decliners=240, healthy_rate=r, precision=0.2, precision_without_S09=0.18, early60_n=3)
    reg = dict(original=side(75, 0.126), candidate=side(det, rate), mcnemar_p=p, by_pathway={}, by_twin={})
    assert A.validation_rules({r: reg for r in A.REGIMES})["passed"] is passed


def test_sealed_test_refuses_without_approval():
    with pytest.raises(SystemExit, match="refused"):
        A.main_sealed_test(False)


def test_variant_labels_match_the_generator():
    """A small test-split population in memory (not one of the sealed seeds): re-derived variants equal the stored ones."""
    cfg = G.V3Config(n_customers=300, split="test")
    truth = G.simulate(90001, cfg, truth_only=True)["truth"]
    v = A.decliner_variants(truth, 90001, cfg)
    groups = A.variant_groups(v)
    assert set(v.severity) == {0.9, 1.1}
    assert all(groups[k] for k in ("standard shape", "two_phase", "logistic_late", "P01+P07"))
    assert len(groups["severity x0.9"]) + len(groups["severity x1.1"]) == len(v)

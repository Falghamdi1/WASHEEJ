"""Phase 4.2 experiment script: development data only, causal suppression, the gate as registered. SYNTHETIC DATA ONLY."""
import pandas as pd
import pytest

from eval import phase4_candidates as P


@pytest.mark.parametrize("regime,seed", [("central_val", 1), ("central", 4), ("central", 72011)])
def test_only_development_sets_can_be_named(regime, seed):
    with pytest.raises(AssertionError):
        P.name(regime, seed)


def test_suppression_only_looks_back():
    months = pd.date_range("2025-01-01", periods=9, freq="MS")
    raw = pd.DataFrame(dict(customer_id="a", month=months))
    full = P.suppress3(raw)
    assert list(full.month) == [months[0], months[3], months[6]]
    pd.testing.assert_frame_equal(P.suppress3(raw.iloc[:5]), full[full.month <= months[4]].reset_index(drop=True))


def _regime(early, healthy, precision=0.2):
    side = lambda e, h, p: dict(early60_n=e, healthy_n=h, precision=p, precision_without_S09=p)
    return dict(original=side(3, 330, 0.2), candidate=side(early, healthy, precision), by_pathway={}, by_twin={})


@pytest.mark.parametrize("early,healthy,precision,passed", [(18, 338, 0.2, True), (17, 338, 0.2, False), (18, 339, 0.2, False),
                                                            (18, 338, 0.16, False)])
def test_gate_limits(early, healthy, precision, passed):
    assert P.gate({r: _regime(early, healthy, precision) for r in P.REGIMES})["passed"] is passed

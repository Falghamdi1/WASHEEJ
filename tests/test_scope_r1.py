"""Rule R1 (approved 29 Nov 2026): monthly team alerts carry `inflow_amount`, not `collections_total`, so
scope must read it to reach `relationship_wide`. Wording only: verdict and action do not change."""
from datetime import date

import pytest

from washeej.diagnose import _scope
from washeej.playbook import default_action
from washeej.schemas import Alert, EvidenceItem, MeasureChange, Verdict, Window


def _alert(**changes):
    measures = [MeasureChange(measure=m, actual_sar=1.0, expected_sar=1.0, lower_band_sar=1.0, change_pct=v,
                              weeks_below_band=1, weeks_in_window=3) for m, v in changes.items()]
    return Alert(alert_id="AL-00001", customer_id="C-0001", as_of=date(2025, 12, 31),
                 window=Window(start=date(2025, 10, 1), end=date(2025, 12, 31)), detector="t", measures=measures,
                 trigger_measure=next(iter(changes)), anomaly_score=2.0, history_weeks=156)


def _for(tool, i):
    return EvidenceItem(evidence_id=f"E-{i}", tool=tool, hypothesis="deterioration", direction="for", strength=0.5,
                        values={}, text="x")


TWO = [_for("product_usage_check", 1), _for("transfer_destination_check", 2)]


@pytest.mark.parametrize("alert, evidence, expected", [
    (_alert(inflow_amount=-40.0), TWO, "relationship_wide"),
    (_alert(inflow_amount=-15.0), TWO, "relationship_wide"),
    (_alert(inflow_amount=-14.9), TWO, "multi_product"),
    (_alert(inflow_amount=-40.0), TWO[:1], "multi_product"),
    (_alert(collections_total=-5.0, inflow_amount=-40.0), TWO, "multi_product"),  # weekly measure comes first
    (_alert(collections_total=-40.0), TWO, "relationship_wide"),
])
def test_scope_reads_money_in_on_monthly_alerts(alert, evidence, expected):
    assert _scope(alert, evidence) == expected


def test_wider_scopes_route_to_the_same_action():
    assert (default_action(Verdict.DETERIORATION, "relationship_wide")
            == default_action(Verdict.DETERIORATION, "multi_product"))

"""Detection loop: the preregistered metric definitions (eval/loop_eval.py) on hand-computable toy data. SYNTHETIC toy data only."""
import numpy as np
import pandas as pd
import pytest

from eval import loop_eval as L

M = pd.date_range("2024-11-01", periods=24, freq="MS")


def test_windows_are_cumulative_and_pre_onset_is_strict():
    on = M[15]
    w = L.windows([M[13]], on)                     # warned two months before onset
    assert w["pre90"] and w["pre6"] and w["w30"] and w["w60"] and w["w90"] and w["legacy_3m"]
    w = L.windows([M[15]], on)                     # warned in the onset month: not predictive, but within 30 days
    assert not w["pre90"] and not w["pre6"] and w["w30"] and w["w60"] and w["w90"]
    w = L.windows([M[16]], on)                     # one month after
    assert not w["w30"] and w["w60"] and w["w90"]
    w = L.windows([M[17]], on)
    assert not w["w60"] and w["w90"] and w["legacy_3m"]
    w = L.windows([M[18]], on)                     # three months after: only the old Phase A "+3 months" window
    assert not w["w90"] and w["legacy_3m"]
    w = L.windows([M[19]], on)
    assert not any([w["w30"], w["w60"], w["w90"], w["legacy_3m"]])


def test_a_flag_more_than_six_months_early_is_not_a_prediction():
    on = M[15]
    w = L.windows([M[8]], on)                      # 7 months early: noise on that customer
    assert not w["pre6"] and not w["w30"] and w["too_early"] is True
    w = L.windows([M[8], M[14]], on)               # too early AND a valid one: the valid one counts
    assert w["pre90"] and w["too_early"] is True and w["first_valid"] == M[14]


def test_horizon_is_ninety_days_before_onset():
    on = M[15]
    assert L.windows([M[12]], on)["pre90"] and not L.windows([M[11]], on)["pre90"] and L.windows([M[11]], on)["pre6"]


def test_lead_months_positive_before_onset():
    on = M[15]
    assert L.windows([M[13]], on)["lead_months"] == 2 and L.windows([M[15]], on)["lead_months"] == 0 and L.windows([M[16]], on)["lead_months"] == -1
    assert np.isnan(L.windows([], on)["lead_months"])


def test_estimated_precision_formula():
    assert L.precision_at_prevalence(0.8, 0.01, 0.05) == pytest.approx(0.04 / (0.04 + 0.0095))
    assert L.precision_at_prevalence(0.8, 0.0, 0.05) == 1.0
    assert L.precision_at_prevalence(0.0, 0.0, 0.05) is None


def test_summary_counts_cumulative_recall_and_false_alarms():
    truth = pd.DataFrame({"customer_id": ["D1", "D2", "D3", "H1", "H2", "H3", "X1"],
                          "scenario_id": ["S01", "S01", "S02", "S11", "S11", "S10", "S09"],
                          "change_onset_month": [M[15], M[15], M[15], pd.NaT, pd.NaT, pd.NaT, M[15]]})
    fires = pd.DataFrame({"customer_id": ["D1", "D2", "H1", "X1"], "month": [M[13], M[16], M[5], M[15]]})
    s = L.summarise_system(fires, truth, decline=["S01", "S02"], healthy=["S10", "S11"])
    assert s["recall"]["pre90"]["k"] == 1 and s["recall"]["w30"]["k"] == 1 and s["recall"]["w60"]["k"] == 2 and s["recall"]["w90"]["k"] == 2
    assert s["recall"]["w90"]["n"] == 3
    assert s["false_alarm"]["k"] == 1 and s["false_alarm"]["n"] == 3
    assert s["flagged_customers"] == 4 and s["precision_empirical"]["k"] == 2          # D1, D2 of 4 flagged (H1, X1 are not declines)
    assert s["by_scenario"]["S01"]["w90"] == pytest.approx(1.0) and s["by_scenario"]["S02"]["w90"] == pytest.approx(0.0)
    assert s["timing"]["detected_before_onset"] == 1 and s["timing"]["detected_after_onset"] == 1 and s["timing"]["not_detected_in_window"] == 1

"""Phase A acceptance tests for the proof harness (eval/benchmark.py). SYNTHETIC toy frames only.

Written before the harness: the statistics, the RM baseline rules (walk-forward, no future data, missing
months unknown not zero), the hit windows and Precision@K are checked on hand-computable inputs.
"""
import numpy as np
import pandas as pd
import pytest

from eval import benchmark as B

MONTHS = pd.date_range("2024-11-01", periods=24, freq="MS")


def _monthly(values, cid="C1", col="inflow_amount", **other):
    d = pd.DataFrame({"customer_id": cid, "month": MONTHS[:len(values)], col: values})
    for k, v in other.items():
        d[k] = v
    return d


# ------------------------------------------------------------------------------------------- statistics
def test_wilson_interval_zero_of_n():
    lo, hi = B.wilson(0, 68)
    assert lo == 0.0 and 0.05 < hi < 0.056          # z^2 / (n + z^2) = 0.0535


def test_wilson_interval_contains_point_estimate():
    lo, hi = B.wilson(29, 64)
    assert lo < 29 / 64 < hi and 0.0 <= lo and hi <= 1.0


def test_precision_at_prevalence():
    assert B.precision_at_prevalence(0.5, 0.0, 0.05) == 1.0
    assert B.precision_at_prevalence(0.5, 0.05, 0.05) == pytest.approx(0.025 / (0.025 + 0.0475))
    assert B.precision_at_prevalence(0.0, 0.0, 0.05) is None          # nothing flagged: undefined, not 0 or 1


# ------------------------------------------------------------------------------------------- RM rules
def test_revenue_drop_rule_fires_when_recent_three_months_fall_twenty_percent():
    v = [100.0] * 12 + [70.0] * 12
    f = B.rule_revenue_drop(_monthly(v))
    fired = f[f.fire].month.tolist()
    # recent 3 = months t-2..t, reference = months t-8..t-3; t=12 -> (100,100,70)=90 no; t=13 -> 80 <= 80 yes
    assert fired[0] == MONTHS[13]
    row = f[f.month == MONTHS[13]].iloc[0]
    assert row.shortfall_sar == pytest.approx((100 - 80) * 3)


def test_revenue_drop_rule_needs_nine_months_and_never_reads_the_future():
    v = [100.0] * 24
    a = B.rule_revenue_drop(_monthly(v))
    assert not a[a.month < MONTHS[8]].fire.any() and a[a.month < MONTHS[8]].shortfall_sar.isna().all()
    w = list(v)
    w[20:] = [0.0] * 4                                   # change only the future of month 15
    b = B.rule_revenue_drop(_monthly(w))
    m = a.month <= MONTHS[15]
    pd.testing.assert_frame_equal(a[m].reset_index(drop=True), b[b.month <= MONTHS[15]].reset_index(drop=True))


def test_rules_treat_missing_months_as_unknown_not_zero():
    v = [100.0] * 24
    v[14] = v[15] = 0.0                                  # the extract reports zeros for months not received
    mo = _monthly(v)
    cov = pd.DataFrame({"customer_id": "C1", "month": MONTHS, "status": ["received"] * 24})
    cov.loc[[14, 15], "status"] = "missing"
    naive = B.rule_revenue_drop(mo)
    aware = B.rule_revenue_drop(mo, cov)
    assert naive.fire.any()                              # trusting the zeros raises a false alarm
    assert not aware.fire.any()                          # windows containing an unknown month are not scored


def test_credit_rule_and_product_closure_rule():
    mo = _monthly([100.0] * 6, dpd_days=[0, 0, 0, 30, 0, 0], utilization=[0.5, 0.5, 0.96, 0.5, 0.5, 0.5])
    f = B.rule_credit(mo)
    assert f[f.fire].month.tolist() == [MONTHS[2], MONTHS[3]]
    pr = pd.DataFrame({"customer_id": ["C1", "C1"], "product_code": ["POS", "CASA"],
                       "close_date": [pd.Timestamp("2025-03-17"), pd.NaT]})
    g = B.rule_product_closure(pr, MONTHS[:6])
    assert g[g.fire].month.tolist() == [pd.Timestamp("2025-03-01")]


# ------------------------------------------------------------------------------------------- outcomes
def test_customer_outcomes_use_preregistered_hit_windows():
    truth = pd.DataFrame({"customer_id": ["D1", "D2", "D3", "N1"], "scenario_id": ["S01", "S01", "S01", "S11"],
                          "change_onset_month": [MONTHS[15], MONTHS[15], MONTHS[15], pd.NaT]})
    fires = pd.DataFrame({"customer_id": ["D1", "D2", "D3", "D3", "N1"],
                          "month": [MONTHS[13], MONTHS[17], MONTHS[5], MONTHS[18], MONTHS[10]]})
    o = B.customer_outcomes(fires, truth).set_index("customer_id")
    assert o.loc["D1", "hit_by_onset"] and o.loc["D1", "hit_by_onset_3m"]
    assert not o.loc["D2", "hit_by_onset"] and o.loc["D2", "hit_by_onset_3m"]
    # a fire 10 months before onset is outside the window: it is not an early catch
    assert not o.loc["D3", "hit_by_onset"] and o.loc["D3", "hit_by_onset_3m"] and o.loc["D3", "first_in_window"] == MONTHS[18]
    assert o.loc["D3", "fires_before_window"] == 1
    assert o.loc["N1", "any_fire"] and pd.isna(o.loc["N1", "first_in_window"])


def test_lead_over_reference_counts_months_earlier():
    a = pd.Series({"D1": MONTHS[13], "D2": MONTHS[15], "D3": pd.NaT})
    b = pd.Series({"D1": MONTHS[15], "D2": MONTHS[14], "D3": MONTHS[16]})
    lead = B.lead_months(a, b)
    assert lead.loc["D1"] == 2 and lead.loc["D2"] == -1 and np.isnan(lead.loc["D3"])


# ------------------------------------------------------------------------------------------- Precision@K
def test_precision_at_k_ranks_by_score_within_each_month():
    truth = pd.DataFrame({"customer_id": ["D1", "D2", "N1", "N2"], "scenario_id": ["S01", "S09", "S11", "S11"],
                          "change_onset_month": [MONTHS[15], MONTHS[15], pd.NaT, pd.NaT]})
    flags = pd.DataFrame({"customer_id": ["N1", "D1", "N2", "D2", "N1"],
                          "month": [MONTHS[14]] * 4 + [MONTHS[5]],
                          "score": [9.0, 5.0, 1.0, 4.0, 3.0]})
    r = B.precision_at_k(flags, truth, k=2)
    m14 = r["by_month"].set_index("month").loc[MONTHS[14]]
    assert m14.hits == 1 and m14.filled == 2                 # N1 (9) and D1 (5) fill the two slots
    m5 = r["by_month"].set_index("month").loc[MONTHS[5]]
    assert m5.hits == 0 and m5.filled == 1
    assert r["hits_total"] == 1 and r["slots_filled"] == 3


def test_relevance_window_is_onset_minus_four_to_plus_three():
    truth = pd.DataFrame({"customer_id": ["D1"], "scenario_id": ["S03"], "change_onset_month": [MONTHS[15]]})
    rel = B.relevant_pairs(truth, MONTHS)
    assert (("D1", MONTHS[11]) in rel) and (("D1", MONTHS[18]) in rel)
    assert (("D1", MONTHS[10]) not in rel) and (("D1", MONTHS[19]) not in rel)

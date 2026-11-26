"""Early-detection evaluation v3 (eval/early_eval.py): calendar-day leads, outcome roles, window-consistent precision.
SYNTHETIC DATA ONLY. The definitions are fixed in deliverables/early_detection_v3/00_Protocol.md."""
import json

import numpy as np
import pandas as pd
import pytest

from eval import early_eval as E
from washeej import config

M = pd.Timestamp


# ------------------------------------------------------------------------------------------ calendar arithmetic
def test_available_date_is_first_day_of_next_month_plus_snapshot_day():
    assert E.available_date(M("2025-11-01")) == M("2025-12-01")
    assert E.available_date(M("2025-11-01"), snapshot_day=5) == M("2025-12-05")
    assert E.available_date(M("2025-12-01")) == M("2026-01-01")


def test_lead_days_counts_calendar_days_to_onset():
    # data month Nov 2025 is available 1 Dec 2025; onset 1 Feb 2026 -> 62 days
    assert E.lead_days(M("2025-11-01"), M("2026-02-01")) == 62
    # after onset is negative
    assert E.lead_days(M("2026-02-01"), M("2026-02-01")) == -28


@pytest.mark.parametrize("fire, onset, early30, early60, early90", [
    ("2025-12-01", "2026-03-01", True, False, False),    # o-3 for a March onset: available 1 Jan, 59 days -> fails 60
    ("2026-01-01", "2026-03-01", False, False, False),   # o-2 for a March onset: available 1 Feb, 28 days -> fails 30
    ("2025-11-01", "2026-02-01", True, True, False),     # o-3 for a February onset: 62 days
    ("2026-01-01", "2026-05-01", True, True, False),     # o-4 across Feb-Apr: available 1 Feb, 89 days -> fails 90
    ("2025-12-01", "2026-04-01", True, True, True),      # o-4: available 1 Jan, 90 days
    ("2026-03-01", "2026-04-01", False, False, False),   # o-1: available on the onset day, 0 days
])
def test_strict_calendar_edges(fire, onset, early30, early60, early90):
    t = E.customer_timing([M(fire)], M(onset))
    assert (t["early30"], t["early60"], t["early90"]) == (early30, early60, early90)


def test_timing_window_and_buckets():
    onset = M("2026-03-01")
    # a flag more than 6 data months before onset is noise (too_early), never a prediction
    t = E.customer_timing([M("2025-06-01")], onset)
    assert t["too_early"] and not t["early60"] and t["bucket"] == "never"
    # first valid warning after onset but by onset+2 data months: detected within about 90 days after onset
    t = E.customer_timing([M("2026-04-01")], onset)
    assert t["w90"] and not t["early30"] and t["bucket"] == "after_onset_within_w90"
    # after onset+2 data months: late, outside the window
    t = E.customer_timing([M("2026-06-01")], onset)
    assert not t["w90"] and t["bucket"] == "late_after_w90"
    # first warning decides the bucket; an earlier warning counts for every later window (cumulative)
    t = E.customer_timing([M("2025-10-01"), M("2026-02-01")], onset)
    assert t["bucket"] == "early_ge90" and t["early90"] and t["early60"] and t["early30"] and t["w90"]
    assert t["lead_days"] == 120
    t = E.customer_timing([], onset)
    assert t["bucket"] == "never" and np.isnan(t["lead_days"])


def test_legacy_month_windows_match_loop_eval():
    from eval import loop_eval as L
    onset = M("2026-03-01")
    for fires in ([M("2025-12-01")], [M("2026-02-01"), M("2026-05-01")], [M("2025-06-01")], []):
        a, b = E.customer_timing(fires, onset), L.windows(fires, onset)
        for k in ("pre90", "w30", "w60", "w90"):
            assert a[k] == b[k], (fires, k)


# ------------------------------------------------------------------------------------------ roles and outcomes
def _toy():
    truth = pd.DataFrame(dict(
        customer_id=["d1", "d2", "d3", "d4", "h1", "h2", "h3", "s9", "s14"],
        scenario_id=["S01", "S01", "S07", "S02", "S11", "L05", "S11", "S09", "S14"],
        change_onset_month=[M("2026-03-01")] * 4 + [pd.NaT, M("2026-01-01"), pd.NaT, M("2026-02-01"), M("2026-02-01")]))
    fires = pd.DataFrame(dict(customer_id=["d1", "d2", "d4", "h2", "s9", "s14"],
                              month=[M("2025-11-01"), M("2026-04-01"), M("2026-07-01"), M("2026-01-01"), M("2026-01-01"), M("2025-12-01")]))
    roles = dict(decline=["S01", "S02", "S07"], healthy=["S11", "L05"], distress=["S09"], recovery=["S14"], apart=[])
    return fires, truth, roles


def test_customer_roles_and_confusion():
    fires, truth, roles = _toy()
    o = E.customer_outcomes(fires, truth, roles)
    cell = o.set_index("customer_id").cell.to_dict()
    assert cell == {"d1": "TP", "d2": "TP", "d3": "FN", "d4": "mistimed", "h1": "TN", "h2": "FP", "h3": "TN",
                    "s9": "distress_detected", "s14": "FP"}
    s = E.primary_metrics(o)
    assert s["confusion"] == dict(TP=2, FN=1, mistimed=1, FP=2, TN=2)
    # HEADLINE: S09 counted as a correct warning; S14 stays a false positive
    assert s["precision"]["rate"] == pytest.approx(3 / 6, abs=1e-4)
    assert s["recall_w90_with_S09"]["rate"] == pytest.approx(3 / 5, abs=1e-4)
    assert s["f1_w90"] == pytest.approx(2 * 0.5 * 0.6 / 1.1, abs=1e-4)
    # without S09: deterioration only
    assert s["precision_without_S09"]["rate"] == pytest.approx(2 / 5, abs=1e-4)
    assert s["recall_w90"]["rate"] == pytest.approx(2 / 4, abs=1e-4)
    assert s["f1_w90_without_S09"] == pytest.approx(2 * 0.4 * 0.5 / 0.9, abs=1e-4)
    assert s["precision_S09_counted_false"]["rate"] == pytest.approx(2 / 6, abs=1e-4)
    assert s["precision_any_time_legacy"]["rate"] == pytest.approx(3 / 6)   # loop_eval's definition: any decliner flag / all flagged
    # distress detection is never early detection: its early recall sits beside the headline (s9 warned for data month o-1 only)
    assert s["S09_early60"]["k"] == 0 and s["S09_w90"]["k"] == 1


def test_recovery_and_intervention_outcomes():
    fires, truth, roles = _toy()
    events = pd.DataFrame(dict(customer_id=["s14", "h2"], event_date=[M("2026-03-10"), M("2026-02-01")],
                               text_ar=[E.INTERVENTION_TEXTS[0], "نص آخر"]))
    o = E.customer_outcomes(fires, truth, roles, events=events)
    r = E.recovery_outcomes(o)
    assert r["S14_warned"]["k"] == 1
    assert r["S14_recovered_after_documented_intervention"] == 1
    assert "causal" in r["note"].lower()


def test_false_alerts_per_100_customer_months():
    fires, truth, roles = _toy()
    o = E.customer_outcomes(fires, truth, roles)
    cm = pd.DataFrame(dict(customer_id=["h1", "h2", "h3", "s14"], months=[24, 24, 24, 24]))
    v = E.false_alerts_per_100(fires, o, cm, eligible_from=0)
    assert v["alerts"] == 2 and v["customer_months"] == 96 and v["per_100"] == pytest.approx(2 / 96 * 100, abs=1e-3)


def test_average_precision_from_ladder_points():
    pts = [dict(threshold=5, precision=1.0, recall=0.2), dict(threshold=4, precision=0.5, recall=0.6),
           dict(threshold=3, precision=0.25, recall=0.8)]
    assert E.average_precision(pts) == pytest.approx(0.2 * 1.0 + 0.4 * 0.5 + 0.2 * 0.25)


def test_ids_are_prefixed_per_dataset_before_pooling():
    a = pd.DataFrame(dict(customer_id=["CL-21001"]))
    assert E.prefix(a, "team_x").customer_id.iloc[0] == "team_x:CL-21001"


# ------------------------------------------------------------------------------------------ generator-v3 truth
def test_v3_roles_and_chosen_onset_drive_the_metrics():
    truth = pd.DataFrame(dict(customer_id=["a", "b"], scenario_id=["P01", "T_churn"], role=["decline", "healthy"],
                              change_onset_month=[pd.NaT, pd.NaT], onset_at=[M("2026-03-17"), pd.NaT],
                              legacy_onset_month=[M("2026-06-01"), pd.NaT]))
    fires = pd.DataFrame(dict(customer_id=["a", "b"], month=[M("2025-12-01"), M("2026-01-01")]))
    p = E.customer_outcomes(fires, E.with_onset(truth, "primary"), E.GROUPS["v4"])
    l = E.customer_outcomes(fires, E.with_onset(truth, "legacy"), E.GROUPS["v4"])
    assert list(p.role) == ["decline", "healthy"] and list(p.cell) == ["TP", "FP"]
    assert p.lead_days.iloc[0] == 75 and bool(p.early60.iloc[0])          # available 1 Jan, onset 17 Mar
    assert l.lead_days.iloc[0] == 151                                      # available 1 Jan, legacy onset 1 Jun


def test_window_is_a_parameter_and_v4_uses_nine_months():
    onset = M("2026-03-01")
    fire = [M("2025-07-01")]                                    # data month onset-8
    assert not E.customer_timing(fire, onset)["early60"] and E.customer_timing(fire, onset)["too_early"]
    t = E.customer_timing(fire, onset, window_before=9)
    assert t["early60"] and not t["too_early"] and E.WINDOW_BY_GROUP["v4"] == 9 and E.WINDOW_BEFORE == 6


def test_intervention_note_is_found_inside_openers_and_closers():
    base = E.INTERVENTION_TEXTS[0]
    assert E.is_intervention("خلال الزيارة: " + base + " وسُجلت الملاحظة في النظام.") and not E.is_intervention("نص آخر")


def test_chance_level_uses_each_datasets_own_onsets():
    truth = pd.DataFrame(dict(customer_id=["a:d", "a:h", "b:d", "b:h"],
                              change_onset_month=[M("2026-03-01"), pd.NaT, M("2028-03-01"), pd.NaT]))
    o = pd.DataFrame(dict(customer_id=truth.customer_id, role=["decline", "healthy", "decline", "healthy"]))
    fires = pd.DataFrame(dict(customer_id=["a:h", "b:h"], month=[M("2025-11-01"), M("2025-11-01")]))
    c = E.chance_early(fires, o, truth, window_before=9)
    assert c["early60"]["n"] == 2 and c["early60"]["k"] == 1      # only dataset a's pseudo-onset is close enough to its flag


def test_miss_causes_and_twin_membership():
    truth = pd.DataFrame(dict(customer_id=["x", "y", "z", "h"], has_footprint=[False, True, True, False],
                              lead_days_planned=[0, 30, 120, 0], scenario_secondary=["", "", "", "T_season"]))
    o = pd.DataFrame(dict(customer_id=["x", "y", "z", "h"], role=["decline"] * 3 + ["healthy"], early60=[False] * 4,
                          scenario=["P01", "P01", "P01", "T_churn"], any_flag=[False, False, False, True]))
    c = E.miss_causes(o, truth)
    assert (c["no_precursor"], c["precursor_shorter_than_60_days"], c["precursor_of_60_days_or_more_but_not_caught"]) == (1, 1, 1)
    b = E.twin_breakdown(o, truth)
    assert b["T_churn"]["k"] == 1 and b["T_season"]["k"] == 1


# ------------------------------------------------------------------------------------------ acceptance on the seen holdout
HOLDOUT = ["team_v2x_h5001", "team_v2x_h5002", "team_v2x_h5003", "team_v2x_h5004"]


@pytest.mark.skipif(not all((config.SYNTH / d / "public").exists() for d in HOLDOUT) or
                    not all(E.cache_ready(d) for d in HOLDOUT),
                    reason="needs the h5001-h5004 datasets and their scored cache (python -m eval.early_eval run ...)")
def test_legacy_block_reproduces_the_detection_loop_holdout():
    ref = json.loads((config.RESULTS / "detection_loop" / "loop_final_holdout.json").read_text(encoding="utf-8"))["systems"]["WASHEEJ warning"]
    res = E.evaluate(HOLDOUT, groups="v2")["systems"]["WASHEEJ warning"]
    leg = res["legacy"]
    assert leg["pre90"]["k"] == ref["recall"]["pre90"]["k"] == 106
    assert leg["w90"]["k"] == ref["recall"]["w90"]["k"] == 191
    assert res["false_alarm"]["k"] == ref["false_alarm"]["k"] == 61
    assert res["primary"]["precision_any_time_legacy"]["k"] == ref["precision_empirical"]["k"] == 213
    assert res["primary"]["S09_early60"]["k"] == 0
    assert res["primary"]["precision_any_time_legacy"]["n"] == ref["precision_empirical"]["n"] == 391

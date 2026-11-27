"""Program Phase 6, Workstream 1: the artifact scan. SYNTHETIC DATA ONLY.

The scan looks for events that appear for one role only, calendar positions that appear for one role only, whole-unit
moves and steps in event rates at onset. ACCEPTANCE: on v3.1 central development data it must re-find all five artifacts
already known from `03_Improvement_Results.md` section 6; a scan that misses one is broken.
"""
from pathlib import Path

import pandas as pd
import pytest

from eval import p6_artifact_scan as S
from washeej import config


def _truth(rows):
    return pd.DataFrame(rows, columns=["customer_id", "role", "scenario_id", "onset_at"]).astype({"onset_at": "datetime64[us]"})


def test_presence_flags_an_event_type_found_in_one_role_only():
    truth = _truth([(f"H{i}", "healthy", "H00", None) for i in range(50)] + [(f"D{i}", "decline", "P05", "2025-01-01") for i in range(50)])
    ev = pd.DataFrame({"customer_id": ["D1", "D2", "D3", "H1", "H2", "D4"], "value": ["only_d", "only_d", "only_d", "both", "both", "both"],
                       "at": pd.to_datetime(["2025-03-01"] * 6)})
    f = S.presence(ev, truth, "facility_events", "event")
    assert f.set_index("value").loc["only_d", "flag"] == "one_role"
    assert f.set_index("value").loc["both", "flag"] == ""


def test_whole_moves_flag_units_that_always_leave_entirely():
    before = pd.Series([100.0] * 20)
    whole = S.whole_share(before, pd.Series([0.0] * 18 + [100.0] * 2))
    partial = S.whole_share(before, pd.Series([40.0] * 18 + [100.0] * 2))
    assert whole == 1.0 and partial == 0.0


DEV = config.ROOT / "data" / "processed" / "synthetic" / "team_v41_central_dev1"


@pytest.mark.skipif(not DEV.exists(), reason="v3.1 central development data not generated here")
def test_scan_refinds_the_five_known_artifacts():
    f = S.scan(["team_v41_central_dev1", "team_v41_central_dev2", "team_v41_central_dev3"])
    flagged = {(r.check, r.table, r.value, r.flag) for r in f.itertuples() if r.flag}
    assert ("presence", "facility_events", "renewal", "one_role") in flagged                 # renewals only for healthy
    assert ("presence", "facility_events", "early_repayment", "one_role") in flagged         # early repayment only for decliners
    assert ("calendar", "transactions", "own_out|last_day", "one_role") in flagged           # last-day own-account rows, leakers only
    assert any(c == "onset_step" and t == "payroll_files" and v.startswith("late|") for c, t, v, _ in flagged)   # late files 3% -> 33%
    assert any(c == "whole_move" and t == "transactions" for c, t, v, _ in flagged)          # whole payers
    assert any(c == "whole_move" and t == "payroll_files" for c, t, v, _ in flagged)         # whole payroll branches

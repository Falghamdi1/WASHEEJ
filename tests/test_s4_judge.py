"""Program Stage 4 step 5: the validation go / no-go harness (written before the harness). SYNTHETIC DATA ONLY."""
from __future__ import annotations

import pandas as pd
import pytest

from eval import s4_agent as S


def _units(n_decl=50, n_healthy=50, primary="migration_to_other_provider", concern="early_warning"):
    rows = []
    for unit in ("first", "after"):
        for i in range(n_decl):
            rows.append(dict(unit=unit, customer_id=f"d{i}", alert_id=f"A-d{i}-{unit}", verdict="deterioration", scope="relationship_wide",
                             concern=concern, primary=primary, role="decline", scenario_id="P01", scenario_secondary=None,
                             gate_passed=True, forbidden=0))
        for i in range(n_healthy):
            rows.append(dict(unit=unit, customer_id=f"h{i}", alert_id=f"A-h{i}-{unit}", verdict="inconclusive", scope="n/a",
                             concern="inconclusive", primary="insufficient_evidence", role="healthy", scenario_id="T_churn",
                             scenario_secondary=None, gate_passed=True, forbidden=0))
    return pd.DataFrame(rows)


def test_identical_switch_breaks_nothing():
    u = _units()
    r = S.judge_s4(u, u.copy(), u.copy())
    assert r["broken_guardrails"] == []
    assert "after: 9 decliners with a non-deterioration primary" in r["guardrails"]
    assert "first: 10 decliners at the two highest levels" in r["guardrails"]


def test_guardrail_9_decliners_moved_to_a_non_deterioration_primary():
    off = _units()
    on = off.copy()
    on.loc[(on.role == "decline") & (on.customer_id.isin(["d0", "d1"])), "primary"] = "channel_migration"   # 2 of 50 = 4 points
    r = S.judge_s4(off, on, on)
    assert any(b.startswith("after: 9 ") for b in r["broken_guardrails"])
    assert any(b.startswith("first: 9 ") for b in r["broken_guardrails"])


def test_guardrail_9_insufficient_evidence_does_not_count():
    off = _units()
    on = off.copy()
    on.loc[on.role == "decline", "primary"] = "insufficient_evidence"
    r = S.judge_s4(off, on, on)
    assert not any(" 9 " in b for b in r["broken_guardrails"])


def test_guardrail_10_decliners_leaving_the_two_highest_levels():
    off = _units()
    on = off.copy()
    on.loc[(on.role == "decline") & (on.customer_id.isin(["d0", "d1"])), "concern"] = "monitor"
    r = S.judge_s4(off, on, on)
    assert any(b.startswith("after: 10 ") for b in r["broken_guardrails"])


def test_guard_refuses_changed_code_dirty_tree_and_a_second_judgement(tmp_path):
    S.s4_val_guard("G", code_changed=False, dirty=False, out=tmp_path)            # allowed
    with pytest.raises(AssertionError, match="differs from the freeze"):
        S.s4_val_guard("G", code_changed=True, dirty=False, out=tmp_path)
    with pytest.raises(AssertionError, match="uncommitted"):
        S.s4_val_guard("G", code_changed=False, dirty=True, out=tmp_path)
    (tmp_path / "s4_judge_val_G.json").write_text("{}", encoding="utf-8")
    with pytest.raises(AssertionError, match="already been judged"):
        S.s4_val_guard("G", code_changed=False, dirty=False, out=tmp_path)


def test_switch_for_cases_never_sets_the_phase8_switch(monkeypatch):
    monkeypatch.setenv("WASHEEJ_AGENT_P8", "D")
    with pytest.raises(AssertionError):
        S.set_s4_switch("M")
    monkeypatch.delenv("WASHEEJ_AGENT_P8")
    S.set_s4_switch("GEM")
    import os
    assert os.environ[S.SWITCH] == "GEM"
    S.set_s4_switch("off")
    assert S.SWITCH not in os.environ


def _write(d, tables):
    for sub, name, df in tables:
        (d / sub).mkdir(parents=True, exist_ok=True)
        df.to_parquet(d / sub / f"{name}.parquet")


def test_identity_compare_ignores_the_dataset_name_and_finds_a_changed_table(tmp_path):
    a, b = tmp_path / "ds_a", tmp_path / "ds_b"
    t = pd.DataFrame(dict(customer_id=["C1", "C2"], v=[1.0, 2.0], src=["ds_a", "ds_a"]))
    _write(a, [("public", "monthly", t)])
    _write(b, [("public", "monthly", t.assign(src="ds_b"))])
    assert S.compare_tables(a, b, "ds_a", "ds_b")["differ"] == []
    _write(b, [("public", "monthly", t.assign(src="ds_b", v=[1.0, 2.5]))])
    assert S.compare_tables(a, b, "ds_a", "ds_b")["differ"] == ["public/monthly"]
    (b / "public" / "extra.parquet").write_bytes((a / "public" / "monthly.parquet").read_bytes())
    assert "public/extra" in S.compare_tables(a, b, "ds_a", "ds_b")["only_in_one"]


def test_freeze_files_cover_washeej_and_the_stage4_scorers():
    files = S.frozen_files()
    assert any(f.startswith("washeej/") for f in files)
    for f in ("eval/s4_agent.py", "eval/p8_agent.py", "eval/p8b_audit.py", "washeej/missing_source.py", "washeej/gate_s4.py",
              "washeej/evidence_types.py", "washeej/sim/team_generator_v3.py"):
        assert f in files


# ===================================================================================== step 6 (amendment 15 Dec 2026)
def test_held_out_split_names_and_seeds():
    assert S.NAMES["heldout"] == tuple(f"team_s4h_central_{i}" for i in range(1, 8))
    assert S.HELD_OUT_SEEDS == tuple(range(72020, 72027))
    assert S.NAMES["val"] == ("team_v41_central_val1", "team_v41_central_val2", "team_v41_central_val3")


def test_switch_ge_is_known_and_turns_on_g_and_e_only(monkeypatch):
    from washeej import s4
    assert "GE" in S.S4_SWITCHES
    monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    S.set_s4_switch("GE")
    assert s4.on("G") and s4.on("E") and not s4.on("M")
    S.set_s4_switch("off")


def test_held_out_guard_is_keyed_by_split(tmp_path):
    (tmp_path / "s4_judge_val_G.json").write_text("{}", encoding="utf-8")
    S.s4_val_guard("G", code_changed=False, dirty=False, out=tmp_path, split="heldout")      # val judged, held-out not
    (tmp_path / "s4_judge_heldout_G.json").write_text("{}", encoding="utf-8")
    with pytest.raises(AssertionError, match="already been judged"):
        S.s4_val_guard("G", code_changed=False, dirty=False, out=tmp_path, split="heldout")


def test_moves_pair_alerts_within_a_dataset_only():
    off = pd.DataFrame(dict(customer_id=["d1:C1", "d2:C1"], alert_id=["ALM-1", "ALM-1"], verdict=["seasonal", "deterioration"]))
    assert S.verdict_moves(off, off.copy()) == {}
    on = off.assign(verdict=["seasonal", "inconclusive"])
    assert S.verdict_moves(off, on) == {"deterioration->inconclusive": 1}


def test_arabic_checks():
    ok = S.ar_checks(["Money in is -12.5% against 1,200 SAR."], ["الأموال الواردة -12.5% مقابل 1,200 ريال."])
    assert ok == dict(en_dash_range=False, figures_differ=False, pct_after_number=1, pct_before_number=0)
    bad = S.ar_checks(["From 3 to 5 months, 15%."], ["من 3–5 أشهر، %16."])
    assert bad["en_dash_range"] and bad["figures_differ"] and bad["pct_before_number"] == 1
    assert S.ar_checks(["5 peers"], ["٥ من النظراء"])["figures_differ"] is False          # Arabic-Indic digits read as digits

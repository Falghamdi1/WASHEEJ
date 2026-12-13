"""Amendment A4: the gate of the sealed-test runner for E2-V2. No sealed-test data are generated or read here."""
import json

import pytest

from eval import s2_seeds as S1
from eval import s2_v2_seeds as SD
from eval import s2_v2_sealed as SL
from washeej import config


def _ok_env(tmp_path, monkeypatch, passes=True, spec_ok=True, marker="good"):
    spec = tmp_path / "frozen.json"
    spec.write_text(json.dumps({"x": 1}), encoding="utf-8")
    from eval import s2_freeze as FZ
    rec = tmp_path / "validation_v2.json"
    rec.write_text(json.dumps({"spec_sha256": FZ.sha_abs(spec) if spec_ok else "0" * 64, "decision": {"passes": passes}}), encoding="utf-8")
    mk = tmp_path / "SEALED_TEST_APPROVED.txt"
    if marker == "good":
        mk.write_text(f"quote\n{SL.runner_sha()}\n{FZ.sha_abs(spec)}\n", encoding="utf-8")
    elif marker == "no_runner":
        mk.write_text(f"quote\n{FZ.sha_abs(spec)}\n", encoding="utf-8")
    monkeypatch.setattr(SL, "FROZEN_V2", spec)
    monkeypatch.setattr(SL, "PASS_RECORD", rec)
    monkeypatch.setattr(SL, "MARKER", mk)
    monkeypatch.setattr(SL.V, "check_frozen", lambda s, strict: None)       # the real strict check is exercised by the validation tests
    return spec


def test_gate_passes_only_with_all_three_conditions(tmp_path, monkeypatch):
    _ok_env(tmp_path, monkeypatch)
    assert SL.gate() == {"x": 1}


def test_gate_refuses_without_the_marker(tmp_path, monkeypatch):
    _ok_env(tmp_path, monkeypatch, marker="none")
    with pytest.raises(SystemExit, match="marker"):
        SL.gate()


def test_gate_refuses_a_marker_that_does_not_quote_the_runner(tmp_path, monkeypatch):
    _ok_env(tmp_path, monkeypatch, marker="no_runner")
    with pytest.raises(SystemExit, match="runner"):
        SL.gate()


def test_gate_refuses_without_a_recorded_validation_pass(tmp_path, monkeypatch):
    _ok_env(tmp_path, monkeypatch, passes=False)
    with pytest.raises(SystemExit, match="recorded pass"):
        SL.gate()


def test_gate_refuses_a_pass_record_of_another_frozen_file(tmp_path, monkeypatch):
    _ok_env(tmp_path, monkeypatch, spec_ok=False)
    with pytest.raises(SystemExit, match="recorded pass"):
        SL.gate()


def test_gate_refuses_without_the_frozen_file(tmp_path, monkeypatch):
    monkeypatch.setattr(SL, "FROZEN_V2", tmp_path / "missing.json")
    with pytest.raises(SystemExit, match="frozen"):
        SL.gate()


def test_every_data_command_passes_the_gate_first(tmp_path, monkeypatch):
    monkeypatch.setattr(SL, "MARKER", tmp_path / "none.txt")
    for fn in (SL.generate, SL.copies, SL.fingerprint, SL.score, SL.decide, SL.baselines):
        # 13 Dec 2026 (user decision): after Stage 3 edits under washeej/, the gate's
        # check_frozen stops first with AssertionError ("engine code changed since the
        # freeze"). Either refusal is accepted; what matters is that nothing runs.
        with pytest.raises((SystemExit, AssertionError)):
            fn()


def test_sealed_runner_refuses_other_seeds_and_lists_sixty_new_datasets():
    for seed in (81001, 82007, 83001, 83004, 83009):
        with pytest.raises(ValueError):
            SL.guard_seed(seed)
    assert [SL.guard_seed(s) for s in SL.SEEDS] == list(SL.SEEDS)
    names = SL.names()
    assert len(names) == len(set(names)) == 60 and not set(SL.SEEDS) & (S1.USED | SD.USED2)
    assert {j[1] for j in SL.jobs()} == set(SL.SEEDS)


def test_validation_v2_runner_cannot_generate_sealed_seeds():
    assert not set(SD.FRESH_V2) & set(SL.SEEDS)
    assert all(j[1] in SD.FRESH_V2 for j in SD.jobs())


def test_bank_e_uses_bank_a_files_and_the_gated_banks_are_a_to_d():
    assert SL.model_bank("e") == "a" and SL.GATED_BANKS == ("a", "b", "c", "d")


def test_no_sealed_data_exist_without_the_approval_marker():
    if SL.MARKER.exists():
        pytest.skip("marker exists: sealed data are allowed")
    assert not [p for p in config.SYNTH.glob("p6v4_*_test[5-8]")] and not [p for p in config.SYNTH.glob("p7fr_p6v4_*_test[5-8]")]
    assert not SL.RESULT.exists()

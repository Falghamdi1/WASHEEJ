"""Stage 2 E2 V2 guards: fresh seeds, no generation without freeze and approval, the frozen V2 file (docs/program/05_Stage2_E2_V2_Development_Protocol.md)."""
import json
import re

import pytest

from eval import s2_freeze as FZ
from eval import s2_seeds as S1
from eval import s2_v2_freeze as F2
from eval import s2_v2_seeds as S2
from washeej import config


def test_v2_seeds_are_fresh_and_v1_validation_seeds_are_consumed():
    assert set(S2.FRESH_V2).isdisjoint(S2.USED2) and set(S2.USED2) >= set(S1.FRESH["val"])
    for s in S1.FRESH["val"]:
        with pytest.raises(ValueError):
            S2.guard(s)
    names = [j[0] for j in S2.jobs()]
    assert len(names) == len(set(names)) == 36 and all(re.fullmatch(r"p6v4_[a-d]_(pessimistic|central|favourable)_val[789]", n) for n in names)


def test_v2_generation_is_refused_without_the_freeze_and_the_users_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(S2, "FROZEN_V2", tmp_path / "f.json")
    monkeypatch.setattr(S2, "APPROVAL", tmp_path / "a.txt")
    with pytest.raises(SystemExit):
        S2.generate()
    (tmp_path / "f.json").write_text("{}")
    with pytest.raises(SystemExit):
        S2.generate()


needs = pytest.mark.skipif(not F2.SPEC2.exists(), reason="V2 candidate not frozen yet")


@needs
def test_v2_spec_is_complete_reuses_the_v1_model_files_and_keeps_the_three_rules():
    s2 = json.loads(F2.SPEC2.read_text(encoding="utf-8"))
    s1 = json.loads(FZ.SPEC.read_text(encoding="utf-8"))
    for k in ("candidate_id", "model", "features", "calibration_method", "seeds", "pass_fail", "banks", "engine_code_hash", "code_sha256", "expected_development", "status", "selection"):
        assert k in s2, k
    for b in "abcd":
        for v in ("full", "noWR"):
            assert s2["banks"][b][v]["model_sha256"] == s1["banks"][b][v]["model_sha256"], "V2 must reuse the V1 model files unchanged"
            assert s2["banks"][b][v]["threshold"] > s1["banks"][b][v]["threshold"], "V2 is the more conservative operating point"
    for r in ("rule_1", "rule_2", "rule_3"):
        assert s2["pass_fail"][r] == s1["pass_fail"][r], f"{r} must be unchanged"
    assert "NOT VALIDATED" in s2["status"] and "82007" in json.dumps(s2["seeds"]["validation_proposed"])
    assert not set(s2["seeds"]["validation_proposed"]) & S2.USED2


@needs
def test_v2_frozen_files_models_and_engine_are_unchanged():
    # since 13 Dec 2026 (Stage 3): checked at the tagged final Stage 2 commit, see tests/stage2_freeze_at_tag.py
    from tests.stage2_freeze_at_tag import check_frozen_at_tag
    check_frozen_at_tag(json.loads(F2.SPEC2.read_text(encoding="utf-8")))

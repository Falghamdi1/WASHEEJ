"""Program Stage 2 harness acceptance tests (protocol docs/program/02_Stage2_Protocol.md section 9). Written before any score."""
import json
import re
from pathlib import Path

import pytest

from eval import s2_seeds as S
from washeej import config


def test_used_seeds_are_refused_and_fresh_seeds_are_not_used():
    for seed in (81001, 82003, 83004, 72014, 91002):
        with pytest.raises(ValueError):
            S.guard(seed)
    assert all(S.guard(s) == s for split in S.FRESH.values() for s in split)
    assert not (set(sum(map(list, S.FRESH.values()), [])) & S.USED)


def test_every_seed_in_a_local_manifest_is_in_the_used_list():
    seen = set()
    for f in config.SYNTH.glob("*/meta/*.json"):
        seen |= {int(m) for m in re.findall(r'"seed"\s*:\s*(\d+)', f.read_text(encoding="utf-8"))}
    seen = {s for s in seen if s >= 60000}
    assert seen <= S.USED, sorted(seen - S.USED)


def test_fresh_seeds_fall_in_the_right_frozen_generator_split():
    assert {S.split_of(s) for s in S.FRESH["val"]} == {"val"}
    assert {S.split_of(s) for s in S.FRESH["test"]} == {"test"}


def test_job_names_continue_the_phase7_numbering_and_are_new():
    names = [j[0] for split in S.FRESH for j in S.jobs(split)]
    assert len(names) == len(set(names)) == 36 + 60          # validation 4 banks x 3 regimes x 3 seeds; test 5 x 3 x 4
    assert all(re.fullmatch(r"p6v4_[a-e]_(pessimistic|central|favourable)_(val[456]|test[5678])", n) for n in names)
    assert not any((config.SYNTH / n).exists() for n in names), "a Stage 2 dataset exists before its stage"


def test_sealed_test_is_refused_until_candidates_are_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "FROZEN", tmp_path / "frozen_candidates.json")
    with pytest.raises(SystemExit):
        S.generate("test")

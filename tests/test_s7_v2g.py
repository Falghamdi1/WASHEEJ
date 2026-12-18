"""Program Stage 7 Part A acceptance tests (A1-A9), written before the V2-G integration under washeej/. SYNTHETIC DATA.
Plan: docs/program/23_Stage7_Plan.md section 2.2 (approved by the user 18 Dec 2026, "Approve as recommended").

References were taken before any washeej/ change (commit 7252589): tests/fixtures/s7_v2g_reference.json (eval.s7_reference)
and tests/fixtures/s7_off_fingerprints.json (eval.s7_offprint). The main app's answers and route table (Stage 3), the agent
outputs (Stage 4 T1, Phase 8) and the Stage 5 no-contact tripwires are pinned by their own tests, which run unchanged.

Every dataset in the parity tests (A3, A4, A5) is checked when WASHEEJ_S7_FULL=1 (120 datasets, long); otherwise one
dataset per bank and split.
"""
from __future__ import annotations

import ast
import json
import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from washeej import config

pytest.importorskip("lightgbm")

REF = json.loads((Path(__file__).parent / "fixtures" / "s7_v2g_reference.json").read_text(encoding="utf-8"))
OFF = json.loads((Path(__file__).parent / "fixtures" / "s7_off_fingerprints.json").read_text(encoding="utf-8"))
FEAT = config.RESULTS / "stage2" / "features"
FULL = os.environ.get("WASHEEJ_S7_FULL") == "1"
SWITCH = "WASHEEJ_MODEL_E2"
IN_DOMAIN = "p7fr_p6v4_a_central_val7"
HAS_V4 = (config.SYNTH / IN_DOMAIN / "meta" / "first_release.json").exists() and (FEAT / f"{IN_DOMAIN}.parquet").exists()
needs_v4 = pytest.mark.skipif(not HAS_V4, reason="generator-v4 first-release copies not on this machine")


def _pick(names: list[str], tags: tuple[str, ...]) -> list[str]:
    return names if FULL else [n for n in names if n.endswith(tags) and "_central_" in n]


SCORED = sorted(REF["datasets"])
DEV = sorted(REF["development"])


def M():
    from washeej import model_e2
    return model_e2


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv(SWITCH, "V2G")


@pytest.fixture
def switch_off(monkeypatch):
    monkeypatch.delenv(SWITCH, raising=False)


# ------------------------------------------------------------------ A1: off is byte-identical
@needs_v4
@pytest.mark.parametrize("name", sorted(OFF["datasets"]))
def test_a1_switch_off_live_lab_answers_are_unchanged(name, switch_off):
    from eval import s7_offprint as P
    assert OFF["start_commit"] == P.START_COMMIT and OFF["switch"] == SWITCH
    assert P.fingerprint(name) == OFF["datasets"][name]


@pytest.mark.parametrize("value", ["", "0", "off", "yes", "v2", "V2G2"])
def test_a1_only_v2g_turns_it_on(value, monkeypatch):
    monkeypatch.setenv(SWITCH, value)
    assert not M().on()
    monkeypatch.setenv(SWITCH, " v2g ")
    assert M().on()


def test_a1_the_switch_is_off_in_the_deploy_configuration():
    files = [config.ROOT / "compose.yaml", config.ROOT / "deploy" / "env.example", config.ROOT / "deploy" / "run_local.py"]
    assert all(f.exists() for f in files)
    for f in files:
        assert SWITCH not in f.read_text(encoding="utf-8"), f"{f} sets {SWITCH}"


# ------------------------------------------------------------------ A2: model files unchanged
def test_a2_loaded_models_match_the_frozen_spec():
    from eval import s2_freeze as FZ
    spec = M().spec()
    assert FZ.sha_abs(M().SPEC_PATH) == REF["spec_sha256"]
    models = M().load_models()
    assert sorted(models) == ["a", "b", "c", "d"]
    for b, m in models.items():
        s = spec["banks"][b]["full"]
        assert m.sha256 == s["model_sha256"] == REF["model_sha256"][b]
        assert m.columns == s["columns"] and m.threshold == s["threshold"]
        assert FZ.sha_abs(config.ROOT / s["model_file"]) == s["model_sha256"]


def test_a2_a_changed_model_file_is_refused(tmp_path, monkeypatch):
    spec = M().spec()
    src = config.ROOT / spec["banks"]["a"]["full"]["model_file"]
    bad = tmp_path / "e2_k1g_bank_a_full.txt"
    bad.write_bytes(src.read_bytes().replace(b"learning_rate", b"learning_ratE", 1))
    fake = json.loads(json.dumps(spec))
    fake["banks"]["a"]["full"]["model_file"] = str(bad)
    monkeypatch.setattr(M(), "spec", lambda: fake)
    M().load_models.cache_clear()
    try:
        with pytest.raises(M().NotApplicable, match="model file"):
            M().load_models()
    finally:
        monkeypatch.undo()
        M().load_models.cache_clear()


# ------------------------------------------------------------------ A3: feature parity with eval.s2_features
def _cached(fr: str) -> pd.DataFrame:
    return pd.read_parquet(FEAT / f"{fr}.parquet")


def _same_table(port: pd.DataFrame, ref: pd.DataFrame) -> None:
    key = ["customer_id", "month"]
    assert list(port.columns) == list(ref.columns)
    pd.testing.assert_frame_equal(port.sort_values(key).reset_index(drop=True), ref.sort_values(key).reset_index(drop=True),
                                  check_exact=True, check_dtype=True)


@needs_v4
@pytest.mark.parametrize("fr", _pick(DEV, ("dev1",)))
def test_a3_feature_port_equals_eval_on_development(fr):
    _same_table(M().features.table(fr), _cached(fr))


# ------------------------------------------------------------------ A4 and A5: scores and warning sets
@needs_v4
@pytest.mark.parametrize("fr", _pick(SCORED, ("val7", "test5")))
def test_a4_a5_scores_and_model_warnings_reproduce_the_frozen_run(fr, switch_on):
    ref = REF["datasets"][fr]
    sc = M().scored(fr)
    assert sc.applicable, sc.reason
    _same_table(sc.table, _cached(fr))                                          # A3 on this dataset too
    assert len(sc.rows) == ref["n_rows"]
    from eval.s7_reference import score_hash
    assert score_hash(sc.rows.score.to_numpy()) == ref["score_sha256"]          # A4: identical raw scores, same row order
    assert int(sc.rows.over.sum()) == ref["n_over"]
    w = M().model_warnings(fr)
    got = sorted([c, m.strftime("%Y-%m-%d")] for c, m in zip(w.warnings.customer_id, w.warnings.month))
    assert got == ref["warnings"]                                               # A5: exactly the frozen model's own warnings


def test_a5_suppression_runs_on_the_models_own_warnings_before_any_union():
    over = pd.DataFrame(dict(customer_id=["C1"] * 5 + ["C2"],
                             month=pd.to_datetime(["2026-01-01", "2026-02-01", "2026-04-01", "2026-05-01", "2026-08-01", "2026-02-01"])))
    got = M().suppress3(over)
    assert [(r.customer_id, str(r.month.date())) for r in got.itertuples()] == [
        ("C1", "2026-01-01"), ("C1", "2026-04-01"), ("C1", "2026-08-01"), ("C2", "2026-02-01")]
    import inspect
    assert "s0" not in inspect.signature(M().model_warnings).parameters          # S0 never enters the model's own set


# ------------------------------------------------------------------ A6: outside the domain nothing is added
@pytest.mark.parametrize("name,reason", [
    ("team_v1", "first-release"),
    ("lab_healthy_s91001", "first-release"),
    ("p6v4_a_central_val7", "first-release"),
    ("p7fr_p6v4_e_central_test5", "bank E"),
    ("no_such_dataset", "not found"),
])
def test_a6_outside_the_domain_is_not_applicable_with_a_reason(name, reason, switch_on):
    if name != "no_such_dataset" and not (config.SYNTH / name).exists():
        pytest.skip(f"{name} not on this machine")
    d = M().domain(name)
    assert not d.applicable and reason in d.reason
    w = M().model_warnings(name)
    assert not w.applicable and w.reason == d.reason and w.warnings.empty


@needs_v4
def test_a6_a_column_not_delivered_is_not_applicable(switch_on, monkeypatch):
    real = M().features.table
    monkeypatch.setattr(M().features, "table", lambda n: real(n).drop(columns=["bal_mean_ratio"]))
    M().clear()                                                   # scores kept in memory by earlier tests
    try:
        w = M().model_warnings("p7fr_p6v4_a_central_test5")
        assert not w.applicable and "bal_mean_ratio" in w.reason and w.warnings.empty
    finally:
        M().clear()


def test_a6_without_lightgbm_it_refuses_clearly(switch_on, monkeypatch):
    import builtins
    real = builtins.__import__

    def no_lgb(name, *a, **k):
        if name == "lightgbm" or name.startswith("lightgbm."):
            raise ImportError("no lightgbm")
        return real(name, *a, **k)
    M().load_models.cache_clear()
    monkeypatch.setattr(builtins, "__import__", no_lgb)
    try:
        with pytest.raises(M().NotApplicable, match="lightgbm"):
            M().load_models()
    finally:
        monkeypatch.undo()
        M().load_models.cache_clear()


def test_a6_with_the_switch_off_nothing_is_computed(switch_off):
    w = M().model_warnings(IN_DOMAIN)
    assert not w.applicable and "off" in w.reason and w.warnings.empty


# ------------------------------------------------------------------ A7: a label, never a number
FORBIDDEN_KEYS = ("score", "prob", "threshold", "output", "raw", "confidence", "percent")


def _walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk(v, f"{path}.{k}")
            yield path + "." + k, k, None
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, None, x


def test_a7_the_labels_carry_no_number():
    lab = M().LABEL
    assert set(lab) == {"en", "ar"}
    assert lab["en"] == "Also flagged by the after-onset model (V2-G). Not evidence of cause."
    for text in lab.values():
        assert not any(ch.isdigit() for ch in text.replace("V2-G", "")) and "%" not in text


@needs_v4
def test_a7_a8_a9_switch_on_in_domain_adds_only_the_label(switch_on):
    from eval import s7_offprint as P
    d = P.capture(IN_DOMAIN, P.DATASETS[IN_DOMAIN])
    block = d["state"].pop("model_e2")                                       # the one added key
    for k in ("customers",):
        for row in d[k]["customers"]:
            row.pop("model_e2", None)
    for v in d["detail"].values():
        v.pop("model_e2", None)
    # A9: with the block removed, cases, concerns, events and actions are exactly the switch-off answers
    assert dict(answers=P.digest(d), n_customers_with_case=len(d["detail"]), n_events=d["state"].get("n_events")) == OFF["datasets"][IN_DOMAIN]
    assert block["applicable"] is True and block["label"] == M().LABEL
    assert block["warnings"], "the in-domain replay should reach model warnings by 2026-09-05"
    for path, key, val in _walk(block):
        if key is not None:
            assert not any(f in key.lower() for f in FORBIDDEN_KEYS), path
        if val is not None:
            assert not isinstance(val, float), f"a number on screen at {path}"
    ref = {tuple(x) for x in REF["datasets"][IN_DOMAIN]["warnings"]} if IN_DOMAIN in REF["datasets"] else None
    shown = {(w["customer_id"], w["data_month"]) for w in block["warnings"]}
    if ref is not None:
        assert shown <= ref                                                   # only revealed ones, none invented
        assert all(date.fromisoformat(w["assessed_on"]) <= date.fromisoformat(d["state"]["today"]) for w in block["warnings"])


@needs_v4
@pytest.mark.parametrize("name", ["team_v1", "lab_healthy_s91001"])
def test_a6_a9_switch_on_outside_the_domain_changes_nothing_but_the_note(name, switch_on):
    if not (config.SYNTH / name).exists():
        pytest.skip(f"{name} not on this machine")
    from eval import s7_offprint as P
    d = P.capture(name, P.DATASETS[name])
    block = d["state"].pop("model_e2")
    for row in d["customers"]["customers"]:
        assert "model_e2" not in row
    assert block == dict(applicable=False, reason=M().domain(name).reason.both(), label=M().LABEL, warnings=[])
    assert dict(answers=P.digest(d), n_customers_with_case=len(d["detail"]), n_events=d["state"].get("n_events")) == OFF["datasets"][name]


# ------------------------------------------------------------------ A8: never evidence of cause
NO_MODEL = ["diagnose.py", "evidence_types.py", "gate.py", "gate_s4.py", "agent.py", "investigate.py", "report.py", "tools.py",
            "playbook.py", "workflow.py", "detect.py", "pipeline.py", "missing_source.py", "team/concern.py", "team/tools.py",
            "live/engine.py", "live/lab.py", "ops/recommendations.py", "ops/service.py", "api/case_report.py", "api/story.py"]
ALLOWED_IMPORTERS = {"api/live_lab.py"}


def _imports_model(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any("model_e2" in a.name for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and ("model_e2" in (node.module or "") or any(a.name == "model_e2" for a in node.names)):
            return True
        if isinstance(node, (ast.Name, ast.Attribute, ast.Constant)) and "model_e2" in str(getattr(node, "id", getattr(node, "attr", getattr(node, "value", "")))):
            return True
    return False


def test_a8_reasoning_code_never_reads_the_model():
    w = config.ROOT / "washeej"
    for rel in NO_MODEL:
        assert not _imports_model(w / rel), f"{rel} reads the model"
    for p in (w / "llm").rglob("*.py"):
        assert not _imports_model(p), f"{p} reads the model"
    importers = {p.relative_to(w).as_posix() for p in w.rglob("*.py") if "model_e2" not in p.parts and _imports_model(p)}
    assert importers == ALLOWED_IMPORTERS


def test_a8_the_model_package_reads_no_answer_key_and_no_eval_code():
    pkg = config.ROOT / "washeej" / "model_e2"
    for p in pkg.rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert "hidden" not in src.replace("never reads hidden", "").replace("hidden/ is never", ""), p
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("eval"), f"{p} imports eval/"
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith("eval") for a in node.names), f"{p} imports eval/"


# ------------------------------------------------------------------ records (platform mode)
@needs_v4
def test_records_one_model_version_and_one_log_per_model_warning(tmp_path, switch_on):
    import sqlalchemy as sa
    from washeej.ops import db
    from washeej.ops.models import Customer, ModelVersion, PredictionLog, Sector
    url = "sqlite:///" + (tmp_path / "p.db").as_posix()
    db.upgrade(url)
    eng = db.make_engine(url)
    S = db.sessions(eng)
    name = "p7fr_p6v4_a_central_test5"
    ref = REF["datasets"][name]["warnings"]
    present = sorted({c for c, _ in ref})[:5]
    with S.begin() as s:
        sec = Sector(code="retail", name_en="Retail", name_ar="تجزئة", group_name="trade")
        s.add(sec)
        s.flush()
        for c in present:
            s.add(Customer(dataset=name, customer_ref=c, name=f"Synthetic {c}", sector_id=sec.id, size_band="small", rm_code="RM1"))
    with S.begin() as s:
        r1 = M().record(s, name)
    with S.begin() as s:
        r2 = M().record(s, name)                                                # a rerun adds nothing
    with S() as s:
        assert s.scalar(sa.select(sa.func.count()).select_from(ModelVersion)) == 1
        logs = s.scalars(sa.select(PredictionLog)).all()
        mv = s.scalars(sa.select(ModelVersion)).one()
    n = sum(1 for c, _ in ref if c in present)
    assert r1["logged"] == n and r2["logged"] == 0 and r1["skipped_not_in_database"] == len(ref) - n
    assert len(logs) == n and all(l.flagged and l.output >= l.threshold for l in logs)
    assert mv.name == "E2-V2" and mv.version == "V2-G" and mv.synthetic_only
    assert mv.file_sha256 == {Path(M().spec()["banks"][b]["full"]["model_file"]).name: REF["model_sha256"][b] for b in "abcd"}
    eng.dispose()

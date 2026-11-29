"""The live simulation lab: dataset checks, record-by-record replay, the unchanged detector, no answer key. SYNTHETIC DATA."""
import builtins
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from washeej import config
from washeej.live import sources
from washeej.live.lab import SRC, LabEngine, LabRunner
from washeej.team.context import TeamContext

HAS_V1 = (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists()
needs_v1 = pytest.mark.skipif(not HAS_V1, reason="team_v1 not loaded")


# ------------------------------------------------------------------------------------------------ dataset checks
def tiny(months=8, customers=3) -> dict:
    ids = [f"C{i}" for i in range(customers)]
    mo = pd.DataFrame([dict(customer_id=c, month=m, **{f: 1000.0 + i for f in sources.MONTHLY_FIGURES})
                       for i, c in enumerate(ids) for m in pd.date_range("2025-01-01", periods=months, freq="MS")])
    return dict(customers=pd.DataFrame(dict(customer_id=ids, sector="retail")), monthly=mo,
                events=pd.DataFrame(dict(event_id=["E1"], customer_id=["C0"], event_date=["2025-03-04"], text_ar=["شكوى"])),
                products=pd.DataFrame(dict(customer_id=["C0"], product_code=["PAYROLL"], open_date=["2024-01-01"])), coverage=None)


def test_a_clean_dataset_passes_and_nothing_is_filled_with_zero():
    f = tiny()
    f["monthly"].loc[3, "payroll_amount"] = np.nan
    out, rep = sources.check(f, "t")
    assert rep.compatible and out is not None
    assert np.isnan(out["monthly"].payroll_amount.iloc[3]) and (out["monthly"].payroll_amount.fillna(-1) != 0).all()
    assert any("missing values kept as unknown" in w for w in rep.warnings)
    assert any("feed completeness not recorded" in w for w in rep.warnings)


def test_missing_required_columns_or_core_figures_are_refused_with_the_reason():
    f = tiny()
    f["monthly"] = f["monthly"].drop(columns=["month"])
    assert sources.check(f, "t")[1].errors == ["monthly: required column(s) missing: month"]
    f = tiny()
    f["monthly"] = f["monthly"].drop(columns=["inflow_amount"])
    out, rep = sources.check(f, "t")
    assert out is None and "inflow_amount" in rep.errors[0]
    f = tiny()
    f["monthly"] = f["monthly"].drop(columns=["digital_logins"])          # optional figure: used, reported, left unknown
    out, rep = sources.check(f, "t")
    assert out is not None and out["monthly"].digital_logins.isna().all()


def test_duplicates_bad_dates_orphans_and_aliases_are_reported():
    f = tiny()
    mo = f["monthly"]
    mo = pd.concat([mo, mo.iloc[[0]]], ignore_index=True)
    mo["month"] = mo.month.astype(str)
    mo.loc[1, "month"] = "not a date"
    mo.loc[2, "month"] = "2025-03-15"                                       # moved to the month start
    mo = pd.concat([mo, mo.iloc[[4]].assign(customer_id="ZZ")], ignore_index=True)
    f["monthly"] = mo.rename(columns={"customer_id": "client_id"})
    out, rep = sources.check(f, "t")
    text = " | ".join(rep.warnings + rep.fixes)
    assert "client_id -> customer_id" in text and "not dates" in text and "moved to the first day" in text
    assert "duplicate customer-month" in text and "not in the customer table" in text
    assert not out["monthly"].duplicated(["customer_id", "month"]).any()


def test_the_transaction_layout_is_listed_as_not_supported_with_the_reason():
    names = {d["name"]: d for d in sources.discover()}
    if "dev" in names:
        assert names["dev"]["compatible"] is False and "weekly batch pipeline" in names["dev"]["reason"]
        assert sources.load("dev")[0] is None
    with pytest.raises(ValueError):
        sources.folder("../team_v1")


# ------------------------------------------------------------------------------------------------ the replay
HIDDEN_OPENED = []


@pytest.fixture(scope="module")
def full():
    """One complete replay of team_v1 with every file reader watched for the answer key."""
    real_open, real_pd, real_tbl = builtins.open, pd.read_parquet, pq.read_table

    def watch(fn):
        def inner(path, *a, **k):
            if "hidden" in str(path).replace("\\", "/").split("/")[-2:][0] or "_hidden" in str(path):
                HIDDEN_OPENED.append(str(path))
            return fn(path, *a, **k)
        return inner
    builtins.open, pd.read_parquet, pq.read_table = watch(real_open), watch(real_pd), watch(real_tbl)
    try:
        e = LabEngine("team_v1")
        e.run_until()
        seen = len(HIDDEN_OPENED)
        pd.read_parquet(config.SYNTH / "team_v1" / "hidden" / "truth_hidden.parquet")      # the watch itself works
        assert len(HIDDEN_OPENED) > seen and "truth_hidden" in HIDDEN_OPENED[-1]
        del HIDDEN_OPENED[seen:]
    finally:
        builtins.open, pd.read_parquet, pq.read_table = real_open, real_pd, real_tbl
    return e


@needs_v1
def test_the_replay_never_opens_the_answer_key(full):
    assert full.finished and HIDDEN_OPENED == []


@needs_v1
def test_full_replay_finds_exactly_what_the_batch_detector_finds(full):
    batch = TeamContext.load("team_v1")
    assert {a.alert_id for a in batch.alerts} == set(full.alerts)
    assert full.stats["processing_errors"] == 0 and full.stats["records_processed"] == full.n_records
    assert full.stats["detection_runs"] == full.source["monthly"].month.nunique() == full.stats["future_checks"]


@needs_v1
def test_records_arrive_in_time_order_and_every_one_is_counted(full):
    assert (np.diff(full.q_day) >= 0).all()
    assert sum(full.by_source.values()) == full.n_records
    days = [e.sim_date for e in full.events]
    assert days == sorted(days)


@needs_v1
def test_one_step_is_one_record_and_detection_waits_for_the_whole_month():
    e = LabEngine("team_v1", end="2025-03-05")
    first = e.step_record()
    assert [x.type for x in first] == ["record.interaction"] and e.pos == 1 and e.stats["records_processed"] == 1
    e.step_month()
    assert e.stats["detection_runs"] == 1 and e.ctx.monthly.month.max() == pd.Timestamp("2024-11-01")
    assert e.ctx.events.event_date.max() <= e.today                    # nothing later reached the detector


@needs_v1
def test_file_order_does_not_change_the_replay():
    frames, feeds, rep = sources.load("team_v1")
    shuffled = {k: (v.sample(frac=1, random_state=7).reset_index(drop=True) if isinstance(v, pd.DataFrame) else v) for k, v in frames.items()}
    a = LabEngine("team_v1", end="2025-06-05", loaded=(frames, feeds, rep))
    b = LabEngine("team_v1", end="2025-06-05", loaded=(shuffled, feeds, rep))

    def key(e, pos):
        name, i = SRC[e.q_src[pos]], int(e.q_idx[pos])
        f = {"interaction": e.source["events"], "monthly": e.source["monthly"], "closure": e.source["products"]}.get(name)
        return (name, int(e.q_day[pos])) + (() if f is None else (str(f.customer_id.iloc[i]), str(f.iloc[i].get("event_id", ""))))
    assert [key(a, p) for p in range(len(a.q_src))] == [key(b, p) for p in range(len(b.q_src))]
    a.run_until()
    b.run_until()
    assert set(a.alerts) == set(b.alerts)


@needs_v1
def test_two_runs_give_the_same_events():
    runs = []
    for _ in range(2):
        e = LabEngine("team_v1", end="2025-07-05")
        e.run_until()
        runs.append([(x.type, x.customer_id, x.case_id, x.data_date) for x in e.events])
    assert runs[0] == runs[1]


@needs_v1
def test_a_case_that_gets_new_evidence_is_updated_not_duplicated(full):
    updates = [x for x in full.events if x.type == "case.updated"]
    assert full.stats["cases_updated"] > 0
    for u in updates:
        assert u.data["previous_case"] in full.cases and u.case_id in full.cases and u.data["direction"] in ("raised", "lowered", "unchanged", "changed")
    c = full.customer(updates[-1].customer_id)
    assert c["thread"]["case_id"] == updates[-1].case_id and len(c["timeline"]) >= 1 and c["series"]


@needs_v1
def test_pause_resume_reset_and_completion():
    import time
    r = LabRunner()
    r.load("team_v1", start="2026-06-01")
    r.speed("record", 50)
    r.start()
    time.sleep(0.5)
    r.pause()
    st = r.state()
    assert st["status"] == "paused" and 0 < st["position"] < st["total"]
    r.speed("day", 0)
    r.start()
    for _ in range(600):
        if not r.running:
            break
        time.sleep(0.1)
    assert r.state()["status"] == "completed"
    r.reset()
    assert r.state()["position"] == 0 and r.state()["status"] == "ready"


@needs_v1
def test_evaluation_only_reads_the_answer_key_after_the_run(full, tmp_path, monkeypatch):
    from eval.live_eval import evaluate
    monkeypatch.setattr(config, "RESULTS", tmp_path)
    res = evaluate(full)
    assert res["answer_key"] and res["customers"] == 120 and 0 <= res["healthy_with_rm_case"] <= 1
    assert json.loads((tmp_path / "live_lab" / f"{full.run_id}.json").read_text(encoding="utf-8"))["dataset"] == "team_v1"


# ------------------------------------------------------------------------------------------------ API, access, import
@pytest.fixture
def api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from washeej.api import live_lab, server
    monkeypatch.setattr(live_lab, "LABS", live_lab.LabSessions(limit=2))
    return TestClient(server.app), tmp_path


def csv(df):
    return df.to_csv(index=False)


def test_import_checks_before_writing_and_never_overwrites(api, monkeypatch):
    c, tmp = api
    monkeypatch.setattr(config, "SYNTH", tmp)
    f = tiny()
    good = dict(customers=csv(f["customers"]), monthly=csv(f["monthly"]), events=csv(f["events"]), products=csv(f["products"]))
    assert c.post("/api/live/import", json=dict(name="../evil", files=good)).status_code == 400
    assert c.post("/api/live/import", json=dict(name="x", files=dict(customers=good["customers"]))).status_code == 400
    bad = c.post("/api/live/import", json=dict(name="bad", files=dict(good, monthly=csv(f["monthly"].drop(columns=["month"])))))
    assert bad.status_code == 422 and "month" in bad.json()["report"]["errors"][0] and not (tmp / "imported_bad").exists()
    ok = c.post("/api/live/import", json=dict(name="mine", files=good))
    assert ok.status_code == 200 and (tmp / "imported_mine" / "public" / "monthly.parquet").exists()
    assert not (tmp / "imported_mine" / "hidden").exists()
    assert c.post("/api/live/import", json=dict(name="mine", files=good)).status_code == 409
    listed = {d["name"]: d for d in c.get("/api/live/datasets").json()["datasets"]}
    assert listed["imported_mine"]["imported"] and not listed["imported_mine"]["has_answer_key"]


@needs_v1
def test_evaluation_waits_for_the_end_of_the_replay(api):
    c, _ = api
    assert c.post("/api/live/control", json=dict(action="load", dataset="team_v1")).status_code == 200
    assert c.get("/api/live/evaluation").status_code == 409
    assert c.post("/api/live/control", json=dict(action="load", dataset="no_such")).status_code == 404

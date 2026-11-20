"""Phase B acceptance tests: the RM case report (payload behind the printable page and the PDF). SYNTHETIC DATA.

The report must (1) carry the synthetic label, (2) use nothing dated after the case's data cut-off,
(3) take every figure from detector or evidence results (no new numbers), (4) cover the agreed sections,
(5) carry a stable fingerprint, and (6) fall back cleanly when no local browser engine can print the PDF.
"""
import re

import pandas as pd
import pytest

from washeej import config

pytestmark = pytest.mark.skipif(not (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists(),
                                reason="team_v1 not loaded (python -m washeej.team.load)")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.workflow import DecisionLog
    server.SIM.load("team_v1")
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("rep") / "decisions.jsonl")
    c = TestClient(server.app)
    c.post("/api/sim/control", json={"action": "load", "dataset": "team_v1"})
    c.post("/api/sim/control", json={"action": "run_to", "until": "2026-06-02"})
    return c


@pytest.fixture(scope="module")
def case_ids(client):
    rows = client.get("/api/cases").json()["cases"]
    warn = [r["case_id"] for r in rows if r["concern"] in ("early_warning", "high_priority")]
    other = [r["case_id"] for r in rows if r["concern"] in ("inconclusive", "contextual_change", "monitor")]
    assert warn and other
    return warn[:3] + other[:2]


def test_report_has_every_section_and_the_synthetic_label(client, case_ids):
    r = client.get(f"/api/cases/{case_ids[0]}/report").json()
    assert "SYNTHETIC" in r["label"]
    for k in ("customer", "summary", "figures", "timeline", "events", "evidence", "explanations", "questions",
              "uncertainty", "recommendation", "decision", "method", "fingerprint"):
        assert k in r, k
    assert {"supports", "against", "missing"} <= set(r["evidence"])
    assert len(r["explanations"]) == 8
    assert len(r["questions"]) == 10 and r["method"]["questions_checked"] is True
    assert r["recommendation"]["steps"] and r["summary"]["action_title"]
    assert r["method"]["gate_passed"] is True and r["method"]["written_by"] == "template"


def test_report_uses_nothing_after_the_data_cutoff(client, case_ids):
    for cid in case_ids:
        r = client.get(f"/api/cases/{cid}/report").json()
        cutoff = pd.Timestamp(r["method"]["data_cutoff"])
        month = cutoff.to_period("M").to_timestamp()
        for s in r["timeline"]:
            assert all(pd.Timestamp(p["month"]) <= month for p in s["points"]), (cid, s["measure"])
        assert all(pd.Timestamp(ev["date"]) <= cutoff for ev in r["events"]), cid
        assert all(pd.Timestamp(m) <= month for m in r["uncertainty"]["months_not_received"])


def test_report_figures_come_from_the_detector_and_evidence(client, case_ids):
    from washeej.api import server
    for cid in case_ids:
        r = client.get(f"/api/cases/{cid}/report").json()
        a = server.SIM.engine.alerts[cid]
        assert [(f["measure"], f["actual_sar"], f["expected_sar"], f["change_pct"]) for f in r["figures"]] == \
               [(m.measure, m.actual_sar, m.expected_sar, m.change_pct) for m in a.measures]
        ids = {e.evidence_id for e in server.SIM.engine.investigations[cid].diagnosis.evidence}
        for grp in ("supports", "against"):
            assert all(e["evidence_id"] in ids for e in r["evidence"][grp])


def test_fingerprint_is_stable_and_changes_with_the_case(client, case_ids):
    a1 = client.get(f"/api/cases/{case_ids[0]}/report").json()["fingerprint"]
    a2 = client.get(f"/api/cases/{case_ids[0]}/report").json()["fingerprint"]
    b = client.get(f"/api/cases/{case_ids[1]}/report").json()["fingerprint"]
    assert re.fullmatch(r"[0-9a-f]{64}", a1) and a1 == a2 and a1 != b


def test_unknown_case_is_404(client):
    assert client.get("/api/cases/NOPE-1/report").status_code == 404
    assert client.get("/api/cases/NOPE-1/report.pdf").status_code == 404


def test_pdf_falls_back_when_no_local_browser_engine(client, case_ids, monkeypatch):
    monkeypatch.setenv("WASHEEJ_PDF_BROWSER", "none")
    r = client.get(f"/api/cases/{case_ids[0]}/report.pdf?lang=en")
    assert r.status_code == 503 and "print" in r.json()["detail"].lower()


def test_browser_flags_keep_the_print_engine_offline():
    from washeej.api.case_report import browser_args
    args = browser_args("http://127.0.0.1:8600/cases/X/report?lang=en&print=1", "out.pdf", "profile")
    joined = " ".join(args)
    assert "--headless" in joined and "--disable-background-networking" in joined
    assert "MAP * ~NOTFOUND" in joined and "EXCLUDE 127.0.0.1" in joined     # no host other than this machine resolves
    assert "--no-pdf-header-footer" in joined
    with pytest.raises(ValueError):
        browser_args("http://example.com/cases/X/report", "out.pdf", "profile")

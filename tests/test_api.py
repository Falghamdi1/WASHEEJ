"""End-to-end through the API the frontend uses: control the simulation, read the shared state, open a case,
record a decision, and receive real engine events over SSE. SYNTHETIC DATA."""
import json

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
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("api") / "decisions.jsonl")   # never touch the demo log
    return TestClient(server.app)


def test_simulation_controls_and_shared_state(client):
    s = client.post("/api/sim/control", json={"action": "load", "dataset": "team_v1"}).json()
    assert s["status"] == "ready" and s["stats"]["records_processed"] == 0
    s = client.post("/api/sim/control", json={"action": "step", "days": 3}).json()
    assert s["today"] > s["start"] and s["status"] == "paused"
    s = client.post("/api/sim/control", json={"action": "run_to", "until": "2025-12-02"}).json()
    assert s["last_delivered_month"] == "2025-11-01"
    ov = client.get("/api/overview").json()
    cases = client.get("/api/cases").json()["cases"]
    assert ov["cases"] == len(cases) > 0
    assert all(c["data_month"] <= "2025-11-30" for c in cases)                 # nothing from the future


def test_case_detail_answers_the_ten_questions_and_records_a_decision(client):
    cases = client.get("/api/cases?concern=early_warning,high_priority").json()["cases"]
    assert cases
    d = client.get(f"/api/cases/{cases[0]['case_id']}").json()
    assert d["gate"]["passed"] and d["assessment"]["questions_checked"]
    assert len(d["assessment"]["questions"]) == 10 and len(d["assessment"]["explanations"]) == 8
    assert all(p["month"] <= d["alert"]["as_of"] for p in d["series"])          # chart stops at the case month
    r = client.post(f"/api/cases/{cases[0]['case_id']}/decision", json={"decision": "approve", "reason": "evidence_convincing", "rm_id": "RM-001"})
    assert r.status_code == 200 and len(r.json()["report_sha256"]) == 64
    bad = client.post(f"/api/cases/{cases[0]['case_id']}/decision", json={"decision": "dismiss", "reason": "evidence_convincing"})
    assert bad.status_code == 400


def test_unknown_or_future_case_is_refused(client):
    assert client.get("/api/cases/ALM-99999").status_code == 404


def test_sse_stream_carries_real_engine_events(client):
    seen = []
    with client.stream("GET", "/api/stream?after=0") as r:
        for line in r.iter_lines():
            if line.startswith("data:") and '"seq"' in line:
                seen.append(json.loads(line[5:]))
            if len(seen) >= 5:
                break
    assert [e["seq"] for e in seen] == sorted(e["seq"] for e in seen)
    assert seen[0]["type"] == "sim.reset" and all("sim_date" in e for e in seen)


def test_timeline_labels_monthly_records_as_aggregates(client):
    t = client.get("/api/timeline/2025-11-01").json()
    assert t["snapshot"]["rows"] > 0 and "no daily financial records" in t["snapshot"]["note"]

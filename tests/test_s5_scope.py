"""Stage 5 slice e: the customer view separates product-level from relationship-wide change (docs/program/19_Stage5_Plan.md,
row e). SYNTHETIC DATA.

Accept when: the customer view shows the engine's scope for each case (`single_product`, `multi_product`,
`relationship_wide`) and which playbook action that scope chose (PB-DET-02 or PB-DET-01), with the past actions, decisions
and outcomes in one place; it computes nothing new (every figure comes from stored evidence or engine output).

Two sources, nothing derived:
- every engine case row (`/api/cases`, the customer profile) carries the engine's own `scope` (its diagnosis), so cases the
  platform never stored (not open) have one too;
- `/api/ops/customers/<ref>/cases` (slice d) adds, for stored cases, the stored investigation's verdict and scope, the stored
  recommendation (action id and title), the RM's decision (with the final action when it changed) and the case's actions.
Scope chooses the action only for deterioration; for the other verdicts the verdict does, and the screen says so.
"""
import re
from pathlib import Path

import pytest

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, platform_url, seeded

pytest.importorskip("sqlalchemy")

from washeej.ops import recommendations as R, service                      # noqa: E402
from washeej.ops.models import SCOPES, Case, Detection, Investigation, User  # noqa: E402
from washeej.playbook import default_action                                 # noqa: E402
from washeej.schemas import Verdict                                         # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "src"
OPS_KEYS = {"case_id", "data_month", "concern", "status", "closed_at", "resolution", "explanation",       # slice d
            "verdict", "scope", "action_id", "action_title", "rm_decision", "actions"}                   # slice e


@pytest.fixture
def world(tmp_path):
    engine, Session = seeded(platform_url(tmp_path))
    s = Session()
    service.sync_cases(s, engine_state())
    s.commit()
    yield s
    s.close()
    engine.dispose()


# ------------------------------------------------------------------------------------------------ engine output
@needs_data
def test_the_synthetic_data_holds_both_deterioration_scopes():
    """Otherwise the scope-to-action checks below would prove nothing."""
    e = engine_state()
    det = {e.investigations[k].diagnosis.scope for k, c in e.cases.items() if c.verdict == "deterioration"}
    assert {"single_product", "multi_product"} <= det


@needs_data
def test_every_engine_case_row_carries_the_engines_own_scope():
    from washeej.api import core, server
    saved = server.SIM.engine
    server.SIM.engine = engine_state()
    try:
        rows = core._case_rows()
    finally:
        server.SIM.engine = saved
    e = engine_state()
    assert rows and all(r["scope"] == e.investigations[r["case_id"]].diagnosis.scope for r in rows)
    assert {r["scope"] for r in rows} <= set(SCOPES)
    for r in rows:                                    # the engine's action follows its own rule; nothing is re-chosen here
        if r["verdict"] == "deterioration":
            assert r["action_id"] == default_action(Verdict.DETERIORATION, r["scope"])


# ------------------------------------------------------------------------------------------------ stored cases
@needs_data
def test_stored_scope_and_action_are_the_stored_investigation_and_recommendation(world):
    seen = set()
    for case in world.query(Case):
        rec = R.current(world, case)
        inv = world.get(Investigation, rec.investigation_id)
        seen.add((inv.verdict, inv.scope, rec.action_id))
        if inv.verdict == "deterioration":
            assert rec.action_id == default_action(Verdict.DETERIORATION, inv.scope)
    assert ("deterioration", "single_product", "PB-DET-02") in seen and ("deterioration", "multi_product", "PB-DET-01") in seen


@needs_data
def test_the_customer_cases_route_shows_scope_action_decision_and_actions(tmp_path):
    from fastapi.testclient import TestClient

    from washeej.api import server
    from washeej.ops import web
    from washeej.ops.models import Customer
    from washeej.workflow import DecisionLog
    url = platform_url(tmp_path)
    engine, _ = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path / "decisions.jsonl")
    plat = web.enable(server.app, server.SIM, url)
    try:
        plat.sync()
        with plat.Session() as s:
            case = next(c for c in s.query(Case).order_by(Case.id) if c.verdict == "deterioration" and c.concern == "monitor")
            det = s.get(Detection, case.detection_id)
            ref, rm = det.alert_ref, s.get(User, case.rm_user_id).email.split("@")[0]
            cust = s.get(Customer, det.customer_id).customer_ref
            inv = s.get(Investigation, R.current(s, case).investigation_id)
            stored = dict(verdict=inv.verdict, scope=inv.scope, action_id=R.current(s, case).action_id)

        def client(handle):
            c = TestClient(server.app, base_url="http://testserver")
            assert c.post("/api/auth/login", json={"email": f"{handle}@washeej.example", "password": PASSWORD}).status_code == 200
            return c
        rmc = client(rm)
        other = "PB-DET-01" if stored["action_id"] == "PB-DET-02" else "PB-DET-02"
        assert rmc.post(f"/api/cases/{ref}/decision", json={"decision": "edit", "action_id": other,
                                                             "reason": "action_adjusted"}).status_code == 200
        assert rmc.post(f"/api/ops/cases/{ref}/start_review", json={}).status_code == 200
        assert rmc.post(f"/api/ops/cases/{ref}/actions", json={"type": "request_information", "notes": "x"}).status_code == 200

        rows = rmc.get(f"/api/ops/customers/{cust}/cases").json()
        assert rows["synthetic"] is True
        mine = next(c for c in rows["cases"] if c["case_id"] == ref)
        assert {k: mine[k] for k in stored} == stored                      # the stored values, nothing re-derived
        assert mine["action_title"] and mine["rm_decision"]["final_action_id"] == other and mine["rm_decision"]["action_changed"]
        assert [a["type"] for a in mine["actions"]] == ["request_information"]
        ar = rows["_i18n"]["ar"]                                           # the playbook titles come with their Arabic
        assert ar.get(mine["action_title"]) and ar.get(mine["rm_decision"]["final_action_title"])
        notes = {c["explanation"] for c in rows["cases"]} | {a["outcome"] for c in rows["cases"] for a in c["actions"]}
        assert not (notes - {""}) & set(ar)                                # people's notes are never run through the map
        assert set(mine["actions"][0]) == {"type", "status", "due_on", "completed_at", "outcome"}
        engine_rows = {r["case_id"]: r for r in rmc.get(f"/api/customers/{cust}").json()["cases"]}
        for c in rows["cases"]:
            assert set(c) == OPS_KEYS
            assert not any("sar" in k.lower() or "amount" in k.lower() for k in c)
            assert c["scope"] == engine_rows[c["case_id"]]["scope"]       # the stored scope is the engine's
        outsider = client("junior.logistics")
        assert outsider.get(f"/api/ops/customers/{cust}/cases").status_code == 404
    finally:
        web.disable(server.app)
        server.SIM.engine, server.SIM.decisions = saved


# ------------------------------------------------------------------------------------------------ web
def test_every_scope_has_english_and_arabic_labels():
    text = (WEB / "plain.ts").read_text(encoding="utf-8")
    labels = {k: (en, ar) for k, en, ar in re.findall(r"\b(single_product|multi_product|relationship_wide): \['([^']+)', '([^']+)'\]", text)}
    assert set(labels) == set(SCOPES[:3]) and all(en and ar for en, ar in labels.values())


def test_the_customer_view_shows_scope_and_says_what_chose_the_action():
    page = (WEB / "pages" / "CustomerView.tsx").read_text(encoding="utf-8")
    assert "k.scope" in page
    assert not re.search(r"['\"`]PB-[A-Z]{3}-\d", page)               # the web never picks a playbook action itself
    assert "deterioration" in page                                  # scope chooses the action only for this verdict
    for line in page.splitlines():                                  # no amount beside scope or the action trail
        if "scope" in line or "rm_decision" in line or "trail" in line:
            assert not re.search(r"fmtSAR|SAR|ريال|priority_sar|shortfall_sar", line), line

"""Who owns the next step, who an action can be given to, and the report download in platform mode. SYNTHETIC DATA."""
import time

import pytest

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, seeded, platform_url

pytest.importorskip("sqlalchemy")

from washeej.ops.models import Case, Detection, User                                   # noqa: E402

pytestmark = needs_data


@pytest.fixture(scope="module")
def platform(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.ops import web
    from washeej.workflow import DecisionLog
    url = platform_url(tmp_path_factory.mktemp("ops_refine"))
    engine, _ = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("ops_refine_dec") / "decisions.jsonl")
    plat = web.enable(server.app, server.SIM, url)
    plat.sync()
    with plat.Session() as s:
        case = (s.query(Case).join(User, Case.assignee_id == User.id).filter(User.email == "junior.food@washeej.example")
                .order_by(Case.id).first())
        manager = s.get(User, case.rm_user_id).email.split("@")[0]
        ref = s.get(Detection, case.detection_id).alert_ref
        other = next(s.get(Detection, c.detection_id).alert_ref for c in s.query(Case).filter(Case.rm_user_id != case.rm_user_id))

    def client(handle):
        c = TestClient(server.app, base_url="http://testserver")
        assert c.post("/api/auth/login", json={"email": f"{handle}@washeej.example", "password": PASSWORD}).status_code == 200
        return c

    yield dict(case=ref, other=other, junior=client("junior.food"), rm=client(manager), supervisor=client("supervisor"),
               analyst=client("analyst"), server=server, client=client)
    web.disable(server.app)
    server.SIM.engine, server.SIM.decisions = saved


def workflow(p, who="rm", case=None):
    return p[who].get(f"/api/ops/cases/{case or p['case']}").json()


def step(p, who, name, **body):
    r = p[who].post(f"/api/ops/cases/{p['case']}/{name}", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_every_state_names_one_next_step_and_who_owns_it(platform):
    w = workflow(platform)
    assert w["next"]["step"] == "review" and w["next"]["who"] == w["assignee"] and w["contact"] == "none"
    w = step(platform, "junior", "start_review")
    assert w["next"]["step"] == "escalate_or_finish" and w["next"]["who"] == w["assignee"]
    w = step(platform, "junior", "escalate", note="Evidence looks strong")
    assert w["next"]["step"] == "accept" and w["next"]["who"] == w["manager"] and w["raised_by"] == w["assignee"]
    w = step(platform, "rm", "accept")
    assert w["next"]["step"] == "choose_action" and w["next"]["mine"]
    r = platform["rm"].post(f"/api/ops/cases/{platform['case']}/actions", json={"type": "contact_customer", "due_on": "2026-02-01"})
    w = r.json()
    assert w["next"]["step"] == "carry_out" and w["next"]["action"] == "contact_customer" and w["contact"] == "pending"
    assert w["actions"][-1]["due_on"] == "2026-02-01"
    action = w["actions"][-1]["id"]
    platform["rm"].post(f"/api/ops/actions/{action}", json={"status": "in_progress"})
    w = platform["rm"].post(f"/api/ops/actions/{action}", json={"status": "done", "outcome": "Spoke with the customer"}).json()
    assert w["contact"] == "done" and w["next"]["step"] == "close_or_follow_up" and w["outcome"] == "Spoke with the customer"
    w = step(platform, "rm", "close", note="Reviewed, no further action", resolution="no_action_needed")   # slice d: an outcome
    assert w["next"]["step"] == "approve_or_refuse" and w["approval"]["kind"] == "close"   # Stage 5 slice c: this case is early_warning, so closing it waits for a supervisor
    w = step(platform, "supervisor", "approve")
    assert w["next"] is None and w["outcome"] == "Reviewed, no further action"


def test_the_queue_says_whose_turn_it_is(platform):
    rows = platform["rm"].get("/api/ops/queue").json()["cases"]
    assert rows and all("next" in r for r in rows)
    closed = [r for r in rows if r["case_id"] == platform["case"]][0]
    assert closed["next"] is None


def test_owners_offered_for_an_action_can_all_see_the_case(platform):
    w = workflow(platform, "rm")
    names = {o["name"] for o in w["owners"]}
    assert w["manager"] in names and any("supervisor" in n.lower() for n in names)
    assert not any("Junior" in n or "analyst" in n.lower() for n in names)
    assert workflow(platform, "junior")["owners"] == []                       # a junior does not assign work


# ------------------------------------------------------------------------------------------------ report download
def test_the_pdf_renderer_gets_a_short_lived_link_for_this_case_only(platform, monkeypatch):
    from washeej.api import case_report
    seen = {}

    def fake(base_url, case_id, lang="en", timeout=90, token=None):
        seen.update(case=case_id, token=token)
        return b"%PDF-1.4 fake"

    monkeypatch.setattr(case_report, "render_pdf", fake)
    r = platform["rm"].get(f"/api/cases/{platform['case']}/report.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and seen["token"]
    token, case = seen["token"], platform["case"]

    from fastapi.testclient import TestClient
    anon = TestClient(platform["server"].app, base_url="http://testserver", client=("127.0.0.1", 50000))
    assert anon.get(f"/api/cases/{case}/report?print_token={token}").status_code == 200
    assert anon.get(f"/cases/{case}/report?print_token={token}").status_code == 200
    # nothing else opens with it: another case, the case itself, lists, writes, or as a sign-in cookie
    for path in (f"/api/cases/{platform['other']}/report?print_token={token}", f"/api/cases/{case}?print_token={token}",
                 f"/api/cases?print_token={token}", f"/api/ops/me?print_token={token}"):
        assert anon.get(path).status_code == 401, path
    assert anon.post(f"/api/cases/{case}/decision?print_token={token}", json={}).status_code == 401
    anon.cookies.set("wj_session", token)
    assert anon.get("/api/cases").status_code == 401
    remote = TestClient(platform["server"].app, base_url="http://testserver", client=("10.0.0.9", 50000))
    assert remote.get(f"/api/cases/{case}/report?print_token={token}").status_code == 401   # this machine only


def test_a_print_link_expires_and_a_forged_one_is_refused(platform, monkeypatch):
    from fastapi.testclient import TestClient
    auth = platform["server"].app.state.auth
    case = platform["case"]
    anon = TestClient(platform["server"].app, base_url="http://testserver", client=("127.0.0.1", 50000))
    expired = auth.sign(dict(u="rm001@washeej.example", p=case, exp=int(time.time()) - 5))
    forged = expired[:-4] + "AAAA"
    for token in (expired, forged, "x.y"):
        assert anon.get(f"/api/cases/{case}/report?print_token={token}").status_code == 401


def test_a_print_link_cannot_widen_what_its_user_sees(platform):
    from fastapi.testclient import TestClient
    auth = platform["server"].app.state.auth
    anon = TestClient(platform["server"].app, base_url="http://testserver", client=("127.0.0.1", 50000))
    for email in ("admin@washeej.example", "nobody@washeej.example"):
        token = auth.sign(dict(u=email, p=platform["case"], exp=int(time.time()) + 60))
        assert anon.get(f"/api/cases/{platform['case']}/report?print_token={token}").status_code in (401, 404)


def test_the_pdf_of_a_case_outside_scope_is_still_not_found(platform):
    assert platform["rm"].get(f"/api/cases/{platform['other']}/report.pdf").status_code == 404

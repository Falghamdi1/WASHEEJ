"""Authorization on the backend: each role against each route, inside and outside its scope. SYNTHETIC DATA.

With platform mode off, the API behaves as before (tests/test_api.py covers that unchanged)."""
import json

import pytest

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, seeded, sqlite_url

pytest.importorskip("sqlalchemy")

from washeej.ops.models import AuditEntry, Case, Contact, Customer, Detection, Notification, User        # noqa: E402

pytestmark = needs_data
ROLES = {"admin": "admin", "supervisor": "supervisor", "analyst": "analyst", "junior": "junior.food", "rm": None}


@pytest.fixture(scope="module")
def platform(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.ops import db, web
    from washeej.workflow import DecisionLog
    url = sqlite_url(tmp_path_factory.mktemp("ops_api"))
    engine, Session = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("ops_dec") / "decisions.jsonl")     # never the demo log
    plat = web.enable(server.app, server.SIM, url)

    with plat.Session.begin() as s:
        from washeej.ops import service
        service.sync_cases(s, server.SIM.engine)
        case = (s.query(Case).join(Detection, Case.detection_id == Detection.id).join(Customer, Detection.customer_id == Customer.id)
                .join(User, Case.assignee_id == User.id).filter(User.email == "junior.food@washeej.example").order_by(Case.id).first())
        manager = s.get(User, case.rm_user_id).email.split("@")[0]
        det = s.get(Detection, case.detection_id)
        inside = (det.alert_ref, s.get(Customer, det.customer_id).customer_ref)
        mgr_codes = {c.rm_code for c in s.query(Customer).filter(Customer.customer_ref == inside[1])}
        other = (s.query(Detection, Customer).join(Customer, Detection.customer_id == Customer.id)
                 .filter(Customer.rm_code.notin_(mgr_codes)).filter(Customer.customer_ref != inside[1]).all())
        sectors = {r.code for r in s.execute(__import__("sqlalchemy").text("select code from sectors where code in ('food_restaurants','retail')"))}
        assert sectors
        food_or_retail = {x[0] for x in s.execute(__import__("sqlalchemy").text(
            "select c.customer_ref from customers c join sectors s on s.id = c.sector_id where s.code in ('food_restaurants','retail')"))}
        outside = next((d.alert_ref, c.customer_ref) for d, c in other if c.customer_ref not in food_or_retail)

    clients = {}
    for role, handle in {**ROLES, "rm": manager}.items():
        c = TestClient(server.app, base_url="http://testserver")
        r = c.post("/api/auth/login", json={"email": f"{handle}@washeej.example", "password": PASSWORD})
        assert r.status_code == 200, (role, r.text)
        clients[role] = c
    clients["nobody"] = TestClient(server.app, base_url="http://testserver")
    yield dict(clients=clients, inside=inside, outside=outside, plat=plat, manager=manager)
    web.disable(server.app)
    server.SIM.engine, server.SIM.decisions = saved


def get(p, role, path):
    return p["clients"][role].get(path)


def post(p, role, path, body=None):
    return p["clients"][role].post(path, json=body or {})


# ------------------------------------------------------------------------------------------------ signed out
READS = ["/api/meta", "/api/state", "/api/cases", "/api/overview", "/api/customers", "/api/timeline/days", "/api/timeline/2025-11-01",
         "/api/evaluation", "/api/lab", "/api/ops/me", "/api/ops/queue", "/api/ops/notifications", "/api/ops/admin/users",
         "/api/ops/admin/audit", "/api/runtime"]


@pytest.mark.parametrize("path", READS)
def test_signed_out_gets_nothing(platform, path):
    assert get(platform, "nobody", path).status_code == 401


def test_the_demo_session_is_refused_in_platform_mode(platform):
    assert post(platform, "nobody", "/api/auth/demo").status_code == 403


# ------------------------------------------------------------------------------------------------ one case, every role
@pytest.mark.parametrize("path", ["/api/cases/{case}", "/api/cases/{case}/report", "/api/ops/cases/{case}"])
@pytest.mark.parametrize("role,inside,outside", [("rm", 200, 404), ("junior", 200, 404), ("supervisor", 200, 200),
                                                 ("analyst", 200, 404), ("admin", 404, 404)])
def test_case_routes_follow_the_users_scope(platform, path, role, inside, outside):
    got = (get(platform, role, path.format(case=platform["inside"][0])).status_code,
           get(platform, role, path.format(case=platform["outside"][0])).status_code)
    assert got == (inside, outside)


@pytest.mark.parametrize("path,body", [("/api/cases/{case}/decision", {"decision": "approve", "reason": "evidence_convincing"}),
                                       ("/api/cases/{case}/local_report", {"lang": "en"}),
                                       ("/api/ops/cases/{case}/actions", {"type": "contact_customer"})])
@pytest.mark.parametrize("role,expected", [("analyst", 403), ("junior", 403), ("admin", 404)])
def test_roles_that_may_not_change_a_case_cannot(platform, path, body, role, expected):
    assert post(platform, role, path.format(case=platform["inside"][0]), body).status_code == expected


@pytest.mark.parametrize("path,body", [("/api/cases/{case}/decision", {"decision": "approve", "reason": "evidence_convincing"}),
                                       ("/api/ops/cases/{case}/start_review", {}),
                                       ("/api/ops/cases/{case}/actions", {"type": "contact_customer"})])
def test_a_manager_cannot_touch_another_portfolios_case(platform, path, body):
    assert post(platform, "rm", path.format(case=platform["outside"][0]), body).status_code == 404


def test_the_pdf_renderer_is_refused_rather_than_run_without_the_users_identity(platform):
    assert get(platform, "rm", f"/api/cases/{platform['inside'][0]}/report.pdf").status_code == 503
    assert get(platform, "rm", f"/api/cases/{platform['outside'][0]}/report.pdf").status_code == 404


# ------------------------------------------------------------------------------------------------ lists are filtered
def _scope(platform, role) -> set[str]:
    return set(get(platform, role, "/api/ops/me").json()["customers"])


@pytest.mark.parametrize("role", ["rm", "junior", "analyst", "admin"])
def test_every_list_holds_only_the_users_customers(platform, role):
    mine = _scope(platform, role)
    seen = {c["customer_id"] for c in get(platform, role, "/api/cases").json()["cases"]}
    seen |= {c["customer_id"] for c in get(platform, role, "/api/customers").json()["customers"]}
    ov = get(platform, role, "/api/overview").json()
    seen |= {c["customer_id"] for c in ov.get("attention", [])}
    seen |= {e["customer_id"] for e in ov.get("recent_events", []) if e["customer_id"]}
    days = get(platform, role, "/api/timeline/days").json()["days"]
    for d in [x["date"] for x in days if x["cases"]][-3:]:
        seen |= {e["customer_id"] for e in get(platform, role, f"/api/timeline/{d}").json()["events"] if e["customer_id"]}
    last = get(platform, role, "/api/state").json()["last_event"]
    seen |= {last["customer_id"]} if last and last["customer_id"] else set()
    assert seen <= mine
    assert ov["customers"] == len(mine)
    if role == "admin":
        assert not mine and not seen
    else:
        assert mine and len(mine) < 120


def test_portfolio_totals_are_computed_over_the_visible_customers_only(platform):
    day = "/api/timeline/2025-11-01"
    everyone, one = get(platform, "supervisor", day).json()["snapshot"], get(platform, "rm", day).json()["snapshot"]
    assert one["rows"] == len(_scope(platform, "rm")) < everyone["rows"]
    assert one["totals"]["inflow_amount"] < everyone["totals"]["inflow_amount"]
    a = get(platform, "rm", "/api/overview").json()["activity"]
    b = get(platform, "supervisor", "/api/overview").json()["activity"]
    assert a[-1]["actual"] < b[-1]["actual"]


def test_the_event_stream_carries_only_visible_customers(platform):
    mine = _scope(platform, "rm")
    seen = []
    with platform["clients"]["rm"].stream("GET", "/api/stream?after=0") as r:
        for line in r.iter_lines():
            if line.startswith("data:"):
                d = json.loads(line[5:])
                if "seq" in d:                      # an engine event; the other messages are the counters
                    seen.append(d)
                elif d.get("last_event"):
                    seen.append(d["last_event"])
            if len(seen) >= 150:
                break
    refs = {e["customer_id"] for e in seen if e["customer_id"]}
    assert refs and refs <= mine


@pytest.mark.parametrize("path,allowed", [("/api/evaluation", {"admin", "analyst"}), ("/api/lab", {"admin"}),
                                          ("/api/ops/admin/users", {"admin"}), ("/api/ops/admin/audit", {"admin"}),
                                          ("/api/ops/team", {"supervisor", "analyst"})])
def test_restricted_pages(platform, path, allowed):
    for role in ROLES:
        status = get(platform, role, path).status_code
        assert (status != 403) == (role in allowed), (role, status)


def test_only_the_administrator_moves_the_replay_clock(platform):
    for role in ("rm", "supervisor", "analyst", "junior"):
        assert post(platform, role, "/api/sim/control", {"action": "pause"}).status_code == 403
    assert post(platform, "admin", "/api/sim/control", {"action": "pause"}).status_code == 200


# ------------------------------------------------------------------------------------------------ contacts
def test_contact_details_depend_on_the_role_and_every_read_is_recorded(platform):
    path = f"/api/ops/customers/{platform['inside'][1]}/contacts"
    full = get(platform, "rm", path).json()["contacts"]
    assert full and all(c["email"] and c["phone"] for c in full)
    basic = get(platform, "junior", path).json()["contacts"]
    assert basic and all(c["name"] and c["position"] and "email" not in c and "phone" not in c for c in basic)
    assert get(platform, "analyst", path).status_code == 403
    assert get(platform, "admin", path).status_code == 404
    assert get(platform, "rm", f"/api/ops/customers/{platform['outside'][1]}/contacts").status_code == 404
    with platform["plat"].Session() as s:
        reads = s.query(AuditEntry).filter_by(event="contacts_read", object_ref=platform["inside"][1]).all()
        assert {r.outcome for r in reads} >= {"ok", "denied"} and len(reads) >= 3
    for other in ("/api/customers/{c}", "/api/cases/{k}", "/api/overview"):        # contacts leak through no other route
        text = get(platform, "junior", other.format(c=platform["inside"][1], k=platform["inside"][0])).text
        with platform["plat"].Session() as s:
            assert not any(c.email in text or c.phone in text for c in s.query(Contact))


# ------------------------------------------------------------------------------------------------ the workflow over HTTP
def test_junior_escalates_manager_acts_and_both_are_notified(platform):
    case = platform["inside"][0]
    start = get(platform, "junior", f"/api/ops/cases/{case}").json()
    assert start["status"] == "new" and start["allowed"] == ["escalate", "start_review"]
    assert post(platform, "junior", f"/api/ops/cases/{case}/start_review").json()["status"] == "in_review"
    assert post(platform, "junior", f"/api/ops/cases/{case}/escalate", {"note": ""}).status_code == 409
    assert post(platform, "junior", f"/api/ops/cases/{case}/escalate", {"note": "Please review"}).json()["status"] == "escalated"
    inbox = get(platform, "rm", "/api/ops/notifications").json()
    assert any(n["kind"] == "escalated" and n["case_id"] == case for n in inbox["notifications"]) and inbox["unread"] > 0
    assert post(platform, "rm", f"/api/ops/cases/{case}/accept").json()["status"] == "rm_review"
    made = post(platform, "rm", f"/api/ops/cases/{case}/actions", {"type": "contact_customer", "notes": "Call this week"}).json()
    action = made["actions"][-1]
    assert made["status"] == "action_open" and action["status"] == "planned"
    assert post(platform, "rm", f"/api/ops/actions/{action['id']}", {"status": "done"}).status_code == 409
    assert post(platform, "rm", f"/api/ops/actions/{action['id']}", {"status": "in_progress"}).status_code == 200
    done = post(platform, "rm", f"/api/ops/actions/{action['id']}", {"status": "done", "outcome": "Spoke with finance"}).json()
    assert done["status"] == "rm_review" and done["actions"][-1]["completed_at"]
    assert [h["event"] for h in done["history"]][:3] == ["created", "start_review", "escalate"]
    first = get(platform, "rm", "/api/ops/notifications").json()["notifications"][0]
    assert post(platform, "rm", f"/api/ops/notifications/{first['id']}/read").status_code == 200
    assert post(platform, "junior", f"/api/ops/notifications/{first['id']}/read").status_code == 404      # not theirs


def test_another_user_cannot_change_an_action_they_cannot_see(platform):
    from washeej.ops.models import Action
    with platform["plat"].Session() as s:
        action = s.query(Action).first()
    assert action is not None
    assert post(platform, "analyst", f"/api/ops/actions/{action.id}", {"status": "cancelled", "notes": "x"}).status_code in (403, 404)
    assert post(platform, "junior", f"/api/ops/actions/{action.id}", {"status": "cancelled", "notes": "x"}).status_code == 403


# ------------------------------------------------------------------------------------------------ administration
def test_admin_manages_users_and_grants_and_a_disabled_user_loses_access_at_once(platform):
    new = post(platform, "admin", "/api/ops/admin/users", {"email": "temp@washeej.example", "name": "Temp", "role": "analyst",
                                                           "password": PASSWORD})
    assert new.status_code == 200
    uid = new.json()["id"]
    assert post(platform, "admin", f"/api/ops/admin/users/{uid}/grants", {"kind": "sector", "value": "retail"}).status_code == 200
    assert post(platform, "admin", f"/api/ops/admin/users/{uid}/grants", {"kind": "everything", "value": "x"}).status_code == 400
    from fastapi.testclient import TestClient
    from washeej.api import server
    c = TestClient(server.app, base_url="http://testserver")
    assert c.post("/api/auth/login", json={"email": "temp@washeej.example", "password": PASSWORD}).status_code == 200
    assert c.get("/api/cases").status_code == 200
    assert post(platform, "admin", f"/api/ops/admin/users/{uid}", {"active": False}).status_code == 200
    assert c.get("/api/cases").status_code == 401
    assert post(platform, "rm", "/api/ops/admin/users", {"email": "x@washeej.example", "name": "x", "role": "admin",
                                                         "password": PASSWORD}).status_code == 403
    with platform["plat"].Session() as s:
        events = {a.event for a in s.query(AuditEntry)}
    assert {"user_created", "grant_added", "user_updated", "login", "login_failed"} - events <= {"login_failed"}


def test_a_wrong_password_is_recorded(platform):
    assert post(platform, "nobody", "/api/auth/login", {"email": "analyst@washeej.example", "password": "wrong-password"}).status_code == 401
    with platform["plat"].Session() as s:
        assert s.query(AuditEntry).filter_by(event="login_failed", outcome="denied").count() >= 1

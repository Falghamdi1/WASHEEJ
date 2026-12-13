"""Stage 3 slice a (P8): a read-only reviewer role. SYNTHETIC DATA.

A reviewer sees the customers and cases its grants cover, exactly like the other roles, and can change nothing:
no decision, step, action, local report, contact detail, team page, evaluation, lab, replay clock or administration.
The database accepts the role from migration 0002 on; downgrading restores the five-role check.
"""
import pytest
import sqlalchemy as sa

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, seeded, platform_url
from tests.test_ops_db import postgres, url  # noqa: F401  (fixtures: SQLite and PostgreSQL 16 through pgserver)

pytest.importorskip("sqlalchemy")

from washeej.ops import db                                    # noqa: E402
from washeej.ops.models import ROLES                         # noqa: E402

REVIEWER = "reviewer.food@washeej.example"


# ------------------------------------------------------------------------------------------------ database
def test_the_reviewer_role_is_known():
    assert "reviewer" in ROLES


def _insert_user(url_, role: str) -> None:
    e = db.make_engine(url_)
    try:
        with e.begin() as c:
            c.execute(sa.text("insert into users (email, name, password_hash, role, active, created_at, updated_at) "
                              "values (:e, 'x', 'x', :r, true, current_timestamp, current_timestamp)"), dict(e=f"{role}.probe@x.example", r=role))
    finally:
        e.dispose()


def test_migration_0002_accepts_the_reviewer_and_downgrade_restores_the_check(url):  # noqa: F811
    db.upgrade(url)
    _insert_user(url, "reviewer")
    with pytest.raises(sa.exc.IntegrityError):
        _insert_user(url, "auditor")                         # still a closed list
    e = db.make_engine(url)
    with e.begin() as c:
        c.execute(sa.text("delete from users where role = 'reviewer'"))
    e.dispose()
    db.downgrade(url, "0001")
    with pytest.raises(sa.exc.IntegrityError):
        _insert_user(url, "reviewer")
    db.upgrade(url)
    _insert_user(url, "reviewer")


# ------------------------------------------------------------------------------------------------ over HTTP
@pytest.fixture(scope="module")
def platform(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.ops import service, web
    from washeej.workflow import DecisionLog
    if not __import__("tests.ops_fixtures", fromlist=["HAS_DATA"]).HAS_DATA:
        pytest.skip("team_v1 not loaded")
    url_ = platform_url(tmp_path_factory.mktemp("s3_reviewer"))
    engine, _ = seeded(url_)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("s3_dec") / "decisions.jsonl")     # never the demo log
    plat = web.enable(server.app, server.SIM, url_)
    with plat.Session.begin() as s:
        service.sync_cases(s, server.SIM.engine)

    def client(email=None):
        c = TestClient(server.app, base_url="http://testserver")
        if email:
            r = c.post("/api/auth/login", json={"email": email, "password": PASSWORD})
            assert r.status_code == 200, (email, r.text)
        return c

    admin, supervisor = client("admin@washeej.example"), client("supervisor@washeej.example")
    r = admin.post("/api/ops/admin/users", json={"email": REVIEWER, "name": "Reviewer, food (test)", "role": "reviewer",
                                                  "password": PASSWORD})
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    assert admin.post(f"/api/ops/admin/users/{uid}/grants", json={"kind": "sector", "value": "food_restaurants"}).status_code == 200
    reviewer = client(REVIEWER)
    mine = set(reviewer.get("/api/ops/me").json()["customers"])
    every = supervisor.get("/api/cases").json()["cases"]
    inside = next(c["case_id"] for c in every if c["customer_id"] in mine)
    outside = next(c["case_id"] for c in every if c["customer_id"] not in mine)
    yield dict(reviewer=reviewer, mine=mine, inside=inside, outside=outside, created=r.json())
    web.disable(server.app)
    server.SIM.engine, server.SIM.decisions = saved



@needs_data
def test_an_administrator_creates_a_reviewer(platform):
    assert platform["created"]["role"] == "reviewer"


@needs_data
def test_the_reviewer_can_only_view(platform):
    me = platform["reviewer"].get("/api/ops/me").json()
    assert me["role"] == "reviewer" and me["can"] == ["view_customers"]
    assert platform["mine"] and len(platform["mine"]) < 120


@needs_data
def test_the_reviewer_sees_only_granted_customers(platform):
    r, mine = platform["reviewer"], platform["mine"]
    seen = {c["customer_id"] for c in r.get("/api/cases").json()["cases"]}
    seen |= {c["customer_id"] for c in r.get("/api/customers").json()["customers"]}
    assert seen and seen <= mine
    assert r.get("/api/overview").json()["customers"] == len(mine)


@needs_data
@pytest.mark.parametrize("path", ["/api/cases/{case}", "/api/cases/{case}/report", "/api/ops/cases/{case}"])
def test_case_pages_follow_the_reviewers_scope(platform, path):
    r = platform["reviewer"]
    assert (r.get(path.format(case=platform["inside"])).status_code, r.get(path.format(case=platform["outside"])).status_code) == (200, 404)


@needs_data
def test_the_case_workflow_offers_the_reviewer_nothing_to_do(platform):
    w = platform["reviewer"].get(f"/api/ops/cases/{platform['inside']}").json()
    assert w["allowed"] == [] and w["owners"] == []


@needs_data
@pytest.mark.parametrize("path,body", [
    ("/api/cases/{case}/decision", {"decision": "approve", "reason": "evidence_convincing"}),
    ("/api/cases/{case}/local_report", {"lang": "en"}),
    ("/api/ops/cases/{case}/actions", {"type": "contact_customer"}),
    ("/api/ops/cases/{case}/start_review", {}),
    ("/api/ops/cases/{case}/escalate", {"note": "test"}),
    ("/api/ops/cases/{case}/accept", {}),
    ("/api/ops/cases/{case}/close", {"note": "test"}),
    ("/api/sim/control", {"action": "pause"}),
])
def test_the_reviewer_cannot_change_anything(platform, path, body):
    assert platform["reviewer"].post(path.format(case=platform["inside"]), json=body).status_code == 403


@needs_data
@pytest.mark.parametrize("path", ["/api/evaluation", "/api/lab", "/api/ops/admin/users", "/api/ops/admin/audit", "/api/ops/team",
                                  "/api/ops/customers/{customer}/contacts", "/api/live/datasets"])
def test_restricted_pages_are_refused_to_the_reviewer(platform, path):
    customer = sorted(platform["mine"])[0]
    assert platform["reviewer"].get(path.format(customer=customer)).status_code == 403

"""Entering the demo without a password, as one of five fixed demonstration accounts. SYNTHETIC DATA.

Off by default; this machine only; the session is that account's ordinary session, so every scope rule still applies.
"""
import pytest

from tests.ops_fixtures import engine_state, needs_data, seeded, platform_url

pytest.importorskip("sqlalchemy")

from washeej.ops.models import AuditEntry, Case, Detection, User                        # noqa: E402

pytestmark = needs_data
KEYS = ["rm", "junior", "supervisor", "analyst", "admin"]


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    from washeej.api import server
    from washeej.ops import web
    from washeej.workflow import DecisionLog
    url = platform_url(tmp_path_factory.mktemp("ops_demo"))
    engine, _ = seeded(url)
    engine.dispose()
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("ops_demo_dec") / "decisions.jsonl")
    yield dict(server=server, web=web, url=url)
    server.SIM.engine, server.SIM.decisions = saved


@pytest.fixture
def platform(world, monkeypatch):
    """Platform mode with the perspectives switched on."""
    monkeypatch.setenv("WASHEEJ_DEMO_PERSPECTIVES", "1")
    plat = world["web"].enable(world["server"].app, world["server"].SIM, world["url"])
    plat.sync()
    yield dict(world, plat=plat)
    world["web"].disable(world["server"].app)


def browser(p, host="localhost", address="127.0.0.1"):
    from fastapi.testclient import TestClient
    return TestClient(p["server"].app, base_url=f"http://{host}", client=(address, 50000))


def enter(c, key):
    return c.post("/api/auth/demo/as", json={"perspective": key})


def test_it_is_off_unless_switched_on(world, monkeypatch):
    monkeypatch.delenv("WASHEEJ_DEMO_PERSPECTIVES", raising=False)
    world["web"].enable(world["server"].app, world["server"].SIM, world["url"])
    try:
        c = browser(world)
        assert c.get("/api/auth/me").json()["demo_perspectives"] == []
        assert enter(c, "admin").status_code == 403
        assert c.get("/api/ops/me").status_code == 401
    finally:
        world["web"].disable(world["server"].app)


def test_the_chooser_offers_five_perspectives_and_the_anonymous_demo_stays_refused(platform):
    c = browser(platform)
    me = c.get("/api/auth/me").json()
    assert me["demo_perspectives"] == KEYS and me["demo_available"] is False and not me["authenticated"]
    assert c.post("/api/auth/demo").status_code == 403


@pytest.mark.parametrize("key,account", [("rm", "rm008"), ("junior", "junior.food"), ("supervisor", "supervisor"),
                                         ("analyst", "analyst"), ("admin", "admin")])
def test_each_perspective_is_that_accounts_own_session(platform, key, account):
    c = browser(platform)
    assert enter(c, key).status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["user"]["email"] == f"{account}@washeej.example" and me["user"]["demo"] and me["user"]["perspective"]
    assert c.get("/api/ops/me").json()["role"] == key


def test_only_the_listed_keys_open_anything(platform):
    c = browser(platform)
    for key in ("rm001", "admin@washeej.example", "root", "", None):
        assert enter(c, key).status_code == 404, key
    assert c.get("/api/ops/me").status_code == 401


def test_only_from_this_machine_under_a_local_name(platform):
    for c in (browser(platform, address="10.0.0.9"), browser(platform, host="demo.example.com")):
        assert c.get("/api/auth/me").json()["demo_perspectives"] == []
        assert enter(c, "admin").status_code == 403
    mine = browser(platform)
    assert enter(mine, "rm").status_code == 200
    elsewhere = browser(platform, address="10.0.0.9")
    elsewhere.cookies.set("wj_session", mine.cookies["wj_session"])
    assert elsewhere.get("/api/ops/me").status_code == 401            # the session does not travel either


def test_scope_and_redaction_are_unchanged(platform):
    junior = browser(platform)
    assert enter(junior, "junior").status_code == 200
    with platform["plat"].Session() as s:
        mine = (s.query(Case).join(User, Case.assignee_id == User.id).filter(User.email == "junior.food@washeej.example")
                .order_by(Case.id).first())
        ref = s.get(Detection, mine.detection_id).alert_ref
        theirs = [s.get(Detection, c.detection_id).alert_ref for c in s.query(Case).filter(Case.assignee_id != mine.assignee_id)]
    customer = junior.get(f"/api/cases/{ref}").json()["customer"]["customer_id"]
    contacts = junior.get(f"/api/ops/customers/{customer}/contacts").json()
    assert contacts["restricted"] and all("email" not in x and "phone" not in x for x in contacts["contacts"])
    assert any(junior.get(f"/api/cases/{r}").status_code == 404 for r in theirs)


@pytest.mark.parametrize("key,allowed", [("analyst", True), ("supervisor", True), ("rm", False), ("junior", False), ("admin", False)])
def test_only_analysts_and_supervisors_get_the_live_lab(platform, key, allowed):
    c = browser(platform)
    assert enter(c, key).status_code == 200
    assert (c.get("/api/live/state").status_code == 200) is allowed
    assert (c.post("/api/live/control", json={"action": "pause"}).status_code in (200, 409)) is allowed
    if not allowed:
        assert c.get("/api/live/datasets").status_code == 403


def test_demo_scenarios_stay_inside_what_each_role_may_see(platform):
    mine = browser(platform)
    assert enter(mine, "rm").status_code == 200
    allowed = set(mine.get("/api/ops/me").json()["customers"])
    got = mine.get("/api/scenarios").json()["scenarios"]
    assert got and {x["customer_id"] for x in got} <= allowed
    boss = browser(platform)
    assert enter(boss, "admin").status_code == 200
    assert boss.get("/api/scenarios").json()["scenarios"] == []
    assert browser(platform).get("/api/scenarios").status_code == 401


def test_every_entry_is_recorded_and_a_disabled_account_is_refused(platform):
    c = browser(platform)
    assert enter(c, "analyst").status_code == 200
    with platform["plat"].Session.begin() as s:
        row = s.query(AuditEntry).filter(AuditEntry.event == "login").order_by(AuditEntry.id.desc()).first()
        assert row.detail == "demo perspective" and row.actor_id == s.query(User).filter_by(email="analyst@washeej.example").one().id
        s.query(User).filter_by(email="analyst@washeej.example").one().active = False
    try:
        assert enter(browser(platform), "analyst").status_code == 404
    finally:
        with platform["plat"].Session.begin() as s:
            s.query(User).filter_by(email="analyst@washeej.example").one().active = True

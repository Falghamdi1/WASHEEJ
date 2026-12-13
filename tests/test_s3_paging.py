"""Stage 3 slice e: paging and filters on the list routes. SYNTHETIC DATA.

Paging is opt-in: without `limit` or `offset` an answer is exactly as before (the snapshot test checks that), so the
web app, which reads whole lists, is unchanged. With them: `limit` from 1 to MAX_LIMIT and `offset` from 0, else 422;
pages are cut after scope and filters, so `total` never counts what the viewer may not see; pages joined give the
whole list with no gap or repeat. Unknown filter values are refused (400), not answered with an empty list.
"""
import pytest

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, seeded, platform_url

pytest.importorskip("sqlalchemy")
pytestmark = needs_data

REVIEWER = "reviewer.paging@washeej.example"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.workflow import DecisionLog
    saved = server.SIM.engine, server.SIM.decisions
    server.SIM.engine = engine_state()
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("s3e_dec") / "decisions.jsonl")
    state = dict(server=server, demo=TestClient(server.app, base_url="http://testserver"))
    yield state
    if state.get("platform"):
        from washeej.ops import web
        web.disable(server.app)
        server.app.state.platform = None
    server.SIM.engine, server.SIM.decisions = saved


@pytest.fixture(scope="module")
def platform(app, tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.ops import service, web
    server = app["server"]
    url = platform_url(tmp_path_factory.mktemp("s3e_db"))
    engine, _ = seeded(url)
    engine.dispose()
    plat = web.enable(server.app, server.SIM, url)
    app["platform"] = True
    with plat.Session.begin() as s:
        service.sync_cases(s, server.SIM.engine)

    def client(email):
        c = TestClient(server.app, base_url="http://testserver")
        assert c.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
        return c
    admin = client("admin@washeej.example")
    uid = admin.post("/api/ops/admin/users", json={"email": REVIEWER, "name": "Reviewer (paging)", "role": "reviewer",
                                                    "password": PASSWORD}).json()["id"]
    admin.post(f"/api/ops/admin/users/{uid}/grants", json={"kind": "sector", "value": "food_restaurants"})
    return dict(admin=admin, reviewer=client(REVIEWER), supervisor=client("supervisor@washeej.example"))


def _key(row):
    return row.get("case_id") or row.get("customer_id")


def _walk(client, path, key, size=7):
    sep = "&" if "?" in path else "?"
    out, offset, total = [], 0, None
    while True:
        r = client.get(f"{path}{sep}limit={size}&offset={offset}")
        assert r.status_code == 200, r.text
        body = r.json()
        total = body["page"]["total"] if total is None else total
        assert body["page"] == dict(total=total, limit=size, offset=offset)
        out += body[key]
        if not body[key]:
            return out, total
        offset += size


# ------------------------------------------------------------------------------------------------ demo mode
@pytest.mark.parametrize("path", ["/api/cases", "/api/customers"])
def test_limits_are_bounded(app, path):
    from washeej.api.paging import MAX_LIMIT
    for bad in ("limit=0", f"limit={MAX_LIMIT + 1}", "offset=-1", "limit=x"):
        assert app["demo"].get(f"{path}?{bad}").status_code == 422, bad
    assert app["demo"].get(f"{path}?limit={MAX_LIMIT}").status_code == 200


@pytest.mark.parametrize("path,key", [("/api/cases", "cases"), ("/api/customers", "customers"),
                                      ("/api/cases?concern=early_warning,high_priority", "cases")])
def test_pages_join_into_the_whole_list(app, path, key):
    whole = app["demo"].get(path).json()
    assert "page" not in whole                               # unchanged when no paging is asked for
    pages, total = _walk(app["demo"], path, key)
    assert pages == whole[key] and total == len(whole[key])
    assert len({_key(r) for r in pages}) == len(pages)       # no repeats


def test_an_offset_past_the_end_gives_an_empty_page(app):
    r = app["demo"].get("/api/cases?offset=100000").json()
    assert r["cases"] == [] and r["page"]["total"] == len(app["demo"].get("/api/cases").json()["cases"])


# ------------------------------------------------------------------------------------------------ platform mode
def test_total_counts_only_what_the_viewer_may_see(platform):
    rv = platform["reviewer"]
    for path, key in (("/api/cases", "cases"), ("/api/customers", "customers"), ("/api/ops/queue", "cases")):
        whole = rv.get(path).json()[key]
        pages, total = _walk(rv, path, key)
        assert pages == whole and total == len(whole)
    every = platform["supervisor"].get("/api/cases?limit=1").json()["page"]["total"]
    assert rv.get("/api/cases?limit=1").json()["page"]["total"] < every


def test_queue_filters_check_their_values(platform):
    from washeej.ops.models import CASE_STATUSES
    sv = platform["supervisor"]
    whole = sv.get("/api/ops/queue").json()["cases"]
    for status in sorted({r["status"] for r in whole}):
        got = sv.get(f"/api/ops/queue?status={status}").json()["cases"]
        assert got == [r for r in whole if r["status"] == status]
    concern = whole[0]["concern"]
    assert sv.get(f"/api/ops/queue?concern={concern}").json()["cases"] == [r for r in whole if r["concern"] == concern]
    assert "bogus" not in CASE_STATUSES
    assert sv.get("/api/ops/queue?status=bogus").status_code == 400
    assert sv.get("/api/ops/queue?concern=bogus").status_code == 400
    assert sv.get("/api/ops/queue?limit=0").status_code == 422


def test_audit_pages_and_filters(platform):
    ad = platform["admin"]
    whole = ad.get("/api/ops/admin/audit?limit=1000").json()["entries"]
    first, second = (ad.get(f"/api/ops/admin/audit?limit=3&offset={o}").json()["entries"] for o in (0, 3))
    assert first + second == whole[:6]
    logins = ad.get("/api/ops/admin/audit?limit=1000&event=login").json()["entries"]
    assert logins and logins == [e for e in whole if e["event"] == "login"]
    assert ad.get("/api/ops/admin/audit?offset=-1").status_code == 422

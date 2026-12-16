"""Stage 3 slice e: a fixed set of API answers, captured as hashes, so the router split can be shown to change nothing.

The state is fixed: a fresh replay of team_v1 to 2 Dec 2025 (not the shared cached engine, which other tests change),
an empty decision log, no runner thread. Platform answers come from a freshly seeded SQLite database; clock fields
there are replaced by a placeholder. SYNTHETIC DATA.

  python -m tests.api_snapshot write      # only to (re)take the reference, from code known to be right
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "s3e_api_snapshot.json"
CLOCK = {"at", "created_at", "updated_at", "opened_at", "escalated_at", "completed_at", "decided_at",
         "wall_time", "wall_seconds", "records_per_second", "run_id", "recommended_at"}      # wall clock, not engine state
REVIEWER = "reviewer.snapshot@washeej.example"


def _canon(x):
    if isinstance(x, dict):
        return {k: ("<clock>" if k in CLOCK and v is not None else _canon(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [_canon(v) for v in x]
    return x


def _entry(r) -> dict:
    try:
        body = _canon(r.json())
    except ValueError:
        body = r.text
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return dict(status=r.status_code, sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(), body=body)


@contextmanager
def _fixed_state(tmp: Path):
    from washeej.api import server
    from washeej.live.engine import Engine
    from washeej.workflow import DecisionLog
    sim = server.SIM
    saved = sim.engine, sim.decisions, sim.speed, sim.running
    sim.pause()
    engine = Engine("team_v1")
    engine.run_until("2025-12-02")
    sim.engine, sim.decisions, sim.speed = engine, DecisionLog(tmp / "decisions.jsonl"), 4.0
    try:
        yield server, engine
    finally:
        sim.engine, sim.decisions, sim.speed, sim.running = saved


def _demo_requests(engine) -> list[str]:
    cases = sorted(engine.cases)
    first = cases[0]
    cid = engine.cases[first].customer_id
    day = sorted({ev.sim_date for ev in engine.events})[len({ev.sim_date for ev in engine.events}) // 2]
    return ["/api/meta", "/api/state", "/api/overview", "/api/cases", "/api/cases?concern=early_warning,high_priority",
            "/api/cases?status=open", f"/api/cases?q={cid}", "/api/scenarios", f"/api/cases/{first}", f"/api/cases/{first}/report",
            "/api/cases/ALM-NOT-THERE", "/api/customers", f"/api/customers?q={cid}", f"/api/customers/{cid}", "/api/timeline/days",
            f"/api/timeline/{day}", "/api/evaluation", "/api/health", "/api/ready"]


def capture() -> dict:
    """{label: {status, sha256, body}} for demo mode, then platform mode as an RM and as a reviewer."""
    from fastapi.testclient import TestClient
    from tests.ops_fixtures import PASSWORD, seeded, platform_url
    from washeej.ops import service, web
    out = {}
    with tempfile.TemporaryDirectory() as d, _fixed_state(Path(d)) as (server, engine):
        auth = server.app.state.auth
        assert not auth.enabled and server.app.state.platform is None, "capture needs demo mode to start from"
        demo = TestClient(server.app, base_url="http://testserver")
        for path in _demo_requests(engine):
            out[f"demo GET {path}"] = _entry(demo.get(path))
        url = platform_url(Path(d))
        db_engine, _ = seeded(url)
        db_engine.dispose()
        plat = web.enable(server.app, server.SIM, url)
        try:
            with plat.Session.begin() as s:
                service.sync_cases(s, engine)

            def client(email):
                c = TestClient(server.app, base_url="http://testserver")
                assert c.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
                return c
            admin = client("admin@washeej.example")
            uid = admin.post("/api/ops/admin/users", json={"email": REVIEWER, "name": "Reviewer (snapshot)", "role": "reviewer",
                                                            "password": PASSWORD}).json()["id"]
            admin.post(f"/api/ops/admin/users/{uid}/grants", json={"kind": "sector", "value": "food_restaurants"})
            for who, email in (("rm", "rm008@washeej.example"), ("reviewer", REVIEWER)):
                c = client(email)
                queue = c.get("/api/ops/queue").json()["cases"]
                inside = sorted(r["case_id"] for r in queue)[0] if queue else "ALM-NOT-THERE"
                cust = c.get("/api/ops/me").json()["customers"]
                for path in ["/api/ops/me", "/api/ops/queue", "/api/ops/notifications", "/api/ops/team", "/api/ops/admin/audit",
                             "/api/overview", "/api/cases", "/api/customers", f"/api/cases/{inside}", f"/api/ops/cases/{inside}",
                             f"/api/customers/{cust[0]}", "/api/state", "/api/timeline/days", "/api/evaluation", "/api/lab"]:
                    out[f"{who} GET {path}"] = _entry(c.get(path))
        finally:
            web.disable(server.app)
            server.app.state.platform = None
    return out


def compare(reference: dict, actual: dict, dump: Path) -> list[str]:
    """Labels whose status or hash differ; the differing bodies are written to `dump` for a diff."""
    diff = sorted(k for k in reference.keys() | actual.keys()
                  if (reference.get(k) or {}).get("sha256") != (actual.get(k) or {}).get("sha256")
                  or (reference.get(k) or {}).get("status") != (actual.get(k) or {}).get("status"))
    if diff:
        dump.mkdir(parents=True, exist_ok=True)
        for k in diff:
            name = hashlib.sha256(k.encode()).hexdigest()[:12]
            (dump / f"{name}.json").write_text(json.dumps(dict(label=k, actual=actual.get(k, {}).get("body")), ensure_ascii=False,
                                                          indent=1, sort_keys=True), encoding="utf-8")
    return diff


def write() -> None:
    snap = {k: dict(status=v["status"], sha256=v["sha256"]) for k, v in capture().items()}
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(json.dumps(snap, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(snap)} answers written to {FIXTURE}")


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        write()
    else:
        print(__doc__)

"""Smoke test for the Docker Compose deployment (Stage 3 slice f). SYNTHETIC DATA. Standard library only.

  python deploy/smoke_test.py check  [--env .env] [--base http://127.0.0.1:8600]
  python deploy/smoke_test.py write  ...   # before `docker compose down`: leaves a marker account, an RM decision and an action
  python deploy/smoke_test.py persist ...  # after `docker compose up`: the marker and the cases are still there

Passwords are read from the .env file and never printed.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RM, ADMIN = "rm008@washeej.example", "admin@washeej.example"
MARKER = "smoke.persist@washeej.example"
JUNIOR = "junior.food@washeej.example"
ACTION_NOTE ="smoke test action (synthetic)"
STATE = Path(__file__).with_name(".smoke_state.json")      # case count seen before down/up (ignored by git)


def read_env(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict | str]:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(req, timeout=60) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as err:
            status, raw = err.code, err.read()
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw.decode("utf-8", "replace")[:200]

    def login(self, email: str, password: str) -> None:
        status, _ = self.call("POST", "/api/auth/login", {"email": email, "password": password})
        expect(status == 200, f"sign-in as {email}", status)


def expect(ok: bool, what: str, detail="") -> None:
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else f" ({detail})"))
    if not ok:
        raise SystemExit(1)


def wait_healthy(c: Client, seconds: int = 600) -> None:
    t0 = time.time()
    while time.time() - t0 < seconds:
        try:
            if c.call("GET", "/api/health")[0] == 200:
                expect(True, f"health answers ({int(time.time() - t0)} s)")
                return
        except (urllib.error.URLError, ConnectionError, OSError):
            pass
        time.sleep(3)
    expect(False, "health answers", f"no answer in {seconds} s")


def check(base: str, env: dict) -> int:
    c = Client(base)
    wait_healthy(c)
    status, ready = c.call("GET", "/api/ready")
    expect(status == 200 and ready.get("checks", {}).get("database") == "ok", "ready, database reachable", ready)
    expect(c.call("GET", "/api/cases")[0] == 401, "case list refused without sign-in")
    c.login(RM, env["WASHEEJ_SEED_PASSWORD"])
    status, cases = c.call("GET", "/api/cases")
    expect(status == 200 and len(cases["cases"]) > 0, f"case list after sign-in ({len(cases.get('cases', []))} cases)", status)
    status, queue = c.call("GET", "/api/ops/queue")
    expect(status == 200 and len(queue["cases"]) > 0, f"work queue from the database ({len(queue.get('cases', []))} cases)", status)
    status, page = c.call("GET", "/api/cases?limit=2")
    expect(status == 200 and len(page["cases"]) <= 2 and page["page"]["total"] == len(cases["cases"]), "paging")
    return len(queue["cases"])


def admin_users(base: str, env: dict) -> tuple[Client, list[str]]:
    a = Client(base)
    a.login(ADMIN, env["WASHEEJ_SEED_PASSWORD"])
    status, users = a.call("GET", "/api/ops/admin/users")
    expect(status == 200, "administrator lists accounts", status)
    return a, [u["email"] for u in users["users"]]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["check", "write", "persist"])
    p.add_argument("--env", default=str(Path(__file__).resolve().parents[1] / ".env"))
    p.add_argument("--base", default="http://127.0.0.1:8600")
    a = p.parse_args(argv)
    env = read_env(Path(a.env))
    queued = check(a.base, env)
    if a.mode == "write":
        admin, emails = admin_users(a.base, env)
        if MARKER not in emails:
            status, _ = admin.call("POST", "/api/ops/admin/users", {"email": MARKER, "name": "Smoke test marker (synthetic)",
                                                                     "role": "reviewer", "password": env["WASHEEJ_SEED_PASSWORD"]})
            expect(status == 200, "marker account written", status)
        rm = Client(a.base)
        rm.login(RM, env["WASHEEJ_SEED_PASSWORD"])
        case = rm.call("GET", "/api/cases")[1]["cases"][0]["case_id"]
        status, d = rm.call("POST", f"/api/cases/{case}/decision", {"decision": "approve", "reason": "evidence_convincing",
                                                                     "note": "smoke test (synthetic)"})
        expect(status == 200, f"RM decision recorded on {case}", d)
        queue = rm.call("GET", "/api/ops/queue")[1]["cases"]
        on = next((r["case_id"] for r in queue
                   if "add_action" in rm.call("GET", f"/api/ops/cases/{r['case_id']}")[1].get("allowed", [])), None)
        if on is None:      # a fresh seed has only new cases: the junior escalates one and the RM accepts it (the real path)
            jr = Client(a.base)
            jr.login(JUNIOR, env["WASHEEJ_SEED_PASSWORD"])
            on = next((r["case_id"] for r in queue
                       if "escalate" in jr.call("GET", f"/api/ops/cases/{r['case_id']}")[1].get("allowed", [])), None)
            expect(on is not None, "a new case the junior may escalate")
            status, w = jr.call("POST", f"/api/ops/cases/{on}/escalate", {"note": "smoke test (synthetic)"})
            expect(status == 200 and w["status"] == "escalated", f"junior escalated {on}", w)
            status, w = rm.call("POST", f"/api/ops/cases/{on}/accept", {"note": "smoke test (synthetic)"})
            expect(status == 200 and "add_action" in w["allowed"], f"RM accepted {on}", w)
        status, w = rm.call("POST", f"/api/ops/cases/{on}/actions", {"type": "request_information", "notes": ACTION_NOTE})
        expect(status == 200 and any(x["notes"] == ACTION_NOTE for x in w.get("actions", [])), f"action recorded on {on}", w)
        action_id = max(x["id"] for x in w["actions"] if x["notes"] == ACTION_NOTE)
        STATE.write_text(json.dumps({"queued": queued, "case": case, "decided_at": d["decided_at"],
                                     "action_case": on, "action_id": action_id}), encoding="utf-8")
    elif a.mode == "persist":
        _, emails = admin_users(a.base, env)
        expect(MARKER in emails, "marker account survived down and up")
        state = json.loads(STATE.read_text(encoding="utf-8"))
        before = state["queued"]
        expect(queued == before, f"stored cases survived down and up ({queued})", f"before {before}, now {queued}")
        rm = Client(a.base)
        rm.login(RM, env["WASHEEJ_SEED_PASSWORD"])
        status, detail = rm.call("GET", f"/api/cases/{state['case']}")
        kept = [x for x in detail.get("decisions", []) if x.get("decided_at") == state["decided_at"]] if status == 200 else []
        expect(len(kept) == 1 and kept[0]["decision"] == "approve" and kept[0]["rm_id"] == RM,
               f"RM decision on {state['case']} survived down and up", status)
        status, w = rm.call("GET", f"/api/ops/cases/{state['action_case']}")
        kept = [x for x in w.get("actions", []) if x.get("id") == state["action_id"]] if status == 200 else []
        expect(len(kept) == 1 and kept[0]["type"] == "request_information" and kept[0]["notes"] == ACTION_NOTE,
               f"action {state['action_id']} on {state['action_case']} survived down and up", status)
    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

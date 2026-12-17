"""Stage 5 slice f: no automatic contact (docs/program/19_Stage5_Plan.md; CLAUDE.md non-negotiable 5). SYNTHETIC DATA.

Accept when: a test shows `contact_customer` only records an action, and a scan shows no code path in `washeej/` sends mail,
SMS or any outbound request about a customer.

Test-only slice: nothing in the product changes.

What the scan allows, and why (each backed by a behaviour test below):
  * washeej/llm/backends.py  urllib.request: the local model's endpoint; the host must be loopback or listed in
    WASHEEJ_LLM_ALLOWED_HOSTS (an internal inference server set by deploy config). The local model does receive
    pseudonymous case data by design; it stays on the approved host.
  * washeej/runtime.py       socket: the egress guard itself; urllib.request: the local model's /api/tags fingerprint.
  * washeej/api/case_report.py  subprocess: the headless browser that prints a report, which may open 127.0.0.1 only.
  * washeej/api/routers/cases.py  subprocess: only for the TimeoutExpired exception of that print.
"""
import ast
import os
import re
import smtplib
import socket
import subprocess
import sys
import urllib.request
import webbrowser
import http.client
from pathlib import Path

import pytest

from tests.ops_fixtures import PASSWORD, engine_state, needs_data, platform_url, seeded

pytest.importorskip("sqlalchemy")

from washeej import runtime                                                     # noqa: E402
from washeej.ops import service                                                 # noqa: E402
from washeej.ops.models import (Action, AuditEntry, Case, CaseEvent, Contact, Detection, Notification, User)   # noqa: E402
from washeej.playbook import PLAYBOOK                                           # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "washeej"

# ------------------------------------------------------------------------------------------------ recording only
SPIED = [(smtplib.SMTP, "__init__"), (smtplib.SMTP_SSL, "__init__"), (urllib.request, "urlopen"),
         (urllib.request.OpenerDirector, "open"), (http.client.HTTPConnection, "connect"),
         (http.client.HTTPSConnection, "connect"), (subprocess, "Popen"), (webbrowser, "open"), (os, "system"),
         (os, "startfile")]


class OutboundCalled(RuntimeError):
    pass


def _from_socketpair() -> bool:
    """socket.socketpair() connects to itself on 127.0.0.1; Windows asyncio makes one for every event loop (its self-pipe)."""
    f = sys._getframe(2)
    while f is not None:
        if f.f_code.co_name == "socketpair" and f.f_code.co_filename == socket.__file__:
            return True
        f = f.f_back
    return False


class Tripwires:
    """Every way out that the egress guard does not see (it lets loopback through, so a local mail relay would pass).
    Armed by the test once its own setup is done: the PostgreSQL test server is itself started with subprocess."""

    def __init__(self, monkeypatch):
        self.mp, self.hits = monkeypatch, []

    def arm(self) -> None:
        hits = self.hits
        for owner, name in SPIED:
            if not hasattr(owner, name):                                        # os.startfile exists on Windows only
                continue
            label = f"{getattr(owner, '__name__', owner)}.{name}"

            def spy(*a, _label=label, **k):
                hits.append(_label)
                raise OutboundCalled(_label)
            self.mp.setattr(owner, name, spy)
        check = runtime.EgressGuard._check

        def counted(guard, host):                                               # every socket a Python call opens, except
            if not _from_socketpair():                                          # the event loop's own self-pipe
                hits.append(f"socket to {host.decode() if isinstance(host, bytes) else host}")
            return check(guard, host)
        self.mp.setattr(runtime.EgressGuard, "_check", counted)
        runtime.GUARD.uninstall()
        runtime.GUARD.reset()
        runtime.GUARD.install()


@pytest.fixture
def tripwires(monkeypatch):
    tw = Tripwires(monkeypatch)
    try:
        yield tw
    finally:
        runtime.GUARD.uninstall()
        runtime.GUARD.reset()


def _texts(row) -> str:
    return " ".join(str(getattr(row, c.key)) for c in row.__table__.columns)


@needs_data
def test_contact_customer_only_records_an_action(tmp_path, tripwires):
    from fastapi.testclient import TestClient

    from washeej.api import server
    from washeej.ops import web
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
            case = s.query(Case).filter(Case.concern == "monitor", Case.status == "new").order_by(Case.id).first()
            det = s.get(Detection, case.detection_id)
            ref, case_id, rm_id = det.alert_ref, case.id, case.rm_user_id
            rm = s.get(User, rm_id).email.split("@")[0]
            sup_id = service._supervisors_of(s, rm_id)[0]                       # owner other than the RM: a notification is made
            contacts = s.query(Contact).filter_by(customer_id=det.customer_id).all()
            reach = {v for c in contacts for v in (c.email, c.phone) if v}
            before = {m.__name__: s.query(m).count() for m in (Action, CaseEvent, Notification, AuditEntry)}
            contacts_before = [_texts(c) for c in contacts]
            last_note = max([n.id for n in s.query(Notification)] or [0])
        assert reach, "the customer has stored contact details, so the test can look for them"
        tripwires.arm()                                                         # setup done; from here nothing may reach out

        c = TestClient(server.app, base_url="http://testserver")
        r = c.post("/api/auth/login", json={"email": f"{rm}@washeej.example", "password": PASSWORD})
        assert r.status_code == 200
        ok = lambda r: (r.status_code == 200, (r.status_code, r.text[:300], tripwires.hits))   # noqa: E731
        r = c.post(f"/api/ops/cases/{ref}/start_review", json={})
        assert ok(r)[0], ok(r)[1]
        assert r.json()["contact"] == "none"
        r = c.post(f"/api/ops/cases/{ref}/actions", json={"type": "contact_customer", "notes": "Call this week",
                                                          "owner_id": sup_id})
        assert ok(r)[0], ok(r)[1]
        assert r.json()["contact"] == "pending"                                 # recorded as a step a person still has to take
        with plat.Session() as s:
            act = s.query(Action).filter_by(case_id=case_id, type="contact_customer").one()
            assert (act.status, act.completed_at, act.outcome) == ("planned", None, "")
            action_id = act.id
        r = c.post(f"/api/ops/actions/{action_id}", json={"status": "in_progress"})
        assert ok(r)[0], ok(r)[1]
        assert r.json()["contact"] == "pending"
        r = c.post(f"/api/ops/actions/{action_id}", json={"status": "done", "outcome": "Spoke with the finance director"})
        assert ok(r)[0], ok(r)[1]
        assert r.json()["contact"] == "done"                                    # done only because the person said so

        assert tripwires.hits == []                                             # no mail, process, browser, HTTP call or socket
        assert runtime.GUARD.status()["blocked_attempts"] == 0
        with plat.Session() as s:
            after = {m.__name__: s.query(m).count() for m in (Action, CaseEvent, Notification, AuditEntry)}
            assert after["Action"] == before["Action"] + 1                      # one stored action, nothing else acted
            made = s.query(Notification).filter(Notification.id > last_note).all()           # made by this flow
            assert {(n.case_id, n.kind, n.user_id) for n in made} == {(case_id, "action_assigned", sup_id)}   # in-app only
            rows = (s.query(Action).filter_by(case_id=case_id).all() + s.query(CaseEvent).filter_by(case_id=case_id).all()
                    + made + s.query(AuditEntry).all())
            for row in rows:                                                    # no record carries a way to reach the customer
                assert not any(v in _texts(row) for v in reach), (type(row).__name__, row.id)
            assert [_texts(x) for x in s.query(Contact).filter_by(customer_id=det.customer_id).all()] == contacts_before
    finally:
        web.disable(server.app)
        server.SIM.engine, server.SIM.decisions = saved


def test_the_tripwires_fire_when_something_does_reach_out(tripwires):
    """The spies are live: without this, an empty list could mean they were never installed."""
    tripwires.arm()
    with pytest.raises(OutboundCalled):
        smtplib.SMTP("127.0.0.1", 25)
    with pytest.raises(OutboundCalled):
        urllib.request.urlopen("http://127.0.0.1:9/")
    with pytest.raises(OutboundCalled):
        subprocess.run(["echo"])
    a, b = socket.socketpair()                                                  # the event loop's self-pipe is not counted
    a.close(), b.close()
    socket.getaddrinfo("127.0.0.1", 25)                                         # any other socket lookup is, loopback included
    assert tripwires.hits == ["SMTP.__init__", "urllib.request.urlopen", "subprocess.Popen", "socket to 127.0.0.1"]


def test_every_playbook_action_says_it_never_contacts_the_customer_automatically():
    assert PLAYBOOK
    for a in PLAYBOOK.values():
        assert "Contact the customer automatically" in a.never, a.action_id


# ------------------------------------------------------------------------------------------------ the scan
WATCHED = ("smtplib", "email", "http", "urllib.request", "urllib3", "requests", "httpx", "httpx2", "httpcore", "httpcore2", "aiohttp", "socket", "ssl",
           "ftplib", "telnetlib", "imaplib", "poplib", "nntplib", "xmlrpc", "websocket", "websockets", "twilio", "boto3",
           "botocore", "paramiko", "subprocess", "webbrowser", "multiprocessing", "pycurl")
OS_CALLS = {"system", "popen", "startfile", "execv", "execve", "execl", "execlp", "execvp", "spawnl", "spawnv", "spawnve",
            "posix_spawn", "posix_spawnp"}
NET_CALLS = {"open_connection", "create_connection", "create_subprocess_exec", "create_subprocess_shell", "sendmail",
             "open_unix_connection"}
ALLOWED = {
    "washeej/llm/backends.py": {"urllib.request"},                # local model endpoint, loopback or approved host only
    "washeej/runtime.py": {"socket", "urllib.request"},           # the egress guard; the local model's fingerprint
    "washeej/api/case_report.py": {"subprocess"},                 # headless browser printing a report from 127.0.0.1
    "washeej/api/routers/cases.py": {"subprocess"},               # subprocess.TimeoutExpired only
}


def _watched(name: str) -> str | None:
    return next((w for w in WATCHED if name == w or name.startswith(w + ".")), None)


def _scan(path: Path) -> tuple[set[str], ast.Module]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))    # a file that does not parse fails the test
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {w for a in node.names if (w := _watched(a.name))}
        elif isinstance(node, ast.ImportFrom) and node.module == "os":
            found |= {f"os.{a.name}" for a in node.names if a.name in OS_CALLS}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for a in node.names:
                w = _watched(f"{node.module}.{a.name}") or _watched(node.module)
                if w:
                    found.add(w)
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if name in ("__import__", "import_module"):
                arg = node.args[0] if node.args else None
                if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    found.add("dynamic import")
                elif w := _watched(arg.value):
                    found.add(w)
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "os" and f.attr in OS_CALLS:
                found.add(f"os.{f.attr}")
            if name in NET_CALLS:
                found.add(name)
    return found, tree


def _sources() -> list[Path]:
    return sorted(p for p in PKG.rglob("*.py") if "__pycache__" not in p.parts)


def test_only_the_listed_files_can_reach_outside_and_nothing_else_does():
    files = _sources()
    assert len(files) > 50                                                      # the whole package was read
    found = {}
    for p in files:
        hits, _ = _scan(p)
        if hits:
            found[p.relative_to(ROOT).as_posix()] = hits
    assert found == ALLOWED                                                     # a new way out, or a stale entry, fails
    assert not any(k.startswith("washeej/ops/") for k in found)                 # the workflow that records actions has none


def test_the_scan_sees_the_forms_a_grep_would_miss(tmp_path):
    p = tmp_path / "x.py"
    for src, want in [("import json, smtplib", "smtplib"), ("def f():\n    import requests", "requests"),
                      ("__import__('smtplib')", "smtplib"), ("import importlib\nimportlib.import_module(name)", "dynamic import"),
                      ("from urllib import request", "urllib.request"), ("import os\nos.system('x')", "os.system"), ("from os import system", "os.system"),
                      ("async def f(asyncio):\n    await asyncio.open_connection('h', 1)", "open_connection")]:
        p.write_text(src, encoding="utf-8")
        assert want in _scan(p)[0], src
    p.write_text("from urllib.parse import urlparse\nimport asyncio\nasyncio.sleep(1)", encoding="utf-8")
    assert _scan(p)[0] == set()


def _attrs_of(tree: ast.Module, module: str) -> set[str]:
    return {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == module}


def test_the_listed_files_use_their_way_out_only_as_described():
    _, cases = _scan(PKG / "api/routers/cases.py")
    assert _attrs_of(cases, "subprocess") == {"TimeoutExpired"}
    _, report = _scan(PKG / "api/case_report.py")
    assert _attrs_of(report, "subprocess") <= {"run", "DEVNULL", "TimeoutExpired"}
    src = (PKG / "api/case_report.py").read_text(encoding="utf-8")
    assert re.search(r"subprocess\.run\(\[exe, \*browser_args\(", src)        # the browser is started only via browser_args


def test_the_allowed_ways_out_refuse_any_host_that_is_not_local_or_approved(monkeypatch, tripwires):
    from washeej.api.case_report import browser_args
    from washeej.llm.backends import BackendError, OllamaBackend, OpenAICompatBackend, check_endpoint
    monkeypatch.delenv("WASHEEJ_LLM_ALLOWED_HOSTS", raising=False)
    tripwires.arm()
    for url in ("http://smtp.example.com:25", "https://api.sms.example.com/send", "http://10.0.0.5:11434"):
        with pytest.raises(BackendError):
            check_endpoint(url)
    with pytest.raises(BackendError):
        OllamaBackend(model="qwen3:8b", base_url="http://mail.example.com")       # refused before any request is made
    with pytest.raises(BackendError):
        OpenAICompatBackend(model="m", base_url="http://mail.example.com/v1")
    for url in ("http://example.com/x", "http://10.0.0.5:8000/cases/1/report"):
        with pytest.raises(ValueError):
            browser_args(url, "out.pdf", "profile")
    info = runtime.model_info("qwen3:8b", "http://mail.example.com")
    assert info == dict(available=False, reason="endpoint is not local or approved; not contacted")
    assert tripwires.hits == []                                                 # refused before any lookup or request

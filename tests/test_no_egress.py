"""Sovereignty check: the product runs end to end with every non-loopback network connection blocked.

A guard replaces socket connect and DNS lookups for the duration of each test. Any attempt to reach a host
other than this machine raises EgressBlocked, and the attempt is recorded. The tests then run the real
detection, investigation, gate, concern layer, chronological engine and API on SYNTHETIC data, plus the
local-LLM path with a non-local endpoint, and assert that nothing tried to leave the machine.
This proves the code paths exercised here make no outside calls; it does not audit the operating system,
the Ollama binary or package installs (see deliverables/phase_a/02_Sovereignty.md).
"""
import re
import socket
from pathlib import Path

import pytest

from washeej import config

LOOPBACK = {"127.0.0.1", "::1", "localhost", "0.0.0.0", "testserver"}
HAS_TEAM_V1 = (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists()


class EgressBlocked(RuntimeError):
    pass


@pytest.fixture
def no_egress(monkeypatch):
    attempts: list[str] = []
    real_connect, real_connect_ex, real_gai = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo

    def host_of(addr):
        return str(addr[0]) if isinstance(addr, tuple) else str(addr)

    def guard(host):
        if host not in LOOPBACK and not host.startswith("127."):
            attempts.append(host)
            raise EgressBlocked(f"outbound connection to {host} blocked")

    def connect(self, addr):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            guard(host_of(addr))
        return real_connect(self, addr)

    def connect_ex(self, addr):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            guard(host_of(addr))
        return real_connect_ex(self, addr)

    def getaddrinfo(host, *a, **k):
        if host is not None:
            guard(host.decode() if isinstance(host, bytes) else str(host))
        return real_gai(host, *a, **k)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    return attempts


def test_guard_blocks_outside_hosts(no_egress):
    with pytest.raises(EgressBlocked):
        socket.create_connection(("example.com", 443), timeout=1)
    assert no_egress == ["example.com"]


@pytest.mark.skipif(not HAS_TEAM_V1, reason="team_v1 not loaded (python -m washeej.team.load)")
def test_detection_investigation_gate_and_concern_make_no_outside_calls(no_egress):
    from washeej.agent import investigate
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    ctx = TeamContext.load("team_v1")
    assert ctx.alerts
    for a in ctx.alerts[:25]:
        inv = investigate(ctx, a, mode="template")
        assess(a, inv.diagnosis, inv.report)
    assert no_egress == []


@pytest.mark.skipif(not HAS_TEAM_V1, reason="team_v1 not loaded (python -m washeej.team.load)")
def test_local_llm_with_outside_endpoint_is_refused_before_any_connection(no_egress, monkeypatch):
    from washeej.agent import investigate
    from washeej.team.context import TeamContext
    monkeypatch.setenv("WASHEEJ_LLM_URL", "http://203.0.113.10:11434")     # TEST-NET-3, never routable
    monkeypatch.delenv("WASHEEJ_LLM_ALLOWED_HOSTS", raising=False)
    ctx = TeamContext.load("team_v1")
    a = next(x for x in ctx.alerts if investigate(ctx, x, mode="template").diagnosis.verdict.value != "seasonal")
    inv = investigate(ctx, a, mode="local")
    assert inv.mode == "template_fallback" and "not local or approved" in (inv.llm_error or "")
    assert no_egress == []                                                  # refused in code, not by the guard


@pytest.mark.skipif(not HAS_TEAM_V1, reason="team_v1 not loaded (python -m washeej.team.load)")
def test_engine_and_api_make_no_outside_calls(no_egress, tmp_path):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.workflow import DecisionLog
    server.SIM.load("team_v1")
    server.SIM.decisions = DecisionLog(tmp_path / "decisions.jsonl")
    c = TestClient(server.app)
    c.post("/api/sim/control", json={"action": "load", "dataset": "team_v1"})
    s = c.post("/api/sim/control", json={"action": "run_to", "until": "2025-12-02"}).json()
    assert s["last_delivered_month"] == "2025-11-01"
    for path in ("/api/overview", "/api/cases", "/api/customers"):
        assert c.get(path).status_code == 200
    assert no_egress == []


def test_frontend_loads_nothing_from_the_internet():
    """index.html, CSS and source must not pull scripts, styles or fonts from a remote host (fonts are bundled)."""
    web = config.ROOT / "web"
    files = [web / "index.html"] + [p for p in (web / "src").rglob("*") if p.suffix in (".css", ".tsx", ".ts")]
    remote = re.compile(r"""(?:src|href)\s*=\s*["']https?://|url\(\s*["']?https?://|@import\s+["']?(?:url\()?["']?https?://|"""
                        r"""fetch\(\s*["'`]https?://|new\s+EventSource\(\s*["'`]https?://""", re.I)
    bad = [f"{p.relative_to(config.ROOT)}" for p in files if remote.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert bad == []

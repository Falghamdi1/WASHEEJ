"""Phase E1: runtime evidence of what runs where. The guard blocks and counts non-local connections; /api/runtime reports it.

Only things measured at runtime are reported: nothing here says or implies legal compliance.
"""
import socket

import pytest

from washeej import config, runtime


@pytest.fixture(autouse=True)
def _clean():
    runtime.GUARD.uninstall()
    runtime.GUARD.reset()
    yield
    runtime.GUARD.uninstall()
    runtime.GUARD.reset()


def test_guard_blocks_and_counts_outside_hosts_but_not_loopback():
    runtime.GUARD.install()
    with pytest.raises(runtime.EgressBlocked):
        socket.create_connection(("example.com", 443), timeout=1)
    with pytest.raises(runtime.EgressBlocked):
        socket.getaddrinfo("telemetry.example.org", 443)
    assert runtime.GUARD.status()["blocked_attempts"] == 2
    assert runtime.GUARD.status()["blocked_hosts"] == ["example.com", "telemetry.example.org"]
    socket.getaddrinfo("127.0.0.1", 80)                                          # loopback is fine
    assert runtime.GUARD.status()["blocked_attempts"] == 2


def test_guard_allows_an_approved_internal_inference_host(monkeypatch):
    monkeypatch.setenv("WASHEEJ_LLM_ALLOWED_HOSTS", "llm.internal.example")
    runtime.GUARD.install()
    socket.getaddrinfo("llm.internal.example", 11434) if False else None        # name lookup would need DNS; check the rule itself
    assert runtime.GUARD.allowed("llm.internal.example") and not runtime.GUARD.allowed("example.com")


def test_guard_install_is_idempotent_and_uninstall_restores_sockets():
    orig = (socket.socket.connect, socket.getaddrinfo)
    runtime.GUARD.install(); runtime.GUARD.install()
    assert runtime.GUARD.status()["active"] is True and socket.getaddrinfo is not orig[1]
    runtime.GUARD.uninstall()
    assert (socket.socket.connect, socket.getaddrinfo) == orig and runtime.GUARD.status()["active"] is False


def test_model_fingerprint_comes_from_the_local_server(monkeypatch):
    fake = {"models": [{"name": "qwen3:8b", "digest": "500a1f067a9f", "size": 5225388164,
                        "details": {"parameter_size": "8.2B", "quantization_level": "Q4_K_M", "family": "qwen3"}}]}
    monkeypatch.setattr(runtime, "_http_json", lambda url, timeout=3: fake)
    info = runtime.model_info("qwen3:8b", "http://127.0.0.1:11434")
    assert info["available"] is True and info["digest"] == "500a1f067a9f" and info["parameters"] == "8.2B" and info["quantization"] == "Q4_K_M"


def test_model_info_handles_a_stopped_server_and_a_missing_model(monkeypatch):
    def boom(url, timeout=3):
        raise OSError("connection refused")
    monkeypatch.setattr(runtime, "_http_json", boom)
    assert runtime.model_info("qwen3:8b", "http://127.0.0.1:11434")["available"] is False
    monkeypatch.setattr(runtime, "_http_json", lambda url, timeout=3: {"models": []})
    assert runtime.model_info("qwen3:8b", "http://127.0.0.1:11434")["available"] is False


def test_model_info_refuses_a_non_local_endpoint_without_connecting(monkeypatch):
    called = []
    monkeypatch.setattr(runtime, "_http_json", lambda url, timeout=3: called.append(url))
    info = runtime.model_info("qwen3:8b", "http://203.0.113.5:11434")
    assert info["available"] is False and "not local" in info["reason"] and called == []


def test_describe_reports_mode_endpoint_and_guard(monkeypatch):
    monkeypatch.setattr(runtime, "_http_json", lambda url, timeout=3: {"models": []})
    monkeypatch.setenv("WASHEEJ_LLM_MODEL", "qwen3:8b")
    d = runtime.describe()
    assert d["llm_mode"] in ("template", "local") and d["llm"]["model"] == "qwen3:8b" and d["llm"]["endpoint_is_local"] is True
    assert d["guard"]["active"] is False and "data_sent_to_model" in d and "never_sent" in d["data_sent_to_model"]
    flat = str(d).lower()
    assert "api_key" not in flat and "password" not in flat


def test_api_runtime_endpoint(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from washeej.api import server
    monkeypatch.setattr(runtime, "_http_json", lambda url, timeout=3: {"models": []})
    r = TestClient(server.app).get("/api/runtime").json()
    assert r["label"].startswith("SYNTHETIC") and r["llm"]["backend"] in ("ollama", "openai_compat")
    assert r["guard"]["active"] in (True, False) and "blocked_attempts" in r["guard"]

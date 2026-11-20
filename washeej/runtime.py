"""Runtime evidence of what runs where. SYNTHETIC DATA product; this module reports only what it measures.

  * EgressGuard blocks and counts every connection to a host that is not this machine (or an internal host the bank
    listed in WASHEEJ_LLM_ALLOWED_HOSTS). It is optional: set WASHEEJ_OFFLINE=1 and the server installs it at start-up.
    It guards this Python process only; it does not audit the operating system, the Ollama program or package installs.
  * model_info() asks the LOCAL inference server which model is loaded and its fingerprint (digest, size, quantisation).
  * describe() is what /api/runtime returns and the "Where this runs" page shows.

Nothing here claims legal compliance. The statement it supports is narrower: during this run, this process tried to
reach N outside hosts and was (or was not) blocked.
"""
from __future__ import annotations

import json
import os
import socket
import threading
import urllib.request
from urllib.parse import urlparse

from washeej import config
from washeej.llm.backends import LOOPBACK, allowed_hosts, backend_from_env, check_endpoint, BackendError


class EgressBlocked(RuntimeError):
    pass


class EgressGuard:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._orig: tuple | None = None
        self.blocked: list[str] = []
        self.checked = 0

    @staticmethod
    def allowed(host: str) -> bool:
        h = (host or "").lower()
        return h in allowed_hosts() or h.startswith("127.") or h in ("0.0.0.0", "testserver")

    def _check(self, host) -> None:
        h = host.decode() if isinstance(host, bytes) else str(host)
        with self._lock:
            self.checked += 1
        if not self.allowed(h):
            with self._lock:
                self.blocked.append(h)
            raise EgressBlocked(f"outbound connection to {h} blocked")

    def install(self) -> None:
        if self._orig is not None:
            return
        orig_connect, orig_connect_ex, orig_gai = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo
        self._orig = (orig_connect, orig_connect_ex, orig_gai)
        guard = self

        def host_of(addr):
            return str(addr[0]) if isinstance(addr, tuple) else str(addr)

        def connect(sock, addr):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                guard._check(host_of(addr))
            return orig_connect(sock, addr)

        def connect_ex(sock, addr):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                guard._check(host_of(addr))
            return orig_connect_ex(sock, addr)

        def getaddrinfo(host, *a, **k):
            if host is not None:
                guard._check(host)
            return orig_gai(host, *a, **k)

        socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, getaddrinfo

    def uninstall(self) -> None:
        if self._orig is None:
            return
        socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = self._orig
        self._orig = None

    def reset(self) -> None:
        with self._lock:
            self.blocked.clear()
            self.checked = 0

    def status(self) -> dict:
        with self._lock:
            return dict(active=self._orig is not None, blocked_attempts=len(self.blocked), blocked_hosts=sorted(set(self.blocked)),
                        connections_checked=self.checked)


GUARD = EgressGuard()


def install_if_requested() -> bool:
    if os.environ.get("WASHEEJ_OFFLINE", "") == "1":
        GUARD.install()
    return GUARD.status()["active"]


def _http_json(url: str, timeout: float = 3) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def model_info(model: str, base_url: str) -> dict:
    """The loaded model's fingerprint, from the local Ollama server's /api/tags. Never contacts a non-local host."""
    try:
        check_endpoint(base_url)
    except BackendError:
        return dict(available=False, reason="endpoint is not local or approved; not contacted")
    try:
        tags = _http_json(base_url.rstrip("/") + "/api/tags")
    except Exception as e:  # server stopped, not Ollama, timeout
        return dict(available=False, reason=f"local inference server not reachable ({type(e).__name__})")
    for m in tags.get("models", []):
        if m.get("name") == model or m.get("model") == model:
            d = m.get("details", {})
            return dict(available=True, name=m.get("name"), digest=str(m.get("digest", ""))[:12], size_bytes=m.get("size"),
                        parameters=d.get("parameter_size"), quantization=d.get("quantization_level"), family=d.get("family"))
    return dict(available=False, reason=f"model {model!r} is not installed on the local server")


def describe() -> dict:
    be = backend_from_env()
    d = be.describe()
    url = d.get("url", "")
    host = (urlparse(url).hostname or "").lower()
    info = model_info(d.get("model", ""), url) if d.get("backend") == "ollama" else dict(available=None, reason="fingerprint is read from Ollama only")
    return dict(
        label=config.SYNTHETIC_LABEL, llm_mode=config.LLM_MODE,
        llm=dict(backend=d.get("backend"), model=d.get("model"), endpoint=url, endpoint_host=host, endpoint_is_local=host in LOOPBACK,
                 endpoint_is_approved_internal=host in allowed_hosts() and host not in LOOPBACK, model_info=info,
                 note="Template mode is the default: the model runs only when asked, or for the Arabic reader when enabled."),
        guard=GUARD.status(),
        data_sent_to_model=dict(
            sent=["pseudonymous customer ID", "sector and size band", "diagnosis scores", "evidence sentences built from aggregate figures",
                  "for the Arabic reader: one note's text, nothing else"],
            never_sent=["company name", "relationship manager notes outside the one being read", "account numbers", "raw transactions"]),
        not_covered="This process only. It does not audit the operating system, the Ollama program, or package installation.")

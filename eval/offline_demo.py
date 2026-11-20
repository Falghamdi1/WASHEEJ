"""Network-off demo: the whole RM flow with every non-local connection blocked, local model included. SYNTHETIC DATA.

  python -m eval.offline_demo [--no-model]

Installs the egress guard (washeej/runtime.py), then through the API: loads team_v1, replays to a date, opens a
high-priority case, reads its data, builds the RM report payload, asks the LOCAL model to reword the case (loopback
Ollama), reads a few Arabic notes with the hybrid reader, and reads /api/runtime. A deliberate outside connection is
tried at the start to prove the guard is live. The run PASSES if the deliberate attempt was blocked and nothing else was.

Not covered: the PDF printing (a separate browser process, started with its own offline flags, see
tests/test_case_report.py) and anything outside this Python process.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time

from washeej import config, runtime
from washeej.api import server
from washeej.team import arabic_hybrid as H
from washeej.workflow import DecisionLog


def main(use_model: bool) -> dict:
    runtime.GUARD.install()
    runtime.GUARD.reset()
    steps: list[dict] = []

    def step(name, fn):
        t0 = time.time()
        try:
            out = fn()
            steps.append(dict(step=name, ok=True, seconds=round(time.time() - t0, 1), **(out or {})))
        except Exception as e:  # a failing step is reported, not hidden
            steps.append(dict(step=name, ok=False, seconds=round(time.time() - t0, 1), error=f"{type(e).__name__}: {str(e)[:160]}"))

    # 0. prove the guard is live: this outside connection must be blocked
    def deliberate():
        try:
            socket.create_connection(("example.com", 443), timeout=2)
        except runtime.EgressBlocked:
            return dict(blocked=True)
        return dict(blocked=False)
    step("deliberate outside connection (must be blocked)", deliberate)
    deliberate_blocked = runtime.GUARD.status()["blocked_attempts"]

    from fastapi.testclient import TestClient
    import tempfile
    from pathlib import Path
    server.SIM.load("team_v1")
    server.SIM.decisions = DecisionLog(Path(tempfile.mkdtemp()) / "decisions.jsonl")
    c = TestClient(server.app)
    state: dict = {}
    step("replay to 2 Jun 2026", lambda: (c.post("/api/sim/control", json={"action": "load", "dataset": "team_v1"}),
                                           state.update(s=c.post("/api/sim/control", json={"action": "run_to", "until": "2026-06-02"}).json()),
                                           dict(last_month=state["s"]["last_delivered_month"]))[-1])
    def pick():
        rows = c.get("/api/cases").json()["cases"]
        hp = [r for r in rows if r["concern"] == "high_priority"] or [r for r in rows if r["concern"] == "early_warning"]
        state["case"] = hp[0]["case_id"]
        return dict(cases=len(rows), opened=state["case"])
    step("open a high-priority case", pick)
    step("read the case", lambda: dict(has_report=bool(c.get(f"/api/cases/{state['case']}").json()["report"]["headline"])))
    step("build the RM report payload", lambda: dict(fingerprint=c.get(f"/api/cases/{state['case']}/report").json()["fingerprint"][:16]))
    if use_model:
        def local():
            r = c.post(f"/api/cases/{state['case']}/local_report", json={"lang": "en"}).json()
            return dict(mode=r["mode"], model=r["model"], gate_passed=r["gate"]["passed"], model_seconds=r["seconds"], error=r["error"])
        step("local model rewords the case (loopback Ollama)", local)

        def notes():
            rd = H.HybridReader(runtime_backend())
            out = [rd.read(t)["intent"] for t in ("العميل يسأل عن خطوات إضافة مفوض جديد.", "فشل رفع ملف المدفوعات ثلاث مرات والعميل متضايق.",
                                                   "بنوي ننقل حساباتنا لبنك آخر الشهر الجاي")]
            return dict(intents=out, **rd.stats())
        step("hybrid Arabic reader on 3 notes (loopback Ollama)", notes)
    step("read /api/runtime", lambda: dict(model=c.get("/api/runtime").json()["llm"]["model"]))
    g = runtime.GUARD.status()
    unexpected = g["blocked_attempts"] - deliberate_blocked
    passed = deliberate_blocked == 1 and unexpected == 0 and all(s["ok"] for s in steps)
    runtime.GUARD.uninstall()
    return dict(label=config.SYNTHETIC_LABEL, passed=bool(passed), deliberate_attempt_blocked=deliberate_blocked == 1,
                unexpected_outside_attempts=unexpected, blocked_hosts=g["blocked_hosts"], connections_checked=g["connections_checked"], steps=steps)


def runtime_backend():
    from washeej.llm.backends import backend_from_env
    return backend_from_env()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-model", action="store_true")
    res = main(not ap.parse_args().no_model)
    out = config.ROOT / "deliverables" / "phase_e" / "offline_demo_result.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    sys.exit(0 if res["passed"] else 1)

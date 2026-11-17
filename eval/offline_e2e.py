"""Offline end-to-end demo check (Phase 7). SYNTHETIC data.

Installs a socket guard that refuses every connection except loopback (127.0.0.1 / ::1 / localhost),
then walks the demo path exactly as an RM would:
  load ledger + baselines + detection -> RM's busiest week -> ranked queue -> investigate every case
  (deterministic template; optionally the first cases with the local model on loopback Ollama)
  -> evidence gate -> record a decision in a scratch log -> outcome tracking
  -> run the Streamlit workstation script headless (streamlit.testing AppTest).
Writes a digest of every template report so two runs can be compared for determinism.

Usage: python -m eval.offline_e2e dev [--llm 2] [--tag run1]
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import socket
import tempfile
import time
from pathlib import Path

ALLOWED = {"127.0.0.1", "::1", "localhost"}
BLOCKED: list[str] = []
_orig_connect = socket.socket.connect
_orig_cc = socket.create_connection


def _host(addr) -> str:
    return str(addr[0]) if isinstance(addr, tuple) else str(addr)


def _ok(host: str) -> bool:
    if host in ALLOWED:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _guard_connect(self, addr):
    h = _host(addr)
    if self.family in (socket.AF_INET, socket.AF_INET6) and not _ok(h):
        BLOCKED.append(h)
        raise ConnectionRefusedError(f"offline guard: blocked connection to {h}")
    return _orig_connect(self, addr)


def _guard_cc(addr, *a, **k):
    h = _host(addr)
    if not _ok(h):
        BLOCKED.append(h)
        raise ConnectionRefusedError(f"offline guard: blocked connection to {h}")
    return _orig_cc(addr, *a, **k)


socket.socket.connect = _guard_connect
socket.create_connection = _guard_cc

from washeej import config  # noqa: E402  (imported after the guard on purpose)
from washeej.agent import investigate  # noqa: E402
from washeej.context import DataContext  # noqa: E402
from washeej.workflow import DecisionLog, build_queue, outcome_after, recommendation_context  # noqa: E402


def main(name: str, n_llm: int, tag: str) -> dict:
    t0 = time.time()
    res: dict = {"label": config.SYNTHETIC_LABEL, "dataset": name, "tag": tag}
    ctx = DataContext.load(name)
    res["load_and_detect_s"] = round(time.time() - t0, 1)
    res["alerts"] = len(ctx.alerts)
    rm_of = ctx.customers.set_index("customer_id").rm_id.to_dict()
    by = {}
    for a in ctx.alerts:
        by.setdefault((rm_of[a.customer_id], a.as_of), []).append(a)
    (rm, wk), week = max(by.items(), key=lambda kv: (len(kv[1]), str(kv[0])))
    invs = {a.alert_id: investigate(ctx, a, mode="template") for a in week}
    queue = build_queue([(a, invs[a.alert_id].diagnosis) for a in week], rm_of)
    res.update(rm=rm, week=str(wk), queue_len=len(queue), in_budget=sum(q.in_budget for q in queue))
    digest = hashlib.sha256()
    gate_ok, recs = 0, 0
    log = DecisionLog(Path(tempfile.mkdtemp()) / "decisions.jsonl")
    for q in queue:
        inv = invs[q.alert_id]
        gate_ok += inv.gate.passed
        digest.update(inv.report.model_dump_json().encode())
        rc = recommendation_context(ctx, inv.alert, inv.diagnosis, inv.report)
        recs += bool(rc.steps)
        log.record(inv.report, rm, "approve", "evidence_convincing")
        outcome_after(ctx, inv.alert)
    res.update(template_gate_pass=f"{gate_ok}/{len(queue)}", recommendations=recs, decisions_logged=len(log.all()),
               template_report_digest=digest.hexdigest()[:16])
    llm = []
    for q in queue[:n_llm]:
        a = next(x for x in week if x.alert_id == q.alert_id)
        t1 = time.time()
        inv = investigate(ctx, a, mode="local")
        llm.append(dict(alert=a.alert_id, mode=inv.mode, gate=inv.gate.passed, attempts=inv.attempts,
                        seconds=round(time.time() - t1, 1), error=inv.llm_error))
    res["local_model_runs"] = llm
    t2 = time.time()
    try:
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(config.ROOT / "app" / "app.py"), default_timeout=240).run()
        res["ui_headless"] = dict(exceptions=[str(e.value)[:200] for e in at.exception], seconds=round(time.time() - t2, 1),
                                  markdown_blocks=len(at.markdown))
    except Exception as e:  # report, do not hide
        res["ui_headless"] = dict(error=f"{type(e).__name__}: {e}"[:300])
    res["blocked_non_loopback_connections"] = BLOCKED
    res["total_s"] = round(time.time() - t0, 1)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    ap.add_argument("--llm", type=int, default=2)
    ap.add_argument("--tag", default="run")
    a = ap.parse_args()
    r = main(a.dataset, a.llm, a.tag)
    out = config.RESULTS / f"offline_e2e_{a.dataset}_{a.tag}.json"
    out.write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
    print(json.dumps(r, indent=1, default=str))

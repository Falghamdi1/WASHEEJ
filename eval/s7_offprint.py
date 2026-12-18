"""Program Stage 7 Part A, test A1: live-lab API answers with the V2-G switch OFF, pinned BEFORE any washeej/ change. SYNTHETIC DATA ONLY.
Plan: docs/program/23_Stage7_Plan.md section 2.2 (approved 18 Dec 2026).

  python -m eval.s7_offprint pin        writes tests/fixtures/s7_off_fingerprints.json

For each dataset the lab replays it to a fixed date through the API (/api/live/control load, the engine run in process), then
hashes /api/live/state, /api/live/customers and /api/live/customers/<id> for every customer with a case. Wall-clock fields
(timings, run id) are removed first; nothing else is. The main app's answers and route table are pinned by Stage 3's
tests/test_s3_api_snapshot.py, and the agent outputs by Stage 4 T1 and Phase 8; A1 runs those as they are.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

import pandas as pd

from washeej import config

SWITCH = "WASHEEJ_MODEL_E2"
OUT = config.ROOT / "tests" / "fixtures" / "s7_off_fingerprints.json"
START_COMMIT = "2e761fe"
# dataset -> replay end. The v4 copy is inside V2-G's domain (bank A, first release); lab_* and team_v1 are outside it.
DATASETS = {"p7fr_p6v4_a_central_val7": "2026-09-05", "lab_healthy_s91001": None, "team_v1": "2025-07-05"}
VOLATILE = {"wall_seconds", "wall_time", "records_per_second", "seconds", "run_id", "rate", "unit"}
TIMING = re.compile(r"finished in [0-9.]+s")


def _end(name: str, end: str | None) -> str:
    if end:
        return end
    m = pd.read_parquet(config.SYNTH / name / "public" / "monthly.parquet", columns=["month"]).month
    return str((m.min() + pd.DateOffset(months=15) + pd.Timedelta(days=4)).date())


def _clean(x):
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items() if k not in VOLATILE}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, str):
        return TIMING.sub("finished in Xs", x)
    return x


def capture(name: str, end: str | None) -> dict:
    """The cleaned API answers for one dataset (with whatever switch setting the caller has set)."""
    from fastapi.testclient import TestClient
    from washeej.api import live_lab, server
    live_lab.LABS = live_lab.LabSessions(limit=1)
    c = TestClient(server.app)
    r = c.post("/api/live/control", json=dict(action="load", dataset=name, end=_end(name, end)))
    assert r.status_code == 200, r.text
    live_lab.LABS.get("local").engine.run_until()
    out = dict(state=c.get("/api/live/state").json(), customers=c.get("/api/live/customers").json())
    ids = sorted({row["customer_id"] for row in out["customers"]["customers"] if row.get("case_id")})
    out["detail"] = {i: c.get(f"/api/live/customers/{i}").json() for i in ids}
    return _clean(out)


def digest(d: dict) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def fingerprint(name: str) -> dict:
    d = capture(name, DATASETS[name])
    return dict(answers=digest(d), n_customers_with_case=len(d["detail"]), n_events=d["state"].get("n_events"))


def pin() -> None:
    assert not os.environ.get(SWITCH), f"unset {SWITCH} before pinning"
    ref = dict(label=config.SYNTHETIC_LABEL, start_commit=START_COMMIT, switch=SWITCH, datasets={})
    for name in DATASETS:
        ref["datasets"][name] = fingerprint(name)
        print(name, ref["datasets"][name], flush=True)
    OUT.write_text(json.dumps(ref, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("written", OUT, flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["pin"]:
        raise SystemExit("usage: python -m eval.s7_offprint pin")
    pin()

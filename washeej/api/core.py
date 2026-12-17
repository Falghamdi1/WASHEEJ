"""Shared state and helpers of the WASHEEJ API (Stage 3 slice e: moved here unchanged from server.py).

The one Simulation (SIM) every router reads, the JSON helpers and the row builders on engine state. SYNTHETIC DATA.
"""
from __future__ import annotations

import math
import os
import threading
import time

import numpy as np
import pandas as pd
from washeej.api.refusal import refuse
from fastapi.responses import JSONResponse

from washeej import config, i18n
from washeej.api.story import lead_state
from washeej.context import PRIMARY
from washeej.live.engine import Engine
from washeej.ops.access import Viewer
from washeej.team.concern import LEVEL_LABEL
from washeej.team.context import TEAM_DATASETS
from washeej.workflow import DecisionLog, priority

from washeej import runtime as _runtime  # noqa: E402
_runtime.install_if_requested()   # WASHEEJ_OFFLINE=1 blocks and counts every non-local connection

LEVEL_RANK = {lv: i for i, lv in enumerate(["normal", "contextual_change", "inconclusive", "monitor", "early_warning", "high_priority"])}


def _clean(x):
    """JSON-safe: NaN/inf -> None, numpy/pandas scalars -> Python, timestamps -> ISO date strings."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else round(float(x), 4)
    if isinstance(x, (pd.Timestamp,)):
        return None if pd.isna(x) else str(x.date())
    if x is pd.NaT:
        return None
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def with_i18n(payload):
    """Attach the Arabic rendering of every engine-written English text in the payload as {english: arabic}
    (washeej/i18n.py). The English texts themselves are unchanged; the client shows the Arabic in Arabic mode."""
    if isinstance(payload, dict):
        payload = {**payload, "_i18n": {"ar": i18n.collect(payload)}}
    return payload


def ok(payload) -> JSONResponse:
    return JSONResponse(with_i18n(_clean(payload)))


# ---------------------------------------------------------------------------------------------- simulation
class Simulation:
    """Owns one Engine and a background runner thread. Controls: start, pause, resume, stop, reset, step, run_to."""

    def __init__(self, dataset: str = "team_v1"):
        self.engine: Engine | None = None
        self.speed = 4.0                     # simulated days per wall second (0 = as fast as possible)
        self.running = False
        self.thread: threading.Thread | None = None
        self.stop_flag = threading.Event()
        self.until: pd.Timestamp | None = None
        self.load(dataset)

    def available(self) -> list[str]:
        return [n for n in TEAM_DATASETS if (config.SYNTH / n / "public" / "monthly.parquet").exists()]

    def load(self, dataset: str, start: str | None = None, end: str | None = None, snapshot_day: int = 1) -> None:
        self.pause()
        if dataset not in self.available():
            raise refuse(404, "dataset_not_loaded", f"dataset {dataset} not loaded")
        self.engine = Engine(dataset, snapshot_day=snapshot_day, start=start, end=end)
        self.decisions = self.decision_log(dataset)

    def decision_log(self, dataset: str):
        """The JSONL file; platform mode replaces this with the database log (washeej/ops/web.py enable)."""
        return DecisionLog(config.SYNTH / "live_runs" / f"{dataset}_decisions.jsonl")

    def _run(self) -> None:
        e = self.engine
        while not self.stop_flag.is_set() and not e.finished:
            if self.until is not None and e.today > self.until:
                break
            t0 = time.perf_counter()
            e.step_day()
            if self.speed > 0:
                time.sleep(max(0.0, 1.0 / self.speed - (time.perf_counter() - t0)))
        self.running = False
        with e.lock:
            if not e.finished:
                e.status = "paused"
                e._emit("sim.paused", "info", f"Simulation paused on {e.today:%d %b %Y}.")

    def start(self, until: str | None = None) -> None:
        if self.running or self.engine.finished:
            return
        self.until = pd.Timestamp(until) if until else None
        self.stop_flag.clear()
        self.running = True
        with self.engine.lock:
            self.engine.status = "running"
            self.engine._emit("sim.running", "info", f"Simulation running at {self.speed:g} simulated days per second.",
                              data={"speed": self.speed})
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def pause(self) -> None:
        if self.running:
            self.stop_flag.set()
            if self.thread:
                self.thread.join(timeout=30)
        self.running = False

    def _settle(self) -> None:
        with self.engine.lock:
            if not self.engine.finished:
                self.engine.status = "paused"

    def step(self, days: int = 1) -> None:
        self.pause()
        for _ in range(max(1, days)):
            self.engine.step_day()
        self._settle()

    def run_to(self, until: str) -> None:
        self.pause()
        self.engine.run_until(until)
        self._settle()


SIM = Simulation("team_v1" if (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists() else "team_gen_dev")
# Optional: open the demo with the engine already advanced to a date (WASHEEJ_PRERUN=2026-01-01). Every step is
# still processed day by day by the same engine and logged as events; Live Monitoring can reset to the start.
if os.environ.get("WASHEEJ_PRERUN"):
    SIM.run_to(os.environ["WASHEEJ_PRERUN"])

# ---------------------------------------------------------------------------------------------- helpers on engine state
def _case_rows() -> list[dict]:
    e = SIM.engine
    rows = []
    with e.lock:
        cases = list(e.cases.values())
        ctx = e.ctx
    if ctx is None:
        return rows
    cust = ctx.customers.set_index("customer_id")
    for c in cases:
        a, inv = e.alerts[c.case_id], e.investigations[c.case_id]
        asm = e.assessments.get(c.case_id)
        row = cust.loc[c.customer_id]
        rows.append(dict(case_id=c.case_id, customer_id=c.customer_id, company_name=row.company_name, sector=row.sector,
                         size_band=row.size_band, rm_id=row.rm_id, opened_on=c.opened_on, data_month=c.data_month, tier=c.tier,
                         trigger=c.trigger, verdict=c.verdict, confidence=c.confidence, concern=c.concern,
                         concern_label=LEVEL_LABEL.get(c.concern, c.concern), status=c.status, suppression_reason=c.suppression_reason,
                         primary_explanation=asm.primary_explanation if asm else None, breadth=asm.breadth if asm else None,
                         scope=inv.diagnosis.scope,               # the engine's own diagnosis (Stage 5 slice e)
                         lead=lead_state(asm),
                         action_id=c.action_id, action_title=c.action_title, headline=c.headline,
                         priority_sar=priority(a, inv.diagnosis), shortfall_sar=a.revenue_at_risk_sar))
    return rows


def _decided() -> dict:
    lt = SIM.decisions.latest()
    return dict(zip(lt.alert_id, lt.decision)) if len(lt) else {}


def _snapshot(view: Viewer) -> dict:
    s = SIM.engine.snapshot()
    s.update(running=SIM.running, speed=SIM.speed)
    if view.on:                                   # counts and the last event cover the viewer's customers only
        events = [e for e in SIM.engine.events if view.event(e)]
        seen = [e.type for e in events if e.customer_id]
        s["stats"].update(candidates=seen.count("detection.candidate"), cases_open=seen.count("case.created"),
                          cases_suppressed=seen.count("case.suppressed"), cases_inconclusive=0, interactions=seen.count("record.interaction"),
                          dq_warnings=seen.count("dq.missing_month"), customers_monitored=len(view.access.customer_refs))
        s["last_event"] = events[-1].to_json() if events else None
        s["n_events"] = len(events)
    return s


def _visible_rows(view: Viewer) -> list[dict]:
    return [r for r in _case_rows() if view.alert(r["case_id"], r["customer_id"])]


def _series(ctx, cid: str, measure: str, upto) -> list[dict]:
    p = ctx.preds[PRIMARY]
    s = p[(p.customer_id == cid) & (p.measure == measure) & (p.week_start <= pd.Timestamp(upto))].sort_values("week_start")
    out = []
    for r in s.itertuples():
        upper = None if pd.isna(r.yhat) else max(math.exp(r.yhat + r.sigma) - r.c, 0)
        out.append(dict(month=str(r.week_start.date()), actual=r.value_sar, expected=r.expected_sar, lower=r.lower_sar, upper=upper, z=r.z))
    return out

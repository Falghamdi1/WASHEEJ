"""WASHEEJ API: one FastAPI process serving the chronological engine, live events (SSE) and the RM workspace
data. SYNTHETIC DATA SIMULATION. Local-first: no external service, no cloud API, offline after build.

  .venv\\Scripts\\uvicorn washeej.api.server:app --port 8600      (then open http://localhost:8600)

Every page reads the SAME engine state: what the engine has delivered and decided up to its simulated
date. Nothing here invents activity. Ground truth is read only by the evaluation endpoints
(/api/evaluation, /api/lab), through eval/, after the engine has run; it never reaches the engine.
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from washeej import config, i18n
from washeej.agent import investigate
from washeej.api.paging import Limit, Offset, page
from washeej.api.story import lead_state, scenarios, story_block
from washeej.context import PRIMARY, SECONDARY
from washeej.live.engine import SIM_LABEL, Engine
from washeej.ops.access import Viewer, audit_now, case_or_404, customer_or_404, viewer
from washeej.playbook import PLAYBOOK
from washeej.schemas import to_jsonable
from washeej.team.concern import EXPLANATIONS, LABEL, LEVEL_LABEL, LEVELS, RULES
from washeej.team.context import TEAM_DATASETS
from washeej.team.outcome import outcome_after_monthly
from washeej.team.tools import MEAS_NAME, _trigger
from washeej.workflow import REASONS, DecisionLog, priority, recommendation_context

WEB = config.ROOT / "web" / "dist"
CORE = ["inflow_amount", "payroll_amount", "card_sales", "avg_balance", "digital_logins"]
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
            raise HTTPException(404, f"dataset {dataset} not loaded")
        self.engine = Engine(dataset, snapshot_day=snapshot_day, start=start, end=end)
        self.decisions = DecisionLog(config.SYNTH / "live_runs" / f"{dataset}_decisions.jsonl")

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
app = FastAPI(title="WASHEEJ API", description=SIM_LABEL, version="3.0")
from washeej.api import auth as _auth  # noqa: E402
_auth.install(app)   # no-op unless WASHEEJ_AUTH=on (see washeej/api/auth.py)
from washeej.api import health as _health  # noqa: E402
_health.install(app, SIM)   # /api/health, /api/ready (no sign-in, no data) and the JSON access log (Stage 3)
app.state.platform = None
from washeej.api import live_lab as _live_lab  # noqa: E402
app.include_router(_live_lab.router)   # the live simulation lab: its own engines, never the product's
if os.environ.get("DATABASE_URL"):   # platform mode (docs/platform/02_Design.md): roles, scope, case-to-action
    from washeej.ops import web as _ops
    _ops.enable(app, SIM, os.environ["DATABASE_URL"])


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
                         lead=lead_state(asm),
                         action_id=c.action_id, action_title=c.action_title, headline=c.headline,
                         priority_sar=priority(a, inv.diagnosis), shortfall_sar=a.revenue_at_risk_sar))
    return rows


def _decided() -> dict:
    lt = SIM.decisions.latest()
    return dict(zip(lt.alert_id, lt.decision)) if len(lt) else {}


# ---------------------------------------------------------------------------------------------- meta and control
@app.get("/api/meta")
def meta(view: Viewer = Depends(viewer)):
    return ok(dict(label=SIM_LABEL, synthetic=config.SYNTHETIC_LABEL, datasets=SIM.available(), levels=LEVELS,
                   level_labels=LEVEL_LABEL, explanations={k: LABEL[k] for k in EXPLANATIONS}, rules=RULES,
                   measures=MEAS_NAME, playbook={k: dict(title=v.title, verdict=v.verdict.value, steps=v.steps, never=v.never)
                                                  for k, v in PLAYBOOK.items()},
                   reasons=REASONS))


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


@app.get("/api/state")
def state(view: Viewer = Depends(viewer)):
    return ok(_snapshot(view))


@app.post("/api/sim/control")
def control(request: Request, body: dict = Body(...), view: Viewer = Depends(viewer)):
    view.require(request, "run_replay")
    act = body.get("action")
    if "speed" in body:
        SIM.speed = max(0.0, float(body["speed"]))
    if act == "load" or act == "reset":
        SIM.load(body.get("dataset", SIM.engine.dataset), body.get("start"), body.get("end"), int(body.get("snapshot_day", 1)))
    elif act == "start" or act == "resume":
        SIM.start(body.get("until"))
    elif act == "pause" or act == "stop":
        SIM.pause()
        if act == "stop":
            with SIM.engine.lock:
                SIM.engine.status = "stopped"
                SIM.engine._emit("sim.stopped", "info", f"Simulation stopped on {SIM.engine.today:%d %b %Y}.")
    elif act == "step":
        SIM.step(int(body.get("days", 1)))
    elif act == "run_to":
        SIM.run_to(body["until"])
    elif act == "run_all":
        SIM.run_to(str(SIM.engine.end.date()))
    elif act != "speed":
        raise HTTPException(400, f"unknown action {act}")
    return ok(_snapshot(view))


@app.get("/api/stream")
async def stream(request: Request, after: int = 0, view: Viewer = Depends(viewer)):
    """Server-Sent Events: every engine event in order (replayed from `after` or Last-Event-ID), then live.
    A `state` message is sent about once a second for the counters."""
    last = int(request.headers.get("last-event-id") or after)

    async def gen():
        nonlocal last
        engine_id = id(SIM.engine)
        tick = 0
        yield "retry: 2000\n\n"
        while True:
            if await request.is_disconnected():
                break
            e = SIM.engine
            if id(e) != engine_id:                       # simulation reset/reloaded: tell the client to start over
                engine_id, last = id(e), 0
                yield "event: reset\ndata: {}\n\n"
            batch = e.events[last:last + 400]
            for ev in batch:
                last = ev.seq
                if not view.event(ev):
                    continue
                yield f"id: {ev.seq}\nevent: engine\ndata: {json.dumps(with_i18n(_clean(ev.to_json())), ensure_ascii=False)}\n\n"
            tick += 1
            if tick % 4 == 0 or batch:
                s = _snapshot(view)
                yield f"event: state\ndata: {json.dumps(with_i18n(_clean(s)), ensure_ascii=False)}\n\n"
            if tick % 60 == 0:
                yield ": heartbeat\n\n"
            if not batch:
                await asyncio.sleep(0.25)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------------------------------------- overview
def _visible_rows(view: Viewer) -> list[dict]:
    return [r for r in _case_rows() if view.alert(r["case_id"], r["customer_id"])]


@app.get("/api/overview")
def overview(view: Viewer = Depends(viewer)):
    e = SIM.engine
    rows = _visible_rows(view)
    df = pd.DataFrame(rows)
    ctx = e.ctx
    out = dict(today=str(e.today.date()), label=SIM_LABEL, stats=_snapshot(view)["stats"], customers=0, cases=len(rows))
    if ctx is None:
        return ok(out)
    mine = ctx.customers.customer_id[ctx.customers.customer_id.map(view.customer)]
    out["customers"] = int(len(mine))
    if len(df):
        df["month"] = pd.to_datetime(df.data_month).dt.to_period("M").astype(str)
        out["by_concern"] = df.concern.value_counts().to_dict()
        out["trend"] = df.groupby(["month", "concern"]).size().unstack(fill_value=0).reset_index().to_dict("records")
        # latest concern per customer -> current portfolio distribution
        latest = df.sort_values("data_month").groupby("customer_id").tail(1)
        out["customer_concern"] = latest.concern.value_counts().to_dict()
        sec = latest.pivot_table(index="sector", columns="concern", values="case_id", aggfunc="count", fill_value=0)
        out["sector_concern"] = sec.reset_index().to_dict("records")
        decided = _decided()
        attn = df[df.concern.isin(["high_priority", "early_warning"]) & ~df.case_id.isin(decided)]
        attn = attn.assign(rank=attn.concern.map(LEVEL_RANK)).sort_values(["rank", "priority_sar"], ascending=False).head(8)
        out["attention"] = attn.drop(columns=["rank"]).to_dict("records")
        out["explanations"] = df.primary_explanation.value_counts().to_dict()
    # portfolio activity: money in through the bank, all customers, by delivered month (with expected)
    p = ctx.preds[PRIMARY]
    p = p[p.customer_id.isin(set(mine))]
    inf = p[p.measure == "inflow_amount"].groupby("week_start")[["value_sar", "expected_sar"]].sum(min_count=1).reset_index()
    out["activity"] = [dict(month=str(r.week_start.date()), actual=r.value_sar, expected=r.expected_sar) for r in inf.itertuples()]
    out["unmonitored_customers"] = int(len(set(mine) - set(ctx.monthly.customer_id)))
    out["recent_events"] = [ev.to_json() for ev in [x for x in e.events if view.event(x)][-12:]][::-1]
    return ok(out)


# ---------------------------------------------------------------------------------------------- cases
@app.get("/api/cases")
def cases(concern: str | None = None, status: str | None = None, rm: str | None = None, sector: str | None = None, q: str | None = None,
          limit: int | None = Limit, offset: int | None = Offset, view: Viewer = Depends(viewer)):
    rows = _visible_rows(view)
    decided = _decided()
    for r in rows:
        r["decision"] = decided.get(r["case_id"])
    if concern:
        keep = set(concern.split(","))
        rows = [r for r in rows if r["concern"] in keep]
    if status:
        rows = [r for r in rows if r["status"] in set(status.split(","))]
    if rm:
        rows = [r for r in rows if r["rm_id"] == rm]
    if sector:
        rows = [r for r in rows if r["sector"] == sector]
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r["customer_id"].lower() or ql in str(r["company_name"]) or ql in r["case_id"].lower()]
    rows.sort(key=lambda r: (-LEVEL_RANK.get(r["concern"], 0), -(r["priority_sar"] or 0), r["case_id"]))
    return ok(page(dict(today=str(SIM.engine.today.date()), cases=rows), "cases", limit, offset))


def _series(ctx, cid: str, measure: str, upto) -> list[dict]:
    p = ctx.preds[PRIMARY]
    s = p[(p.customer_id == cid) & (p.measure == measure) & (p.week_start <= pd.Timestamp(upto))].sort_values("week_start")
    out = []
    for r in s.itertuples():
        upper = None if pd.isna(r.yhat) else max(math.exp(r.yhat + r.sigma) - r.c, 0)
        out.append(dict(month=str(r.week_start.date()), actual=r.value_sar, expected=r.expected_sar, lower=r.lower_sar, upper=upper, z=r.z))
    return out


@app.get("/api/scenarios")
def demo_scenarios(view: Viewer = Depends(viewer)):
    """Demonstration stories picked by rule from the current cases this viewer may see. SYNTHETIC DATA."""
    e = SIM.engine
    with e.lock:
        return ok(dict(label=config.SYNTHETIC_LABEL, scenarios=scenarios(e, view.alert)))


@app.get("/api/cases/{case_id}")
def case_detail(case_id: str, request: Request, view: Viewer = Depends(viewer)):
    e = SIM.engine
    case_or_404(request, view, e, case_id)
    with e.lock:
        if case_id not in e.cases:
            raise HTTPException(404, "case not processed yet")
        c, a, inv, asm, ctx = e.cases[case_id], e.alerts[case_id], e.investigations[case_id], e.assessments.get(case_id), e.ctx
    dx, rep = inv.diagnosis, inv.report
    meas = _trigger(a)
    rc = recommendation_context(ctx, a, dx, rep)
    ints = ctx.events_upto(a.customer_id, a.as_of, days=120)
    months_after = (e._last_delivered_month() - pd.Timestamp(a.as_of).to_period("M").to_timestamp()).days // 28 if e._last_delivered_month() is not None else 0
    oc = outcome_after_monthly(ctx, a) if months_after >= 2 else None
    hist = SIM.decisions.all()
    hist = hist[hist.alert_id == case_id].to_dict("records") if len(hist) else []
    cust = ctx.customer(a.customer_id)
    return ok(dict(
        label=SIM_LABEL, today=str(e.today.date()), case=c.__dict__,
        customer=dict(customer_id=a.customer_id, company_name=cust.company_name, sector=cust.sector, size_band=cust.size_band,
                      rm_id=cust.rm_id, employees=cust.employees_count, revenue_band=cust.revenue_band, service_model=cust.service_model,
                      onboard_date=str(cust.onboard_date)),
        alert=to_jsonable(a), measure=meas, measure_label=MEAS_NAME.get(meas, meas),
        series=_series(ctx, a.customer_id, meas, a.as_of),
        story=story_block(ctx, a, dx.evidence), lead=lead_state(asm),
        diagnosis=to_jsonable(dx), report=to_jsonable(rep), gate=dict(passed=inv.gate.passed, failures=inv.gate.failures),
        assessment=asm.to_json() if asm else None,
        recommendation=to_jsonable(rc), playbook_alternatives=sorted(set(k for k, v in PLAYBOOK.items() if v.verdict == rep.verdict) | {"PB-INC-01"}),
        interactions=[dict(event_id=r.event_id, date=str(r.event_date.date()), type=r.event_type, channel=r.channel, text_ar=r.text_ar,
                           intent=r.intent, sentiment=r.sentiment, other_bank_reference=bool(r.other_bank_reference),
                           workbook_sentiment=r.sentiment_workbook, status=r.status) for r in ints.itertuples()],
        outcome=to_jsonable(oc) if oc is not None else dict(status="insufficient_follow_up",
                                                             note="Not enough months processed after this case yet. Nothing is shown before it happens."),
        decisions=hist, events=[ev.to_json() for ev in e.events if ev.case_id == case_id]))


@app.post("/api/cases/{case_id}/decision")
def decide(case_id: str, request: Request, body: dict = Body(...), view: Viewer = Depends(viewer)):
    e = SIM.engine
    case_or_404(request, view, e, case_id)
    view.require(request, "act")
    if view.on:                                    # who decided comes from the session, never from the request
        body = {**body, "rm_id": view.access.user.email}
    rep = e.investigations[case_id].report
    try:
        d = SIM.decisions.record(rep, body.get("rm_id", e.cases[case_id].customer_id), body["decision"], body["reason"], body.get("note", ""),
                                 final_action_id=body.get("action_id") if body["decision"] == "edit" else None)
    except ValueError as err:
        raise HTTPException(400, str(err))
    with e.lock:
        e._emit("rm.decision", "notice", f"RM decision recorded: {d.decision} ({d.reason}); action {d.final_action_id}.",
                customer_id=e.cases[case_id].customer_id, case_id=case_id, data={"decision": d.decision, "report_sha256": d.report_sha256})
    return ok(to_jsonable(d))


@app.post("/api/cases/{case_id}/local_report")
def local_report(case_id: str, request: Request, body: dict = Body(default={}), view: Viewer = Depends(viewer)):
    """Run the local open-weight model (qwen3:8b via Ollama) on this case. Falls back to the template if unavailable."""
    e = SIM.engine
    case_or_404(request, view, e, case_id)
    view.require(request, "local_report")
    inv = investigate(e.ctx, e.alerts[case_id], mode="local", language=body.get("lang", "en"))
    return ok(dict(mode=inv.mode, model=inv.model, error=inv.llm_error, tools_called=inv.tools_called, attempts=inv.attempts,
                   seconds=round(inv.seconds, 1), gate=dict(passed=inv.gate.passed, failures=inv.gate.failures),
                   first_attempt_failures=inv.first_attempt_failures, report=to_jsonable(inv.report)))


@app.get("/api/runtime")
def runtime_info(view: Viewer = Depends(viewer)):
    """What runs where: model, its fingerprint, the endpoint, and the egress guard's blocked-connection count."""
    from washeej import runtime
    return ok(runtime.describe())


@app.get("/api/cases/{case_id}/report")
def case_report(case_id: str, request: Request, view: Viewer = Depends(viewer)):
    """Everything the printable RM report shows, limited to data up to the case's cut-off. SYNTHETIC."""
    from washeej.api.case_report import build_report
    if view.on:
        case_or_404(request, view, SIM.engine, case_id)
    try:
        return ok(build_report(SIM.engine, case_id))
    except KeyError:
        raise HTTPException(404, "case not processed yet")


@app.get("/api/cases/{case_id}/report.pdf")
def case_report_pdf(case_id: str, request: Request, lang: str = "en", view: Viewer = Depends(viewer)):
    """The same report as a PDF, printed by the Edge/Chrome already on this machine (headless, 127.0.0.1 only)."""
    from washeej.api.case_report import render_pdf
    case_or_404(request, view, SIM.engine, case_id)
    extra = {}
    if view.on:       # the headless browser has no sign-in: give it a two-minute link to this one report, as this user
        extra["token"] = request.app.state.auth.sign({"u": view.access.user.email, "p": case_id, "exp": int(time.time()) + 120})
        audit_now(request, view.user_id, "report_pdf", "alert", case_id)
    try:
        pdf = render_pdf(str(request.base_url), case_id, lang, **extra)
    except (FileNotFoundError, RuntimeError, OSError, ValueError) as err:
        raise HTTPException(503, f"PDF engine unavailable ({err}); use the page's Print / Save as PDF instead")
    except subprocess.TimeoutExpired:
        raise HTTPException(503, "PDF engine timed out; use the page's Print / Save as PDF instead")
    name = f"WASHEEJ_case_{case_id}_{'ar' if lang == 'ar' else 'en'}_SYNTHETIC.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"',
                                                                "Cache-Control": "no-store"})


# ---------------------------------------------------------------------------------------------- customers
@app.get("/api/customers")
def customers(q: str | None = None, sector: str | None = None, rm: str | None = None, limit: int | None = Limit,
              offset: int | None = Offset, view: Viewer = Depends(viewer)):
    e = SIM.engine
    ctx = e.ctx
    if ctx is None:
        return ok(page(dict(customers=[]), "customers", limit, offset))
    rows = pd.DataFrame(_visible_rows(view))
    latest = rows.sort_values("data_month").groupby("customer_id").tail(1).set_index("customer_id") if len(rows) else pd.DataFrame()
    n_open = rows[rows.status == "open"].groupby("customer_id").size() if len(rows) else pd.Series(dtype=int)
    out = []
    for r in ctx.customers.itertuples():
        if not view.customer(r.customer_id) or sector and r.sector != sector or rm and r.rm_id != rm:
            continue
        if q and q.lower() not in r.customer_id.lower() and q not in str(r.company_name):
            continue
        lt = latest.loc[r.customer_id] if len(latest) and r.customer_id in latest.index else None
        out.append(dict(customer_id=r.customer_id, company_name=r.company_name, sector=r.sector, size_band=r.size_band, rm_id=r.rm_id,
                        products=sorted(e.ctx.products_asof(r.customer_id, e.today)) if e.ctx is not None else [],
                        latest_concern=None if lt is None else lt.concern, latest_case=None if lt is None else lt.case_id,
                        open_cases=int(n_open.get(r.customer_id, 0))))
    out.sort(key=lambda r: (-LEVEL_RANK.get(r["latest_concern"] or "normal", 0), r["customer_id"]))
    return ok(page(dict(customers=out), "customers", limit, offset))


@app.get("/api/customers/{cid}")
def customer_detail(cid: str, request: Request, view: Viewer = Depends(viewer)):
    customer_or_404(request, view, cid)
    e = SIM.engine
    ctx = e.ctx
    if ctx is None or cid not in set(ctx.customers.customer_id):
        raise HTTPException(404, "customer not delivered yet")
    last = e._last_delivered_month()
    cust = ctx.customer(cid)
    held = ctx.products_asof(cid, e.today)
    prod = ctx.products[ctx.products.customer_id == cid]
    rows = [r for r in _visible_rows(view) if r["customer_id"] == cid]
    m = ctx.upto(cid, last).copy()
    m["card_sales"] = m.pos_volume + m.ecom_volume
    raw_cols = ["inflow_amount", "outflow_amount", "own_transfer_out_other_banks", "payroll_employees", "card_sales", "avg_balance",
                "loan_outstanding", "dpd_days", "digital_logins", "active_users", "failed_txn_count"]
    ints = ctx.events_upto(cid, e.today, days=10_000)
    return ok(dict(
        label=SIM_LABEL, today=str(e.today.date()), last_delivered_month=None if last is None else str(last.date()),
        customer=dict(customer_id=cid, company_name=cust.company_name, sector=cust.sector, size_band=cust.size_band, rm_id=cust.rm_id,
                      employees=cust.employees_count, revenue_band=cust.revenue_band, service_model=cust.service_model,
                      onboard_date=str(cust.onboard_date), stc_group_customer=bool(cust.stc_group_customer),
                      other_banks_count=cust.other_banks_count),
        products=[dict(product_code=r.product_code, product_ar=r.product_code_ar, open_date=str(r.open_date.date()),
                       closed=None if pd.isna(r.close_date) or r.close_date > e.today else str(r.close_date.date()),
                       active=r.product_code in held) for r in prod.itertuples()],
        series={msr: _series(ctx, cid, msr, last) for msr in CORE if not ctx.preds[PRIMARY][(ctx.preds[PRIMARY].customer_id == cid)
                                                                                           & (ctx.preds[PRIMARY].measure == msr)].empty},
        monthly=[{**{"month": str(r["month"].date())}, **{c: r[c] for c in raw_cols}} for r in m.to_dict("records")],
        cases=rows,
        interactions=[dict(event_id=r.event_id, date=str(r.event_date.date()), type=r.event_type, channel=r.channel, text_ar=r.text_ar,
                           intent=r.intent, sentiment=r.sentiment, other_bank_reference=bool(r.other_bank_reference), status=r.status)
                      for r in ints.sort_values("event_date", ascending=False).itertuples()]))


# ---------------------------------------------------------------------------------------------- timeline
@app.get("/api/timeline/days")
def timeline_days(view: Viewer = Depends(viewer)):
    e = SIM.engine
    df = pd.DataFrame([dict(d=ev.sim_date, t=ev.type) for ev in e.events if view.event(ev)])
    if df.empty:
        return ok(dict(days=[]))
    g = df.groupby("d").t.agg(lambda s: dict(events=len(s), interactions=int((s == "record.interaction").sum()),
                                             snapshot=bool((s == "record.snapshot").any()),
                                             cases=int(s.isin(["case.created"]).sum()), suppressed=int((s == "case.suppressed").sum())))
    return ok(dict(days=[dict(date=k, **v) for k, v in g.items()]))


@app.get("/api/timeline/{day}")
def timeline_day(day: str, view: Viewer = Depends(viewer)):
    e = SIM.engine
    evs = [ev.to_json() for ev in e.events if ev.sim_date == day and view.event(ev)]
    d = pd.Timestamp(day)
    snap = None
    if d.day == e.snapshot_day and e.ctx is not None:
        m = d.to_period("M").to_timestamp() - pd.DateOffset(months=1)
        if d <= e.today and m >= e.source["monthly"].month.min():
            visible = e.ctx.monthly[e.ctx.monthly.customer_id.map(view.customer).astype(bool)]
            cur = visible[visible.month == m]
            prev = visible[visible.month == m - pd.DateOffset(months=1)]
            cols = ["inflow_amount", "payroll_amount", "pos_volume", "ecom_volume", "avg_balance", "own_transfer_out_other_banks"]
            tot = lambda f: {c: float(f[c].sum()) for c in cols}
            snap = dict(month=str(m.date()), rows=int(len(cur)), totals=tot(cur), previous_totals=tot(prev) if len(prev) else None,
                        note="Monthly aggregates for the month before this processing day. The dataset holds no daily financial records.")
    return ok(dict(day=day, processed=d < e.today, events=evs, snapshot=snap))


# ---------------------------------------------------------------------------------------------- evaluation and lab
@app.get("/api/evaluation")
def evaluation(request: Request, view: Viewer = Depends(viewer)):
    view.require(request, "evaluation")
    out = {}
    for n in TEAM_DATASETS:
        for kind, folder, prefix in (("phase3", "phase3", "phase3_eval_"), ("stage2", "team", "team_eval_")):
            f = config.RESULTS / folder / f"{prefix}{n}.json"
            if f.exists():
                out.setdefault(n, {})[kind] = json.loads(f.read_text(encoding="utf-8"))
    ar = config.RESULTS / "team" / "arabic_eval.json"
    return ok(dict(label=config.SYNTHETIC_LABEL, results=out, arabic=json.loads(ar.read_text(encoding="utf-8")) if ar.exists() else None,
                   design={"development": ["team_v1", "team_gen_dev"], "independent_holdout": ["team_gen_holdout (Stage 2)",
                                                                                         "team_gen_holdout2 (Phase 3, scored once)"]}))


@app.get("/api/lab")
def lab(request: Request, dataset: str = "team_gen_dev", scenario: str | None = None, view: Viewer = Depends(viewer)):
    """Expected scenario vs what WASHEEJ concluded, per customer. EVALUATION ONLY: computed in eval/lab.py
    after a full engine run; the answer key never reaches the engine."""
    view.require(request, "scenario_lab")
    if dataset not in TEAM_DATASETS:          # the name becomes part of a file path
        raise HTTPException(404, "unknown dataset")
    from eval.lab import lab_report
    return ok(lab_report(dataset, scenario))


# ---------------------------------------------------------------------------------------------- static frontend
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")
    fonts = WEB / "fonts"
    if fonts.exists():
        app.mount("/fonts", StaticFiles(directory=fonts), name="fonts")

    @app.get("/{path:path}")
    def spa(path: str):
        # only files inside the built web app: the address can contain "..", backslashes or a drive letter
        f = (WEB / path).resolve()
        if path and f.is_relative_to(WEB.resolve()) and f.is_file():
            return FileResponse(f)
        # the page shell must never be cached: after a rebuild it names new hashed asset files
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

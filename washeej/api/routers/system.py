"""Meta, simulation control, the live event stream and the runtime description (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Body, Depends, Request
from washeej.api.refusal import refuse
from fastapi.responses import StreamingResponse

from washeej import config
from washeej.api.core import SIM, _clean, _snapshot, ok, with_i18n
from washeej.live.engine import SIM_LABEL
from washeej.ops.access import Viewer, viewer
from washeej.playbook import PLAYBOOK
from washeej.team.concern import EXPLANATIONS, LABEL, LEVEL_LABEL, LEVELS, RULES
from washeej.team.tools import MEAS_NAME
from washeej.workflow import REASONS

router = APIRouter()


@router.get("/api/meta")
def meta(view: Viewer = Depends(viewer)):
    return ok(dict(label=SIM_LABEL, synthetic=config.SYNTHETIC_LABEL, datasets=SIM.available(), levels=LEVELS,
                   level_labels=LEVEL_LABEL, explanations={k: LABEL[k] for k in EXPLANATIONS}, rules=RULES,
                   measures=MEAS_NAME, playbook={k: dict(title=v.title, verdict=v.verdict.value, steps=v.steps, never=v.never)
                                                  for k, v in PLAYBOOK.items()},
                   reasons=REASONS))


@router.get("/api/state")
def state(view: Viewer = Depends(viewer)):
    return ok(_snapshot(view))


@router.post("/api/sim/control")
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
        raise refuse(400, "unknown_action", f"unknown action {act}")
    return ok(_snapshot(view))


@router.get("/api/stream")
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


@router.get("/api/runtime")
def runtime_info(view: Viewer = Depends(viewer)):
    """What runs where: model, its fingerprint, the endpoint, and the egress guard's blocked-connection count."""
    from washeej import runtime
    return ok(runtime.describe())

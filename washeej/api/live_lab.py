"""/api/live: the live simulation lab (washeej/live/lab.py). SYNTHETIC DATA SIMULATION.

Separate from the product's engine: each person gets their own lab; nothing here writes cases, decisions or workflow.
In platform mode only roles with the `live_lab` capability (analyst, supervisor) may use it; inside the lab they see every
customer of the chosen synthetic dataset (portfolio grants describe team_v1 only). Post-run evaluation needs the
`evaluation` capability and runs eval/live_eval.py, the only code here that opens a dataset's answer key.
"""
from __future__ import annotations

import asyncio
import io
import json
import math
import re
import threading

import numpy as np
import pandas as pd
from fastapi import APIRouter, Body, Depends, Request
from washeej.api.refusal import refuse
from fastapi.responses import Response, StreamingResponse

from washeej import model_e2
from washeej.live import sources
from washeej.live.lab import IncompatibleDataset, LabSessions
from washeej.ops.access import Viewer, audit_now, viewer

router = APIRouter(prefix="/api/live")
LABS = LabSessions(limit=3)
MAX_IMPORT_BYTES = 25 * 1024 * 1024
IMPORT_FILES = ("customers", "monthly", "events", "products", "coverage")


def _scrub(x):
    if isinstance(x, dict):
        return {str(k): _scrub(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_scrub(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(x) or math.isinf(x) else float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (pd.Timestamp,)):
        return None if pd.isna(x) else x.isoformat()
    if x is pd.NaT or x is pd.NA:
        return None
    return x


def out(x) -> Response:
    return Response(json.dumps(_scrub(x), ensure_ascii=False, default=str), media_type="application/json")


def lab_user(request: Request, view: Viewer = Depends(viewer)) -> Viewer:
    view.require(request, "live_lab")
    return view


def _lab(view: Viewer):
    return LABS.get(f"user:{view.user_id}" if view.on else "local")


def _model(lab, wait: bool) -> dict | None:
    """Stage 7 V2-G block (washeej/model_e2). None, and nothing added to any answer, while WASHEEJ_MODEL_E2 is off."""
    e = lab.engine
    if e is None or not model_e2.on():
        return None
    return model_e2.lab_view(e.dataset, e.today, dict(e.cases), wait=wait)


@router.get("/datasets")
def datasets(view: Viewer = Depends(lab_user)):
    return out(dict(datasets=sources.discover(), loaded=_lab(view).engine.dataset if _lab(view).engine else None))


@router.get("/datasets/{name}/check")
def check(name: str, view: Viewer = Depends(lab_user)):
    try:
        sources.folder(name)
    except ValueError:
        raise refuse(404, "unknown_dataset")
    frames, feeds, rep = sources.load(name, raw=False)
    info = next((d for d in sources.discover() if d["name"] == name), None)
    if info is None:
        raise refuse(404, "unknown_dataset")
    return out(dict(report=rep.to_json(), info=info))


@router.post("/control")
def control(request: Request, body: dict = Body(...), view: Viewer = Depends(lab_user)):
    lab = _lab(view)
    act = body.get("action")
    try:
        if act == "speed":
            lab.speed(body.get("unit", lab.unit), float(body.get("rate", lab.rate)))
        if act == "load":
            name = str(body.get("dataset", ""))
            if not any(d["name"] == name for d in sources.discover()):
                raise refuse(404, "unknown_dataset")
            lab.load(name, body.get("start") or None, body.get("end") or None, raw=bool(body.get("raw", True)))
            if model_e2.on():                                       # V2-G scores in the background; the replay does not wait
                threading.Thread(target=model_e2.scored, args=(name,), daemon=True).start()
            if view.on:
                audit_now(request, view.user_id, "live_lab_load", "dataset", name)
        elif lab.engine is None and act not in ("speed", None):
            raise refuse(409, "choose_dataset_first")
        elif act == "reset":
            lab.reset()
        elif act in ("start", "resume"):
            lab.start()
        elif act == "pause":
            lab.pause()
        elif act == "step":
            lab.step(str(body.get("unit", "record")) if body.get("unit") in ("record", "day", "month") else "record")
        elif act == "run_all":
            lab.speed(lab.unit, 0)
            lab.start()
        elif act not in ("speed", None):
            raise refuse(400, "unknown_action")
    except IncompatibleDataset as err:
        return Response(json.dumps(dict(error="incompatible", report=_scrub(err.report.to_json())), ensure_ascii=False),
                        status_code=422, media_type="application/json")
    except ValueError as err:
        raise refuse(400, "lab_request_invalid", str(err))
    return out(lab.state())


@router.get("/state")
def state(view: Viewer = Depends(lab_user)):
    lab = _lab(view)
    s, block = lab.state(), _model(lab, wait=True)
    if block is not None:
        s["model_e2"] = block
    return out(s)


@router.get("/stream")
async def stream(request: Request, after: int = 0, view: Viewer = Depends(lab_user)):
    lab = _lab(view)

    async def gen():
        last, engine_id, tick = after, id(lab.engine), 0
        yield "retry: 2000\n\n"
        while not await request.is_disconnected():
            e = lab.engine
            if id(e) != engine_id or (e is not None and last > e.seq):
                engine_id, last = id(e), 0
                yield "event: reset\ndata: {}\n\n"
            batch = e.since(last) if e is not None else []
            for ev in batch:
                last = ev.seq
                yield f"id: {ev.seq}\nevent: lab\ndata: {json.dumps(_scrub(ev.to_json()), ensure_ascii=False, default=str)}\n\n"
            tick += 1
            if tick % 3 == 0 or batch:
                st, block = lab.state(), _model(lab, wait=False)
                if block is not None:
                    st["model_e2"] = block
                yield f"event: state\ndata: {json.dumps(_scrub(st), ensure_ascii=False, default=str)}\n\n"
            if not batch:
                await asyncio.sleep(0.3)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/customers")
def customers(q: str = "", view: Viewer = Depends(lab_user)):
    e = _lab(view).engine
    if e is None:
        return out(dict(customers=[]))
    cu = e.source["customers"]
    rows = []
    for r in cu.itertuples():
        cid = str(r.customer_id)
        name = getattr(r, "company_name", None)
        if q and q.lower() not in cid.lower() and q not in str(name or ""):
            continue
        th, st = e.threads.get(cid), e.state.get(cid) or {}
        rows.append(dict(customer_id=cid, company_name=None if pd.isna(name) else str(name), sector=str(r.sector),
                         concern=th["concern"] if th else None, case_id=th["case_id"] if th else None, records=st.get("records", 0)))
    order = {"high_priority": 0, "early_warning": 1, "monitor": 2, "inconclusive": 3, "contextual_change": 4, "normal": 5}
    rows.sort(key=lambda x: (order.get(x["concern"], 9), -x["records"], x["customer_id"]))
    block = _model(_lab(view), wait=True)
    if block and block["applicable"]:
        flagged = model_e2.flagged_customers(block)
        for row in rows[:300]:
            if row["customer_id"] in flagged:
                row["model_e2"] = dict(label=model_e2.LABEL, data_months=flagged[row["customer_id"]])
    return out(dict(customers=rows[:300], total=len(rows)))


@router.get("/customers/{cid}")
def customer(cid: str, view: Viewer = Depends(lab_user)):
    e = _lab(view).engine
    c = e.customer(cid) if e is not None else None
    if c is None:
        raise refuse(404, "customer_not_in_dataset")
    block = _model(_lab(view), wait=True)
    if block and block["applicable"]:
        months = model_e2.flagged_customers(block).get(cid)
        if months:
            c["model_e2"] = dict(label=model_e2.LABEL, data_months=months)
    return out(c)


@router.get("/evaluation")
def evaluation(request: Request, view: Viewer = Depends(lab_user)):
    """Detected outcomes against the dataset's answer key: only after the replay has finished."""
    view.require(request, "evaluation")
    e = _lab(view).engine
    if e is None or not e.finished:
        raise refuse(409, "finish_replay_first")
    from eval.live_eval import evaluate                     # the only place the answer key is read
    res = evaluate(e)
    if view.on:
        audit_now(request, view.user_id, "live_lab_evaluation", "dataset", e.dataset)
    return out(res)


@router.post("/import")
async def import_dataset(request: Request, view: Viewer = Depends(lab_user)):
    """A dataset as CSV text: {"name": "...", "files": {"customers": "...", "monthly": "...", ...}}. Checked before anything is
    written; written only as a new folder imported_<name>/public; never an answer key."""
    size = int(request.headers.get("content-length") or 0)
    if size > MAX_IMPORT_BYTES:
        raise refuse(413, "import_too_large")
    raw = await request.body()
    if len(raw) > MAX_IMPORT_BYTES:
        raise refuse(413, "import_too_large")
    try:
        body = json.loads(raw)
        name = str(body.get("name", "")).strip().lower()
        files = body.get("files") or {}
    except (ValueError, AttributeError):
        raise refuse(400, "import_bad_json")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", name):
        raise refuse(400, "import_bad_name")
    if not isinstance(files, dict) or set(files) - set(IMPORT_FILES) or not {"customers", "monthly"} <= set(files):
        raise refuse(400, "import_missing_files", f"files: customers and monthly are required; allowed: {', '.join(IMPORT_FILES)}")
    frames = {}
    for k, text in files.items():
        if not isinstance(text, str) or not text.strip():
            continue
        try:
            frames[k] = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=True)
        except Exception as err:
            raise refuse(400, "import_bad_csv", f"{k}: not a readable CSV ({err})")
    for k in list(frames):
        f = frames[k]
        f.columns = [str(c).strip() for c in f.columns]
    checked, rep = sources.check(frames, f"imported_{name}")
    if checked is None:
        return Response(json.dumps(dict(ok=False, report=_scrub(rep.to_json())), ensure_ascii=False), status_code=422,
                        media_type="application/json")
    try:
        path = sources.save_import(name, checked, rep)
    except FileExistsError:
        raise refuse(409, "dataset_exists")
    if view.on:
        audit_now(request, view.user_id, "live_lab_import", "dataset", path.name)
    return out(dict(ok=True, dataset=path.name, report=rep.to_json()))

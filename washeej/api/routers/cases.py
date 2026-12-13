"""Case list, case page, RM decision, local report and the printable report (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import subprocess
import time

import pandas as pd
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import Response

from washeej import config
from washeej.agent import investigate
from washeej.api.core import LEVEL_RANK, SIM, _decided, _series, _visible_rows, ok
from washeej.api.paging import Limit, Offset, page
from washeej.api.story import lead_state, scenarios, story_block
from washeej.live.engine import SIM_LABEL
from washeej.ops.access import Viewer, audit_now, case_or_404, viewer
from washeej.playbook import PLAYBOOK
from washeej.schemas import to_jsonable
from washeej.team.outcome import outcome_after_monthly
from washeej.team.tools import MEAS_NAME, _trigger
from washeej.workflow import recommendation_context

router = APIRouter()


@router.get("/api/cases")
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


@router.get("/api/scenarios")
def demo_scenarios(view: Viewer = Depends(viewer)):
    """Demonstration stories picked by rule from the current cases this viewer may see. SYNTHETIC DATA."""
    e = SIM.engine
    with e.lock:
        return ok(dict(label=config.SYNTHETIC_LABEL, scenarios=scenarios(e, view.alert)))


@router.get("/api/cases/{case_id}")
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


@router.post("/api/cases/{case_id}/decision")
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


@router.post("/api/cases/{case_id}/local_report")
def local_report(case_id: str, request: Request, body: dict = Body(default={}), view: Viewer = Depends(viewer)):
    """Run the local open-weight model (qwen3:8b via Ollama) on this case. Falls back to the template if unavailable."""
    e = SIM.engine
    case_or_404(request, view, e, case_id)
    view.require(request, "local_report")
    inv = investigate(e.ctx, e.alerts[case_id], mode="local", language=body.get("lang", "en"))
    return ok(dict(mode=inv.mode, model=inv.model, error=inv.llm_error, tools_called=inv.tools_called, attempts=inv.attempts,
                   seconds=round(inv.seconds, 1), gate=dict(passed=inv.gate.passed, failures=inv.gate.failures),
                   first_attempt_failures=inv.first_attempt_failures, report=to_jsonable(inv.report)))


@router.get("/api/cases/{case_id}/report")
def case_report(case_id: str, request: Request, view: Viewer = Depends(viewer)):
    """Everything the printable RM report shows, limited to data up to the case's cut-off. SYNTHETIC."""
    from washeej.api.case_report import build_report
    if view.on:
        case_or_404(request, view, SIM.engine, case_id)
    try:
        return ok(build_report(SIM.engine, case_id))
    except KeyError:
        raise HTTPException(404, "case not processed yet")


@router.get("/api/cases/{case_id}/report.pdf")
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

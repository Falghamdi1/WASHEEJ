"""Relationship-manager case report: the payload behind the printable page, and its PDF. SYNTHETIC DATA.

Rules the report follows (tests/test_case_report.py):
  * nothing dated after the case's data cut-off (alert.as_of) is used: no later months, messages or product
    changes, and never the extract-time product status;
  * no new figures: every number is a detector result (alert measures, expected ranges) or an evidence value
    the gate already checked; the narrative parts are the gate-checked ten answers and evidence texts;
  * a SHA-256 fingerprint over the content lets anyone check that a printed copy matches the case record.

PDF: the printable page is rendered by a Chromium-family browser already installed on this machine
(Edge or Chrome) in headless mode, against this server on 127.0.0.1 only, with background networking off and
every host name except this machine made unresolvable. If no such browser is found the API answers 503 and
the page falls back to the browser's own print dialog (Save as PDF).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

from washeej import config, s4
from washeej.context import PRIMARY
from washeej.schemas import to_jsonable
from washeej.team.tools import MEAS_NAME, _trigger
from washeej.workflow import recommendation_context, report_hash

TIMELINE_MEASURES = ("inflow_amount", "payroll_amount", "card_sales", "avg_balance")
TIMELINE_MONTHS = 18
MESSAGE_DAYS = 365


def _f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _evidence_groups(dx) -> dict:
    lead = dx.verdict.value if dx.verdict.value != "inconclusive" else max(dx.hypotheses, key=lambda h: h.score).name
    item = lambda e: dict(evidence_id=e.evidence_id, tool=e.tool, hypothesis=e.hypothesis, direction=e.direction,
                          strength=round(e.strength, 2), text=e.text)
    av = [e for e in dx.evidence if e.available]
    sup = sorted([e for e in av if e.direction == "for" and e.hypothesis == lead], key=lambda e: -e.strength)
    ag = sorted([e for e in av if (e.hypothesis == lead and e.direction == "against")
                 or (e.hypothesis not in (lead, "none") and e.direction == "for")], key=lambda e: -e.strength)
    miss = [e.text for e in dx.evidence if not e.available]
    miss += [m for m in dx.missing_evidence if m not in miss]
    if s4.on("E"):          # Stage 4 Part E: each item's type; unreliable and tool-error items never listed as support
        from washeej.evidence_types import types_for
        ty = dict(zip([e.evidence_id for e in dx.evidence], types_for(dx.evidence)))
        typed = lambda e: dict(item(e), type=ty[e.evidence_id])
        keep = lambda es: [typed(e) for e in es if ty[e.evidence_id] in ("supporting", "contradicting", "neutral")]
        return dict(lead=lead, supports=keep(sup), against=keep(ag),
                    unreliable=[typed(e) for e in dx.evidence if ty[e.evidence_id] == "unreliable"],
                    unavailable=[typed(e) for e in dx.evidence if ty[e.evidence_id] == "unavailable: tool error"],
                    missing=[m for m in dx.missing_evidence if not m.startswith("Tool ")])
    return dict(lead=lead, supports=[item(e) for e in sup], against=[item(e) for e in ag], missing=miss)


def build_report(engine, case_id: str) -> dict:
    with engine.lock:
        if case_id not in engine.cases:
            raise KeyError(case_id)
        c, a, inv, asm, ctx = (engine.cases[case_id], engine.alerts[case_id], engine.investigations[case_id],
                               engine.assessments.get(case_id), engine.ctx)
    dx, rep = inv.diagnosis, inv.report
    cid = a.customer_id
    cutoff = pd.Timestamp(a.as_of)
    month = cutoff.to_period("M").to_timestamp()
    first = month - pd.DateOffset(months=TIMELINE_MONTHS - 1)
    cust = ctx.customer(cid)
    meas = _trigger(a)

    # ---------------------------------------------------------------- timeline series (detector output, <= cut-off)
    p = ctx.preds[PRIMARY]
    p = p[(p.customer_id == cid) & (p.week_start >= first) & (p.week_start <= month)]
    timeline = []
    for m in dict.fromkeys((meas, *TIMELINE_MEASURES)):
        s = p[p.measure == m].sort_values("week_start")
        if s.empty or not (s.value_sar.fillna(0) > 0).any():
            continue
        pts = []
        for r in s.itertuples():
            upper = None if pd.isna(r.yhat) else max(math.exp(r.yhat + r.sigma) - r.c, 0)
            pts.append(dict(month=str(r.week_start.date()), actual=_f(r.value_sar), expected=_f(r.expected_sar),
                            lower=_f(r.lower_sar), upper=_f(upper)))
        timeline.append(dict(measure=m, label=MEAS_NAME.get(m, m), points=pts))
        if len(timeline) == 4:
            break

    # ---------------------------------------------------------------- dated events (<= cut-off)
    events = []
    ev = ctx.events[(ctx.events.customer_id == cid) & (ctx.events.event_date <= cutoff)
                    & (ctx.events.event_date > cutoff - pd.Timedelta(days=MESSAGE_DAYS))]
    for r in ev.sort_values("event_date").itertuples():
        events.append(dict(date=str(r.event_date.date()), kind="message", id=r.event_id, type=r.event_type, text_ar=r.text_ar,
                           intent=r.intent, other_bank_reference=bool(r.other_bank_reference)))
    pr = ctx.products[ctx.products.customer_id == cid]
    for r in pr.itertuples():
        for kind, d in (("product_opened", r.open_date), ("product_closed", r.close_date)):
            if pd.notna(d) and first <= pd.Timestamp(d) <= cutoff:
                events.append(dict(date=str(pd.Timestamp(d).date()), kind=kind, id=r.product_id, product=r.product_code))
    not_received = []
    if ctx.coverage is not None:
        cv = ctx.coverage[(ctx.coverage.customer_id == cid) & (ctx.coverage.status != "received") & (ctx.coverage.month <= month)]
        not_received = [str(m.date()) for m in sorted(cv.month)]
        for m in not_received:
            if pd.Timestamp(m) >= first:
                events.append(dict(date=m, kind="month_not_received", id=None))
    events.sort(key=lambda x: (x["date"], x["kind"]))

    # ---------------------------------------------------------------- the rest, all from the case record
    rc = recommendation_context(ctx, a, dx, rep)
    hist = ctx.upto(cid, month)
    dec = engine_decision(case_id)
    q = asm.questions if asm else {}
    payload = dict(
        label=config.SYNTHETIC_LABEL, case_id=case_id,
        customer=dict(customer_id=cid, company_name=str(cust.company_name), sector=str(cust.sector), size_band=str(cust.size_band),
                      rm_id=str(cust.rm_id), employees=_f(cust.employees_count), revenue_band=str(cust.revenue_band),
                      onboard_date=str(cust.onboard_date)),
        summary=dict(concern=c.concern, primary_explanation=asm.primary_explanation if asm else None,
                     breadth=asm.breadth if asm else None, families=asm.families if asm else [],
                     suppressed=bool(asm.suppressed) if asm else False, suppression_reason=asm.suppression_reason if asm else None,
                     headline=rep.headline, trigger=c.trigger, action_id=rc.action_id, action_title=rc.action_title,
                     first_step=rc.steps[0] if rc.steps else None),
        figures=[dict(measure=m.measure, label=MEAS_NAME.get(m.measure, m.measure), actual_sar=m.actual_sar,
                      expected_sar=m.expected_sar, change_pct=m.change_pct, months_below=m.weeks_below_band,
                      months_in_window=m.weeks_in_window) for m in a.measures],
        window=dict(start=str(a.window.start), end=str(a.window.end)), trigger_measure=meas,
        timeline=timeline, events=events,
        evidence=_evidence_groups(dx),
        explanations=[dict(name=e.name, label=e.label, support=e.support, against=e.against, score=e.score, status=e.status)
                      for e in sorted(asm.explanations, key=lambda e: (-e.score, -e.support))] if asm else [],
        questions=q,
        uncertainty=dict(confidence=dx.confidence, history_months=int(len(hist)), months_not_received=not_received,
                         calendar_events_in_window=list(a.calendar_overlap), missing=_evidence_groups(dx)["missing"],
                         missing_information=q.get("missing_information"), why_this_level=q.get("why_this_level")),
        recommendation=to_jsonable(rc),
        decision=dec,
        method=dict(data_cutoff=str(cutoff.date()), data_month=str(month.date()), processed_on=c.opened_on,
                    detector=a.detector, tier=a.tier, corroborated_by=list(a.corroborated_by), diagnosis_rule=dx.rule,
                    verdict=dx.verdict.value, level_rule=asm.rule if asm else None, written_by=rep.generated_by,
                    gate_passed=inv.gate.passed, questions_checked=bool(asm.questions_checked) if asm else False,
                    report_sha256=report_hash(rep)),
    )
    payload["fingerprint"] = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
                                            .encode("utf-8")).hexdigest()
    return payload


def engine_decision(case_id: str) -> dict | None:
    from washeej.api.server import SIM   # the decision log lives with the simulation
    h = SIM.decisions.all()
    if not len(h):
        return None
    h = h[h.alert_id == case_id]
    if not len(h):
        return None
    r = h.iloc[-1]
    return dict(decided_at=str(r.decided_at), decision=r.decision, reason=r.reason, final_action_id=r.final_action_id,
                rm_id=r.rm_id, report_sha256=r.report_sha256)


# ==================================================================================================== PDF
# Chrome first: on some Windows setups msedge.exe hands the job to an already-running Edge and exits without printing.
_CANDIDATES = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")


def find_browser() -> str | None:
    env = os.environ.get("WASHEEJ_PDF_BROWSER")
    if env:
        return None if env.lower() == "none" or not Path(env).exists() else env
    for p in _CANDIDATES:
        if Path(p).exists():
            return p
    for n in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        w = shutil.which(n)
        if w:
            return w
    return None


def browser_args(url: str, out_pdf: str, profile_dir: str) -> list[str]:
    host = urlparse(url).hostname
    if host not in ("127.0.0.1", "::1"):
        raise ValueError(f"the PDF engine may only open this machine (127.0.0.1), not {host!r}")
    return ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--disable-component-update", "--disable-sync", "--disable-extensions",
            "--disable-default-apps", "--disable-domain-reliability", "--disable-breakpad", "--metrics-recording-only",
            "--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication,InterestFeedContentSuggestions",
            "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "--no-proxy-server",
            f"--user-data-dir={profile_dir}", "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=20000", f"--print-to-pdf={out_pdf}", url]


def render_pdf(base_url: str, case_id: str, lang: str = "en", timeout: float = 90, token: str | None = None) -> bytes:
    exe = find_browser()
    if not exe:
        raise FileNotFoundError("no local Edge or Chrome found")
    u = urlparse(base_url)
    url = f"http://127.0.0.1:{u.port or 80}/cases/{case_id}/report?lang={'ar' if lang == 'ar' else 'en'}&print=1"
    if token:                       # platform mode: load the report as the signed-in user (washeej/api/auth.py print_link)
        url += f"&print_token={token}"
    td = tempfile.mkdtemp(prefix="washeej_pdf_")
    try:
        out = str(Path(td) / "report.pdf")
        subprocess.run([exe, *browser_args(url, out, str(Path(td) / "profile"))], timeout=timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        data = Path(out).read_bytes() if Path(out).exists() else b""
    finally:   # Edge can still hold its profile for a moment on Windows; a leftover temp folder is not an error
        shutil.rmtree(td, ignore_errors=True)
    if not data.startswith(b"%PDF"):
        raise RuntimeError("the local browser engine did not produce a PDF")
    return data

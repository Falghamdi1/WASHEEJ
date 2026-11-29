"""Chronological processing engine: WASHEEJ processes synthetic records in the order they would arrive.
SYNTHETIC DATA SIMULATION. Not connected to any STC Bank system.

What arrives, and when (no daily financial activity is invented):
  * a monthly snapshot row for month M        -> delivered on processing day `snapshot_day` of month M+1
    (it is an aggregate for M; it is never split into days)
  * an interaction event dated D              -> delivered on day D (its real date in the dataset)
  * a data-coverage row for month M           -> delivered with the snapshot for M
  * a product closure on date D               -> the closure becomes visible on day D (before that the
    product is shown as open: nobody knows it will close)

The detection context is rebuilt only from DELIVERED records, so the detector cannot see a later row:
it has not been loaded yet. Every step emits a typed event to an append-only log; the UI only shows
these events (it never invents activity). A full run reproduces the batch alerts exactly (tested).
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.agent import investigate
from washeej.playbook import PLAYBOOK
from washeej.schemas import Alert
from washeej.team.concern import LEVEL_LABEL, assess
from washeej.team.context import TeamContext, read_public, team_dataset_dir
from washeej.team.tools import MEAS_NAME, _trigger

SIM_LABEL = "SYNTHETIC DATA SIMULATION: synthetic records replayed in time order. Not a live STC Bank connection."


@dataclass
class Event:
    seq: int
    type: str
    sim_date: str                   # simulated processing date (when the engine handled it)
    data_date: str | None           # the date the source record describes (dataset date), if any
    severity: str                   # info | notice | warning | alert
    message: str
    customer_id: str | None = None
    case_id: str | None = None
    data: dict = field(default_factory=dict)
    wall_time: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="milliseconds"))

    def to_json(self) -> dict:
        return self.__dict__.copy()


@dataclass
class Case:
    case_id: str
    customer_id: str
    opened_on: str                  # simulated processing date
    data_month: str                 # month end the case is about
    tier: str
    trigger: str
    verdict: str
    confidence: str
    status: str                     # open | suppressed
    suppression_reason: str | None
    action_id: str
    action_title: str
    headline: str
    concern: str | None = None      # filled by the concern-level layer (Phase 3D)
    detector: str = ""
    extra: dict = field(default_factory=dict)


class Engine:
    def __init__(self, dataset: str = "team_v1", snapshot_day: int = 1, start: str | None = None, end: str | None = None,
                 ignore_coverage: bool = False, log_dir: Path | None = None):
        self.dataset = dataset
        self.snapshot_day = snapshot_day
        self.ignore_coverage = ignore_coverage
        self.source = read_public(dataset, ignore_coverage=ignore_coverage)      # the "source systems"
        mo = self.source["monthly"]
        first, last = mo.month.min(), mo.month.max()
        self.start = pd.Timestamp(start) if start else first
        self.end = pd.Timestamp(end) if end else (last + pd.DateOffset(months=1) + pd.Timedelta(days=snapshot_day - 1))
        self.log_dir = Path(log_dir or config.SYNTH / "live_runs")
        self.lock = threading.RLock()
        self.new_event = threading.Condition(self.lock)
        self.reset()

    # ------------------------------------------------------------------ state
    def reset(self) -> None:
        with self.lock:
            self.today = self.start
            self.events: list[Event] = []
            self.cases: dict[str, Case] = {}
            self.alerts: dict[str, Alert] = {}
            self.investigations: dict = {}
            self.assessments: dict = {}
            self.ctx: TeamContext | None = None
            self.delivered = {"monthly": 0, "events": 0, "coverage": 0}
            self.stats = dict(records_processed=0, snapshots=0, interactions=0, customers_monitored=0, checks=0, candidates=0,
                              cases_open=0, cases_suppressed=0, cases_inconclusive=0, dq_warnings=0, days_processed=0, wall_seconds=0.0)
            self.status = "ready"
            self._coverage_note_sent = False
            self.run_id = f"{self.dataset}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
            self._emit("sim.reset", "notice", f"Simulation ready on {self.dataset}: {self.start:%d %b %Y} to {self.end:%d %b %Y}. {SIM_LABEL}",
                       data={"dataset": self.dataset, "start": str(self.start.date()), "end": str(self.end.date()),
                             "snapshot_day": self.snapshot_day})

    def _emit(self, type_: str, severity: str, message: str, customer_id=None, case_id=None, data_date=None, data=None) -> Event:
        e = Event(seq=len(self.events) + 1, type=type_, sim_date=str(self.today.date()), data_date=data_date, severity=severity,
                  message=message, customer_id=customer_id, case_id=case_id, data=data or {})
        self.events.append(e)
        self.new_event.notify_all()
        return e

    @property
    def finished(self) -> bool:
        return self.today > self.end

    # ------------------------------------------------------------------ what has been delivered
    def _delivered_frames(self) -> dict:
        s = self.source
        last_month = self._last_delivered_month()
        mo = s["monthly"][s["monthly"].month <= last_month] if last_month is not None else s["monthly"].iloc[0:0]
        ev = s["events"][s["events"].event_date <= self.today]
        cov = None
        if s["coverage"] is not None:
            cov = s["coverage"][s["coverage"].month <= last_month] if last_month is not None else s["coverage"].iloc[0:0]
        pr = s["products"].copy()
        future = pr.close_date.notna() & (pr.close_date > self.today)       # a closure not yet happened is unknown
        pr.loc[future, "close_date"] = pd.NaT
        return {"customers": s["customers"], "products": pr, "monthly": mo, "events": ev, "coverage": cov}

    def _last_delivered_month(self) -> pd.Timestamp | None:
        """Latest month M whose snapshot has arrived: M's snapshot arrives on day `snapshot_day` of M+1."""
        m = (self.today - pd.Timedelta(days=self.snapshot_day - 1)).to_period("M").to_timestamp() - pd.DateOffset(months=1)
        first = self.source["monthly"].month.min()
        return m if m >= first else None

    # ------------------------------------------------------------------ one day
    def step_day(self) -> list[Event]:
        with self.lock:
            if self.finished:
                return []
            t0 = time.perf_counter()
            n0 = len(self.events)
            day = self.today
            # 1. interactions dated today (real dates in the dataset)
            ev = self.source["events"]
            todays = ev[ev.event_date.dt.normalize() == day]
            for r in todays.itertuples():
                self.stats["interactions"] += 1
                self.stats["records_processed"] += 1
                flag = "; mentions another bank or provider" if r.other_bank_reference else ""
                sev = "notice" if r.intent in ("exit_signal", "external_offer", "service_failure", "complaint", "distress") else "info"
                self._emit("record.interaction", sev, f"Customer message received ({r.event_type.replace('_', ' ')}): reads as {r.intent.replace('_', ' ')}{flag}.",
                           customer_id=r.customer_id, data_date=str(r.event_date.date()),
                           data={"event_id": r.event_id, "intent": r.intent, "sentiment": r.sentiment, "channel": r.channel,
                                 "other_bank_reference": bool(r.other_bank_reference), "text_ar": r.text_ar})
            # 2. monthly snapshot due today?
            if day.day == self.snapshot_day:
                m = day.to_period("M").to_timestamp() - pd.DateOffset(months=1)
                rows = self.source["monthly"][self.source["monthly"].month == m]
                if len(rows):
                    self._process_snapshot(m, rows)
            self.stats["days_processed"] += 1
            self.stats["wall_seconds"] += time.perf_counter() - t0
            self.today = day + pd.Timedelta(days=1)
            if self.finished:
                self.status = "completed"
                self._emit("sim.completed", "notice", f"Simulation completed: {self.stats['days_processed']} days, "
                           f"{self.stats['records_processed']} records, {len(self.cases)} cases.", data=dict(self.stats))
            return self.events[n0:]

    def run_until(self, until: str | pd.Timestamp | None = None) -> None:
        stop = pd.Timestamp(until) if until is not None else self.end
        while not self.finished and self.today <= stop:
            self.step_day()

    # ------------------------------------------------------------------ month-end review
    def _process_snapshot(self, m: pd.Timestamp, rows: pd.DataFrame) -> None:
        dd = str((m + pd.offsets.MonthEnd(0)).date())
        self.stats["snapshots"] += 1
        self.stats["records_processed"] += len(rows)
        self._emit("record.snapshot", "info", f"Monthly figures for {m:%b %Y} arrived for {len(rows)} customers "
                   "(monthly totals, not daily activity).", data_date=dd, data={"month": str(m.date()), "rows": len(rows)})
        cov = self.source["coverage"]
        if cov is None and not self._coverage_note_sent:
            self._coverage_note_sent = True
            self.stats["dq_warnings"] += 1
            self._emit("dq.coverage_unknown", "warning", "Feed completeness is not recorded in this dataset: reported zeros are taken as "
                       "observed zeros.", data_date=dd)
        elif cov is not None:
            bad = cov[(cov.month == m) & (cov.status != "received")]
            for r in bad.itertuples():
                self.stats["dq_warnings"] += 1
                self._emit("dq.missing_month", "warning", f"Feed for {m:%b %Y} not received ({r.status}): treated as unknown, not zero.",
                           customer_id=r.customer_id, data_date=dd, data={"month": str(m.date()), "status": r.status})
        # rebuild the detection context from delivered records only
        f = self._delivered_frames()
        ctx = TeamContext.from_frames(self.dataset, f, run_detection=True, ds_dir=team_dataset_dir(self.dataset))
        self.ctx = ctx
        self.stats["customers_monitored"] = int(f["monthly"].customer_id.nunique())
        p = ctx.preds["pooled_hijri"]
        cur = p[p.week_start == m]
        checked = int(cur.z.notna().sum())
        self.stats["checks"] += checked
        self._emit("baseline.updated", "info", f"Compared {checked} monthly figures with what each customer normally does; "
                   f"{int((cur.z < -1).sum())} were below normal.", data_date=dd,
                   data={"series_checked": checked, "below_range": int((cur.z < -1).sum()),
                         "too_little_history": int(cur.z.isna().sum())})
        new = [a for a in ctx.alerts if pd.Timestamp(a.as_of).to_period("M").to_timestamp() == m and a.alert_id not in self.alerts]
        for a in new:
            self._open_case(ctx, a, dd)

    def _open_case(self, ctx: TeamContext, a: Alert, dd: str) -> None:
        self.alerts[a.alert_id] = a
        self.stats["candidates"] += 1
        meas = _trigger(a)
        drops = [f"{MEAS_NAME.get(x.measure, x.measure)} {x.change_pct:+.1f}%" for x in a.measures if x.change_pct <= -10]
        what = a.trigger_measure.split(":")[0].replace("_", " ")
        self._emit("detection.candidate", "notice", f"Change spotted ({'confirmed by two checks' if a.tier == 'alert' else 'early sign'}): {what}"
                   + (f"; {', '.join(drops[:3])} against expected" if drops else "") + ".",
                   customer_id=a.customer_id, case_id=a.alert_id, data_date=dd,
                   data={"tier": a.tier, "trigger": a.trigger_measure, "measure": meas, "detector": a.detector,
                         "corroborated_by": a.corroborated_by, "hijri_events": a.calendar_overlap})
        self._emit("investigation.started", "info", "Looking into it: checking 11 kinds of evidence, using data up to "
                   f"{a.as_of} only.", customer_id=a.customer_id, case_id=a.alert_id, data_date=dd)
        inv = investigate(ctx, a, mode="template")
        self.investigations[a.alert_id] = inv
        dx, rep = inv.diagnosis, inv.report
        scores = {h.name: h.score for h in dx.hypotheses}
        self._emit("investigation.hypotheses", "info", f"Weighed the possible causes (season, shrinking business, moving away): "
                   f"leading answer {dx.verdict.value}" + (f", {dx.confidence} confidence." if dx.confidence != "n/a" else "."),
                   customer_id=a.customer_id, case_id=a.alert_id, data_date=dd,
                   data={"scores": scores, "verdict": dx.verdict.value, "confidence": dx.confidence, "rule": dx.rule})
        lead = dx.verdict.value if dx.verdict.value != "inconclusive" else max(dx.hypotheses, key=lambda h: h.score).name
        against = [e for e in dx.evidence if e.available and e.direction == "against" and e.hypothesis == lead]
        if against:
            self._emit("investigation.contradiction", "info", "Also found evidence pointing the other way: " + against[0].text,
                       customer_id=a.customer_id, case_id=a.alert_id, data_date=dd,
                       data={"evidence_ids": [e.evidence_id for e in against]})
        self._emit("gate.checked", "info" if inv.gate.passed else "warning",
                   "Checked that every number in the explanation is backed by evidence: passed." if inv.gate.passed else
                   "An unsupported claim was blocked; the explanation was replaced by an inconclusive one.",
                   customer_id=a.customer_id, case_id=a.alert_id, data_date=dd, data={"failures": inv.gate.failures})
        act = PLAYBOOK[rep.recommended_action_id]
        asm = assess(a, dx, rep)
        self.assessments[a.alert_id] = asm
        self._emit("concern.assessed", "notice" if asm.concern in ("early_warning", "high_priority") else "info",
                   f"Level set to {asm.concern_label}: most likely {asm.primary_explanation.replace('_', ' ')}; "
                   f"{asm.breadth} independent sign{'' if asm.breadth == 1 else 's'} of business moving away.",
                   customer_id=a.customer_id, case_id=a.alert_id, data_date=dd,
                   data={"concern": asm.concern, "rule": asm.rule, "primary": asm.primary_explanation, "breadth": asm.breadth,
                         "explanations": {e.name: e.score for e in asm.explanations}})
        suppressed = asm.suppressed
        status = "suppressed" if suppressed else ("listed" if asm.concern == "inconclusive" else "open")
        case = Case(case_id=a.alert_id, customer_id=a.customer_id, opened_on=str(self.today.date()), data_month=str(a.as_of),
                    tier=a.tier, trigger=a.trigger_measure, verdict=rep.verdict.value, confidence=rep.confidence,
                    status=status, suppression_reason=asm.suppression_reason,
                    action_id=act.action_id, action_title=act.title, headline=rep.headline, detector=a.detector, concern=asm.concern)
        self.cases[a.alert_id] = case
        if suppressed:
            self.stats["cases_suppressed"] += 1
            self._emit("case.suppressed", "info", f"No case needed: {case.suppression_reason}. Kept for evaluation.",
                       customer_id=a.customer_id, case_id=a.alert_id, data_date=dd, data={"verdict": case.verdict, "concern": asm.concern})
        elif status == "listed":
            self.stats["cases_inconclusive"] += 1
            self._emit("case.suppressed", "info", "Not enough evidence either way, so no case for the RM yet. Checked again next month.", customer_id=a.customer_id, case_id=a.alert_id, data_date=dd,
                       data={"verdict": case.verdict, "concern": asm.concern})
        else:
            self.stats["cases_open"] += 1
            self._emit("case.created", "alert" if asm.concern in ("early_warning", "high_priority") else "notice",
                       f"{LEVEL_LABEL[asm.concern]} case opened for review: {rep.headline}.", customer_id=a.customer_id, case_id=a.alert_id,
                       data_date=dd, data={"verdict": case.verdict, "confidence": case.confidence, "tier": a.tier, "concern": asm.concern})
            self._emit("recommendation.generated", "info", f"Suggested next step for the RM: {act.title}. The RM decides.",
                       customer_id=a.customer_id, case_id=a.alert_id, data_date=dd, data={"action_id": act.action_id})

    # ------------------------------------------------------------------ persistence
    def save_log(self) -> Path:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        p = self.log_dir / f"{self.run_id}.jsonl"
        with p.open("w", encoding="utf-8") as fh:
            for e in self.events:
                fh.write(json.dumps(e.to_json(), ensure_ascii=False, default=str) + "\n")
        return p

    def snapshot(self) -> dict:
        # no lock: a month-end run holds it for seconds and the page would freeze; these are reads of finished values
        last = self.events[-1] if self.events else None
        secs = self.stats["wall_seconds"] or 1e-9
        last_month = self._last_delivered_month()
        return dict(label=SIM_LABEL, dataset=self.dataset, status=self.status, today=str(self.today.date()),
                    start=str(self.start.date()), end=str(self.end.date()), stats=dict(self.stats),
                    records_per_second=round(self.stats["records_processed"] / secs, 1),
                    last_event=last.to_json() if last else None, n_events=len(self.events),
                    last_delivered_month=None if last_month is None else str(last_month.date()))

"""Stage 5 slice b: one recommendation record per case (docs/program/19_Stage5_Plan.md, S5-1 to S5-3). SYNTHETIC DATA.

Fixed facts are written once, by sync_cases, into the history tables (investigations, alternative_explanations,
recommendations): reason, evidence, priority and time. Owner, status and outcome change as people work, so they are read
from the rows that link to the case (actions, case history, the RM decision log) and never written back.

Cases stored before migration 0005 have no investigation row. They are filled by the backfill command, which re-derives
each case from the engine and accepts it only when the re-derived report hashes to the one stored with the case. If any
case cannot be matched, the command lists them and writes nothing.

  DATABASE_URL=... python -m washeej.ops.recommendations backfill <dataset> --until <date> [--dry-run]
"""
from __future__ import annotations

import functools
import hashlib
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from washeej.evidence_types import NOT_CLAIMABLE, types_for
from washeej.ops import audit
from washeej.ops.models import (HYPOTHESES, Action, AlternativeExplanation, ApprovalDecision, ApprovalRequest, Case, CaseEvent,
                                DecisionRecord, Detection, Investigation, Recommendation, User)
from washeej.playbook import PLAYBOOK, default_action
from washeej.schemas import to_jsonable
from washeej.workflow import report_hash

# The plan's closed list (S5-2): from the concern level only, never a new score. Every level in washeej/team/concern.py.
PRIORITY_FROM_CONCERN = {"high_priority": "high", "early_warning": "medium", "monitor": "low", "contextual_change": "low",
                         "inconclusive": "low", "normal": "low"}
STATUSES = ("open", "in_progress", "acted_on", "escalated", "monitoring", "dismissed", "awaiting_approval", "closed")
ROUTING_ACTIONS = frozenset({"escalate_supervisor", "continue_monitoring"})   # finishing these does not carry out the step
OPEN_ACTION = ("planned", "in_progress")


def priority_for(concern: str) -> str:
    return PRIORITY_FROM_CONCERN[concern]


def status_of(case_status: str, actions: list[tuple[str, str]], decision: str | None, awaiting: bool = False) -> str:
    """Where the recommendation stands, from the case status, its actions as (type, status) and the latest RM decision.
    Only a dismissal changes the status: approve and edit accept the recommendation (an edit may change the action, shown
    apart as rm_decision.action_changed), and what follows shows in the actions. `awaiting`: a step waits for a
    supervisor's approval (slice c); that is where it stands until the supervisor answers."""
    if case_status == "closed":
        return "closed"
    if awaiting:
        return "awaiting_approval"
    if decision == "dismiss":
        return "dismissed"
    if case_status in ("escalated", "with_supervisor"):
        return "escalated"
    if case_status == "monitoring":
        return "monitoring"
    if any(t not in ROUTING_ACTIONS and st in OPEN_ACTION for t, st in actions):
        return "in_progress"
    if any(t not in ROUTING_ACTIONS and st == "done" for t, st in actions):
        return "acted_on"
    return "open"


@functools.lru_cache(maxsize=1)
def engine_code_hash() -> str:
    """The engine code that produced an investigation: every .py file under washeej/, path and bytes, first 16 hex digits.
    Line endings are normalised. Not the same as eval's cache key, which adds two eval files."""
    root = Path(__file__).resolve().parents[2]
    h = hashlib.sha256()
    for p in sorted((root / "washeej").rglob("*.py")):
        h.update(p.relative_to(root).as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))         # the same code on a CRLF or LF checkout
    return h.hexdigest()[:16]


def evidence_for(verdict: str, evidence) -> dict:
    """Ids of items that may support a claim, for and against the verdict. Missing, unreliable and tool-error items are
    listed apart and never named as support. INCONCLUSIVE has no hypothesis of its own, so it names the strongest item
    for and against each possible cause; the same rule is used if a verdict has no item of its own."""
    typed = list(zip(evidence, types_for(evidence)))
    usable = [e for e, t in typed if t not in NOT_CLAIMABLE]
    out = {"for": [], "against": []}
    if verdict in HYPOTHESES:
        for d in out:
            out[d] = [e.evidence_id for e in usable if e.hypothesis == verdict and e.direction == d]
        rule = "items for and against the verdict"
    if verdict not in HYPOTHESES or not (out["for"] or out["against"]):
        for d in out:
            out[d] = [max(xs, key=lambda e: e.strength).evidence_id for h in HYPOTHESES
                      if (xs := [e for e in usable if e.hypothesis == h and e.direction == d])]
        rule = "strongest item for and against each possible cause"
    return dict(rule=rule, **out, not_usable=[dict(id=e.evidence_id, type=t) for e, t in typed if t in NOT_CLAIMABLE])


def reason_for(report, dx, gate, concern: str) -> dict:
    verdict, action = report.verdict.value, report.recommended_action_id
    if action == default_action(report.verdict, dx.scope):
        playbook_rule = f"playbook step for {verdict}" + (f" with scope {dx.scope}" if verdict == "deterioration" else "")
    elif gate.downgraded or not gate.passed:
        playbook_rule = "the evidence gate withheld the draft, so the step for an inconclusive case applies"
    else:
        playbook_rule = "chosen by the report"
    return dict(verdict=verdict, scope=dx.scope, confidence=report.confidence, concern=concern, action_id=action,
                playbook_rule=playbook_rule, verdict_rule=dx.rule)


def record(s: Session, case: Case, inv, at: datetime, backfilled: bool = False) -> Recommendation:
    """Write the investigation, its alternative explanations and the recommendation for a stored case (history: add only)."""
    report, dx = inv.report, inv.diagnosis
    run_no = len(s.scalars(select(Investigation.id).where(Investigation.detection_id == case.detection_id)).all()) + 1
    row = Investigation(detection_id=case.detection_id, run_no=run_no, verdict=report.verdict.value, confidence=report.confidence,
                        scope=dx.scope, persistence=dx.persistence, margin=float(dx.margin), rule=dx.rule,
                        generated_by=report.generated_by, gate_passed=bool(inv.gate.passed), downgraded=bool(inv.gate.downgraded),
                        report_sha256=report_hash(report), report=to_jsonable(report), engine_code_hash=engine_code_hash())
    s.add(row)
    s.flush()
    s.add_all(AlternativeExplanation(investigation_id=row.id, hypothesis=h.name, support=float(h.support), against=float(h.against),
                                     score=float(h.score), label=h.label) for h in dx.hypotheses)
    act = PLAYBOOK[report.recommended_action_id]
    rec = Recommendation(investigation_id=row.id, action_id=act.action_id, title=act.title, next_investigation=report.next_investigation,
                         human_review_required=True, reason=reason_for(report, dx, inv.gate, case.concern),
                         evidence=evidence_for(report.verdict.value, dx.evidence), priority=priority_for(case.concern),
                         recommended_at=at, backfilled=backfilled)
    s.add(rec)
    s.flush()
    return rec


def current(s: Session, case: Case) -> Recommendation | None:
    """The recommendation of the case's latest investigation run."""
    return s.scalars(select(Recommendation).join(Investigation, Recommendation.investigation_id == Investigation.id)
                     .where(Investigation.detection_id == case.detection_id).order_by(Investigation.run_no.desc())).first()


def _latest_decision(s: Session, det: Detection) -> DecisionRecord | None:
    return s.scalars(select(DecisionRecord).where(DecisionRecord.dataset == det.dataset, DecisionRecord.alert_ref == det.alert_ref)
                     .order_by(DecisionRecord.line_no.desc())).first()


def closing_event(history: list[CaseEvent]) -> CaseEvent | None:
    """The event that closed the case (the close step or the close action), latest first. Its `resolution` is the recorded
    outcome (slice d); None for closes recorded before 0007."""
    return next((h for h in reversed(history) if h.event == "close" or h.event.startswith("add_action:close")), None)


def _waiting(s: Session, case: Case) -> bool:
    """Whether a step on this case waits for a supervisor (approval_requests without an answer; slice c)."""
    return s.scalar(select(ApprovalRequest.id).outerjoin(ApprovalDecision, ApprovalDecision.request_id == ApprovalRequest.id)
                    .where(ApprovalRequest.case_id == case.id, ApprovalDecision.id.is_(None)).limit(1)) is not None


def view(s: Session, case: Case) -> dict | None:
    """The seven fields (reason, evidence, owner, priority, status, time, outcome) as one answer."""
    rec = current(s, case)
    if rec is None:
        return None
    det = s.get(Detection, case.detection_id)
    actions = list(s.scalars(select(Action).where(Action.case_id == case.id).order_by(Action.id)))
    open_ = [a for a in actions if a.status in OPEN_ACTION and a.type not in ROUTING_ACTIONS]
    owner_id, source = next(((x, src) for x, src in ((open_[-1].owner_id if open_ else None, "action"), (case.rm_user_id, "manager"),
                                                     (case.assignee_id, "assignee")) if x), (None, "unassigned"))
    resolution = None
    if case.status == "closed":
        closing = closing_event(s.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)).all())
        text, resolution = (closing.note, closing.resolution) if closing else ("", None)
    else:
        text = next((a.outcome for a in reversed(actions) if a.status == "done" and a.outcome and a.type not in ROUTING_ACTIONS), "")
    owner = s.get(User, owner_id) if owner_id else None
    d = _latest_decision(s, det)
    return dict(id=rec.id, action_id=rec.action_id, title=rec.title, next_investigation=rec.next_investigation,
                human_review_required=rec.human_review_required, reason=rec.reason, evidence=rec.evidence,
                owner=dict(name=owner.name if owner else None, source=source), priority=rec.priority, priority_source="concern level",
                status=status_of(case.status, [(a.type, a.status) for a in actions], d and d.decision, _waiting(s, case)),
                rm_decision=d and dict(decision=d.decision, reason=d.reason, final_action_id=d.final_action_id,
                                       action_changed=d.final_action_id != rec.action_id),
                recommended_at=rec.recommended_at.isoformat(), outcome=dict(state="recorded" if text else "open", text=text, resolution=resolution),
                backfilled=rec.backfilled)


# ------------------------------------------------------------------------------------------------ backfill (S5-3, amended)
@dataclass
class BackfillResult:
    would_add: int = 0
    added: int = 0
    actions_linked: int = 0
    problems: list[dict] = field(default_factory=list)


def backfill(s: Session, engine, dry_run: bool = False) -> BackfillResult:
    """Fill the cases of `engine.dataset` that have no recommendation, all or nothing."""
    with engine.lock:
        invs = dict(engine.investigations)
    todo = s.execute(select(Case, Detection).join(Detection, Case.detection_id == Detection.id)
                     .where(Detection.dataset == engine.dataset).order_by(Case.id)).all()
    plan, problems = [], []
    for case, det in todo:
        if current(s, case) is not None:
            continue
        inv = invs.get(det.alert_ref)
        if inv is None:
            problems.append(dict(case=det.alert_ref, why="not_in_engine"))
        elif report_hash(inv.report) != case.report_sha256:
            problems.append(dict(case=det.alert_ref, why="report_hash_differs"))
        else:
            plan.append((case, inv))
    result = BackfillResult(would_add=len(plan), problems=problems)
    if problems or dry_run:
        return result
    for case, inv in plan:
        first = s.scalars(select(CaseEvent.created_at).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)).first()
        rec = record(s, case, inv, at=first or case.created_at, backfilled=True)
        result.actions_linked += s.execute(update(Action).where(Action.case_id == case.id, Action.recommendation_id.is_(None))
                                           .values(recommendation_id=rec.id)).rowcount or 0
        result.added += 1
    audit.record(s, None, "recommendations_backfill", "dataset", engine.dataset,
                 detail=f"added={result.added} actions_linked={result.actions_linked} engine_code_hash={engine_code_hash()} "
                        f"WASHEEJ_AGENT_S4={os.environ.get('WASHEEJ_AGENT_S4', '')!r}")
    s.flush()
    return result


def main(argv: list[str]) -> int:
    from washeej.live.engine import Engine
    from washeej.ops import db
    url = os.environ.get("DATABASE_URL")
    dry = "--dry-run" in argv
    args = [a for a in argv if a != "--dry-run"]
    if not url or len(args) != 4 or args[0] != "backfill" or args[2] != "--until":
        print("usage: DATABASE_URL=... python -m washeej.ops.recommendations backfill <dataset> --until <date> [--dry-run]")
        return 2
    eng = Engine(args[1])
    eng.run_until(args[3])
    engine = db.make_engine(url)
    try:
        with db.sessions(engine).begin() as s:
            r = backfill(s, eng, dry_run=dry)
            if r.problems:
                s.rollback()
    finally:
        engine.dispose()
    for p in r.problems:
        print(f"cannot fill {p['case']}: {p['why']}")
    print(f"engine replayed to {args[3]} with WASHEEJ_AGENT_S4={os.environ.get('WASHEEJ_AGENT_S4', '')!r}; "
          f"engine_code_hash {engine_code_hash()}")
    print(("dry run: " if dry else "") + f"{r.would_add} cases to fill, {r.added} filled, {r.actions_linked} actions linked, "
          f"{len(r.problems)} problems" + ("; nothing was written" if r.problems or dry else ""))
    return 1 if r.problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

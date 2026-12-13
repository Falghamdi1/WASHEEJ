"""The RM decision log kept in the database (platform mode). SYNTHETIC DATA.

Same rules and readers as `washeej.workflow.DecisionLog`; only where the lines live differs. Each decision is one row of
`decisions` holding the exact JSON line the file log would have written (`raw`), its sha256 and its number in the
dataset's log (`line_no`, from 1). Decisions imported from an old file (`washeej.ops.decisions_import`) are the first
lines, and new ones continue after them. Rows are only added: the application role cannot change or delete them.
Two writers taking the same number: the unique (dataset, line_no) refuses one, which takes the next number.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError

from washeej.ops.models import DecisionRecord
from washeej.workflow import DecisionLog

ATTEMPTS = 20


class DbDecisionLog(DecisionLog):
    def __init__(self, Session, dataset: str):              # noqa: N803 (a sessionmaker)
        self.Session, self.dataset, self.path = Session, dataset, None

    def _append(self, line: str) -> None:
        d = json.loads(line)
        for attempt in range(ATTEMPTS):
            try:
                with self.Session.begin() as s:
                    n = s.scalar(select(func.coalesce(func.max(DecisionRecord.line_no), 0)).where(DecisionRecord.dataset == self.dataset))
                    s.add(DecisionRecord(
                        dataset=self.dataset, line_no=n + 1, line_sha256=hashlib.sha256(line.encode("utf-8")).hexdigest(), raw=line,
                        alert_ref=d["alert_id"], customer_ref=d["customer_id"], rm_ref=d["rm_id"], decision=d["decision"],
                        reason=d["reason"], note=d["note"], final_action_id=d["final_action_id"], report_verdict=d["report_verdict"],
                        report_sha256=d["report_sha256"], generated_by=d["generated_by"],
                        decided_at=datetime.fromisoformat(d["decided_at"]), synthetic_data=d["synthetic_data"]))
                return
            except (IntegrityError, OperationalError):       # the number was taken (or SQLite was busy): try the next one
                if attempt == ATTEMPTS - 1:
                    raise

    def _lines(self) -> list[str]:
        with self.Session() as s:
            return list(s.scalars(select(DecisionRecord.raw).where(DecisionRecord.dataset == self.dataset).order_by(DecisionRecord.line_no)))

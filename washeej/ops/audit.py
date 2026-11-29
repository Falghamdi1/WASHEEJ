"""Audit trail for sign-ins, restricted reads, refusals and changes. Rows are only ever added."""
from __future__ import annotations

from sqlalchemy.orm import Session

from washeej.ops.models import AuditEntry


def record(s: Session, actor_id: int | None, event: str, object_type: str = "", object_ref: str = "", outcome: str = "ok",
           detail: str = "") -> None:
    s.add(AuditEntry(actor_id=actor_id, event=event[:40], object_type=object_type, object_ref=str(object_ref)[:80],
                     outcome=outcome, detail=detail[:500]))

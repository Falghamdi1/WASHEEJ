"""One-way import of the RM decision log (append-only JSONL, washeej/workflow.py) into the `decisions` table.

  DATABASE_URL=... python -m washeej.ops.decisions_import <decisions.jsonl> <dataset>

The file is only read (opened "rb"), never changed or moved. One row per line, keyed by (dataset, line number), so
identical lines are all kept. Each run first checks that every line already imported is still in the file unchanged;
if not, it refuses and writes nothing. Then it adds the lines after the last imported one, validated, in the caller's
transaction (all or nothing). An unfinished last line (no line ending yet) waits for the next run. Blank lines are
skipped but keep their numbers. Only INSERT is needed, so the application role can run it. SYNTHETIC DATA.
"""
from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from washeej.ops import audit
from washeej.ops.models import DecisionRecord
from washeej.workflow import Decision


@dataclass(frozen=True)
class ImportResult:
    source_sha256: str      # of the file's bytes as read
    read: int               # complete, non-blank lines in the file
    added: int
    skipped: int            # already imported
    pending: int            # unfinished last line, left for the next run


def _lines(data: bytes, dataset: str) -> tuple[list[tuple[int, str]], int]:
    """Complete non-blank lines as (line number, text without line ending), and 1 if the last line is unfinished."""
    parts = data.split(b"\n")
    tail = parts.pop()                                         # text after the last newline: empty or unfinished
    out = []
    for no, part in enumerate(parts, start=1):
        try:
            text = part.removesuffix(b"\r").decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"{dataset}: line {no} is not UTF-8 text; nothing imported") from None
        if text.strip():
            out.append((no, text))
    return out, int(bool(tail.strip()))


def import_file(s: Session, path: Path, dataset: str) -> ImportResult:
    data = Path(path).read_bytes()                             # read only
    source = hashlib.sha256(data).hexdigest()
    lines, pending = _lines(data, dataset)
    by_no = dict(lines)
    stored = s.execute(select(DecisionRecord.line_no, DecisionRecord.line_sha256).where(DecisionRecord.dataset == dataset)
                       .order_by(DecisionRecord.line_no)).all()
    for no, sha in stored:                                     # history must still be in the file, unchanged
        if no not in by_no:
            raise ValueError(f"{dataset}: line {no} was imported but is no longer in the file; nothing imported")
        if hashlib.sha256(by_no[no].encode("utf-8")).hexdigest() != sha:
            raise ValueError(f"{dataset}: line {no} changed since it was imported; nothing imported")
    last = stored[-1][0] if stored else 0
    known = {no for no, _ in stored}
    for no, _ in lines:                                        # a line that was blank when imported and is now filled
        if no <= last and no not in known:
            raise ValueError(f"{dataset}: line {no} appeared among lines already imported; nothing imported")
    rows = []
    for no, text in lines:
        if no <= last:
            continue
        try:
            d = Decision.model_validate_json(text)
            decided_at = datetime.fromisoformat(d.decided_at)
        except ValidationError as err:
            raise ValueError(f"{dataset}: line {no} is not a valid decision ({err.error_count()} errors); nothing imported") from None
        except ValueError:
            raise ValueError(f"{dataset}: line {no} has an unreadable decided_at; nothing imported") from None
        rows.append(DecisionRecord(dataset=dataset, line_no=no, line_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(), raw=text,
                                   alert_ref=d.alert_id, customer_ref=d.customer_id, rm_ref=d.rm_id, decision=d.decision,
                                   reason=d.reason, note=d.note, final_action_id=d.final_action_id,
                                   report_verdict=d.report_verdict.value, report_sha256=d.report_sha256,
                                   generated_by=d.generated_by, decided_at=decided_at,
                                   synthetic_data=d.synthetic_data))
    s.add_all(rows)
    result = ImportResult(source_sha256=source, read=len(lines), added=len(rows), skipped=len(lines) - len(rows), pending=pending)
    audit.record(s, None, "decisions_import", "dataset", dataset,
                 detail=f"source_sha256={source} read={result.read} added={result.added} skipped={result.skipped} pending={pending}")
    s.flush()
    return result


def main(argv: list[str]) -> int:
    from washeej.ops import db
    url = os.environ.get("DATABASE_URL")
    if not url or len(argv) != 2:
        print("usage: DATABASE_URL=... python -m washeej.ops.decisions_import <decisions.jsonl> <dataset>")
        return 2
    engine = db.make_engine(url)
    try:
        with db.sessions(engine).begin() as s:
            r = import_file(s, Path(argv[0]), argv[1])
    finally:
        engine.dispose()
    print(f"read {r.read}, added {r.added}, already imported {r.skipped}, unfinished {r.pending}; source sha256 {r.source_sha256}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

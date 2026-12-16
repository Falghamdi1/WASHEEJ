"""Opt-in paging for list routes (Stage 3 slice e). Without `limit` or `offset` a list is returned whole, exactly as
before, so existing callers are unchanged; with them, the list is cut after scope and filters and a `page` block says
where the cut is. Bounds are checked by FastAPI (422)."""
from __future__ import annotations

from fastapi import Query
from washeej.api.refusal import refuse

MAX_LIMIT = 500

Limit = Query(None, ge=1, le=MAX_LIMIT, description=f"page size, 1 to {MAX_LIMIT}; omit for the whole list")
Offset = Query(None, ge=0, description="rows to skip; omit for the whole list")


def page(payload: dict, key: str, limit: int | None, offset: int | None) -> dict:
    """Cut payload[key] to one page when asked; adds payload['page'] = {total, limit, offset}."""
    if limit is None and offset is None:
        return payload
    rows = payload[key]
    limit, offset = limit or MAX_LIMIT, offset or 0
    return {**payload, key: rows[offset:offset + limit], "page": dict(total=len(rows), limit=limit, offset=offset)}


def one_of(name: str, value: str | None, allowed) -> set[str] | None:
    """A comma-separated filter checked against a closed list: unknown values are refused, not silently matched to nothing."""
    if not value:
        return None
    asked = set(value.split(","))
    unknown = sorted(asked - set(allowed))
    if unknown:
        raise refuse(400, "unknown_filter_value", f"unknown {name}: {', '.join(unknown)}")
    return asked

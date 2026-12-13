"""Health, readiness and the structured access log (Program Stage 3, slice b). SYNTHETIC demo.

- `GET /api/health`: the process answers. No data, no sign-in.
- `GET /api/ready`: the engine is loaded and, in platform mode, the database answers `select 1`. No data, no sign-in,
  no error text (a failure says only which check failed); 503 when not ready.
- One JSON line per request on the `washeej.access` logger: time, method, path, status, duration, a pseudonymous user
  reference (first 12 hex characters of SHA-256 of the sign-in email) and role. Never the query string, the body or
  the email itself. Attach a handler (for example `logging.basicConfig(level=logging.INFO)`) to see it.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from washeej.api.auth import PUBLIC_PATHS as PUBLIC  # noqa: F401  the sign-in guard lets these through

log = logging.getLogger("washeej.access")


def _user(request: Request) -> tuple[str | None, str | None]:
    auth = getattr(request.app.state, "auth", None)
    s = auth.session(request) if auth is not None and auth.enabled else None
    if not s or not s.get("u"):
        return None, None
    return hashlib.sha256(str(s["u"]).encode()).hexdigest()[:12], s.get("r")


def install(app: FastAPI, sim) -> None:
    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/ready")
    def ready(request: Request):
        checks = {"engine": "ok" if getattr(sim, "engine", None) is not None else "unavailable", "database": "off"}
        plat = request.app.state.platform
        if plat is not None:
            from sqlalchemy import text         # platform mode only; the demo runs without SQLAlchemy
            try:
                with plat.engine.connect() as c:
                    c.execute(text("select 1"))
                checks["database"] = "ok"
            except Exception:                       # noqa: BLE001  the reason stays out of the answer
                checks["database"] = "unavailable"
        ok = all(v in ("ok", "off") for v in checks.values())
        return JSONResponse({"status": "ready" if ok else "not_ready", "checks": checks}, status_code=200 if ok else 503)

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            user, role = _user(request)
            log.info(json.dumps(dict(ts=datetime.now(timezone.utc).isoformat(timespec="milliseconds"), method=request.method,
                                     path=request.url.path, status=status,
                                     duration_ms=round((time.perf_counter() - start) * 1000, 2), user=user, role=role)))

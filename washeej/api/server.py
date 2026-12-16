"""WASHEEJ API: one FastAPI process serving the chronological engine, live events (SSE) and the RM workspace
data. SYNTHETIC DATA SIMULATION. Local-first: no external service, no cloud API, offline after build.

  .venv\\Scripts\\uvicorn washeej.api.server:app --port 8600      (then open http://localhost:8600)

Every page reads the SAME engine state: what the engine has delivered and decided up to its simulated
date. Nothing here invents activity. Ground truth is read only by the evaluation endpoints
(/api/evaluation, /api/lab), through eval/, after the engine has run; it never reaches the engine.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from washeej import config
# Shared state and helpers live in core.py and the routes in routers/ (Stage 3 slice e). The names below stay
# importable from here (tests and tools use server.SIM, server.app, server.LEVEL_RANK).
from washeej.api.core import LEVEL_RANK, SIM, Simulation, _clean, ok, with_i18n  # noqa: F401
from washeej.live.engine import SIM_LABEL

WEB = config.ROOT / "web" / "dist"
app = FastAPI(title="WASHEEJ API", description=SIM_LABEL, version="3.0")
from washeej.api import refusal as _refusal  # noqa: E402
_refusal.install(app)   # Stage 5 slice a: refusals answer {"detail", "code"}
from washeej.api import auth as _auth  # noqa: E402
_auth.install(app)   # no-op unless WASHEEJ_AUTH=on (see washeej/api/auth.py)
from washeej.api import health as _health  # noqa: E402
_health.install(app, SIM)   # /api/health, /api/ready (no sign-in, no data) and the JSON access log (Stage 3)
app.state.platform = None
from washeej.api import live_lab as _live_lab  # noqa: E402
app.include_router(_live_lab.router)   # the live simulation lab: its own engines, never the product's
import os  # noqa: E402
if os.environ.get("DATABASE_URL"):   # platform mode (docs/platform/02_Design.md): roles, scope, case-to-action
    from washeej.ops import web as _ops
    _ops.enable(app, SIM, os.environ["DATABASE_URL"])

from washeej.api.routers import cases, customers, evaluation, overview, system, timeline  # noqa: E402
for _r in (system, overview, cases, customers, timeline, evaluation):
    app.include_router(_r.router)


# ---------------------------------------------------------------------------------------------- static frontend
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")
    fonts = WEB / "fonts"
    if fonts.exists():
        app.mount("/fonts", StaticFiles(directory=fonts), name="fonts")

    @app.get("/{path:path}")
    def spa(path: str):
        # only files inside the built web app: the address can contain "..", backslashes or a drive letter
        f = (WEB / path).resolve()
        if path and f.is_relative_to(WEB.resolve()) and f.is_file():
            return FileResponse(f)
        # the page shell must never be cached: after a rebuild it names new hashed asset files
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

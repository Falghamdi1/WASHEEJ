"""One-command presentation launcher. SYNTHETIC DEMO.  python -m washeej.demo   then open http://localhost:8601

Starts the normal server with: sign-in required, one-click demo access enabled, the engine already advanced to a known date, and every
outside connection blocked and counted. No external API, no network needed. Real accounts: python -m washeej.api.auth add <email>.
"""
import os

import uvicorn

os.environ.setdefault("WASHEEJ_AUTH", "on")
os.environ.setdefault("WASHEEJ_DEMO", "1")
os.environ.setdefault("WASHEEJ_PRERUN", "2026-01-02")
os.environ.setdefault("WASHEEJ_OFFLINE", "1")
os.environ.setdefault("LLM_MODE", "template")

if __name__ == "__main__":
    uvicorn.run("washeej.api.server:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8601")), log_level="warning")

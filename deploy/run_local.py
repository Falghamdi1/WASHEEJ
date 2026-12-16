"""Run the platform on this machine for development: SYNTHETIC data, loopback only.

  python deploy/run_local.py            # settings from a .env file (see deploy/env.example) or the environment

Without DATABASE_URL it uses a SQLite file under data/platform/. Migrations and seed data are applied on start.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load_env(path: Path) -> None:
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    load_env(ROOT / ".env")
    if not os.environ.get("WASHEEJ_SEED_PASSWORD"):
        print("Set WASHEEJ_SEED_PASSWORD (at least 10 characters) in .env or the environment. See deploy/env.example.")
        return 2
    if not os.environ.get("DATABASE_URL"):
        (ROOT / "data" / "platform").mkdir(parents=True, exist_ok=True)
        os.environ["DATABASE_URL"] = "sqlite:///" + (ROOT / "data" / "platform" / "dev.db").as_posix()
    os.environ.setdefault("WASHEEJ_PRERUN", "2026-01-02")
    os.environ.setdefault("WASHEEJ_AGENT_S4", "GE")    # Stage 4 D1 (user, 16 Dec 2026): G and E on; WASHEEJ_AGENT_S4=off turns them off
    # this launcher listens on 127.0.0.1 only; the server refuses perspective entry from anywhere else. Set 0 to turn off.
    os.environ.setdefault("WASHEEJ_DEMO_PERSPECTIVES", "1")

    from washeej.ops import db, seed
    db.upgrade(os.environ["DATABASE_URL"])
    seed.main()

    import uvicorn
    uvicorn.run("washeej.api.server:app", host="127.0.0.1", port=int(os.environ.get("PORT") or os.environ.get("WASHEEJ_PORT") or 8611))
    return 0


if __name__ == "__main__":
    sys.exit(main())

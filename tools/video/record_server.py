"""A throwaway copy of the demo for recording: its own database and decision log, so the real demo data is not touched.
No product code is changed. SYNTHETIC DATA.

  python tools/video/record_server.py <workdir> [port]      # run from the repository root; needs WASHEEJ_SEED_PASSWORD in .env
"""
import os
import sys
from pathlib import Path

root = Path.cwd()
sys.path.insert(0, str(root))
work = Path(sys.argv[1])
work.mkdir(parents=True, exist_ok=True)
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8630
for line in (root / ".env").read_text(encoding="utf-8").splitlines():
    if line.startswith("WASHEEJ_SEED_PASSWORD="):
        os.environ["WASHEEJ_SEED_PASSWORD"] = line.split("=", 1)[1].strip()
db_file = work / "record.db"
db_file.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = "sqlite:///" + db_file.as_posix()
os.environ["WASHEEJ_PRERUN"] = "2026-01-02"
os.environ["WASHEEJ_DEMO_PERSPECTIVES"] = "1"

from washeej.ops import db, seed  # noqa: E402

db.upgrade(os.environ["DATABASE_URL"])
seed.main()

from washeej.api import server  # noqa: E402
from washeej.workflow import DecisionLog  # noqa: E402

log = work / "decisions.jsonl"
log.unlink(missing_ok=True)
server.SIM.decisions = DecisionLog(log)

import uvicorn  # noqa: E402

uvicorn.run(server.app, host="127.0.0.1", port=port, log_level="warning")

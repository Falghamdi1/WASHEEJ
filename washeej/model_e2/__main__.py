"""Platform mode: write V2-G's version record and its prediction logs for one dataset. SYNTHETIC DATA ONLY.

  WASHEEJ_MODEL_E2=V2G DATABASE_URL=... python -m washeej.model_e2 record <first-release dataset>

The live lab never writes to the database; this command is how an operator records what the model flagged, for customers of
that dataset already in the platform database. Rows are added, never changed; a rerun adds nothing.
"""
from __future__ import annotations

import json
import os
import sys

from washeej import model_e2


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "record":
        print(__doc__)
        return 2
    if not model_e2.on():
        print(f"{model_e2.SWITCH} is off; nothing recorded")
        return 1
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set")
        return 2
    from washeej.ops import db
    engine = db.make_engine(url)
    try:
        with db.sessions(engine).begin() as s:
            print(json.dumps(model_e2.record(s, argv[1])))
    except model_e2.NotApplicable as err:
        print(f"not recorded: {err}")
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

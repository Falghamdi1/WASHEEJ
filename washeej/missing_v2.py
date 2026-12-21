"""Missing source v2 switch (docs/program/27_Missing_Source_V2_Protocol.md, approved by the user 21 Dec 2026).

WASHEEJ_MISSING_V2=on (case ignored) turns on Part M's missing-source marks and peer rule (F2 to F6, not F1) with rule C2
(two-sided worst case, washeej/missing_source.py) in place of rule C. Unset, empty or any other value is off, and with it
off every output is byte-identical to the branch start (test V1). Read on every call. A separate variable, so the
deployed WASHEEJ_AGENT_S4 value is not touched; with M also set the output is that of v2 alone.
"""
from __future__ import annotations

import os

SWITCH = "WASHEEJ_MISSING_V2"


def on() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() == "on"

"""Program Stage 4 switch (docs/program/17_Stage4_Protocol.md, decision D1, approved 14 Dec 2026).

WASHEEJ_AGENT_S4 names the parts that are on: any of G, E, M, X (for example "G" or "GEMX"). Unset, empty or any other
value means off, and with it off every output is byte-identical to the Stage 4 start commit (test T1). Read on every
call, like the Phase 8 switch.
"""
from __future__ import annotations

import os

SWITCH = "WASHEEJ_AGENT_S4"
PARTS = frozenset("GEMX")


def on(part: str) -> bool:
    v = os.environ.get(SWITCH, "").strip().upper()
    return bool(v) and set(v) <= PARTS and part in v

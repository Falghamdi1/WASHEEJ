"""Program Phase 8b acceptance item 2: with every source present, where does the switch change anything? SYNTHETIC DATA ONLY.

  python -m eval.p8b_verify

deliverables/data_intelligence/30_Phase8b_Build.md. Every alert of team_v1 and dev1 is investigated with the switch off
and on; each alert whose items differ is put in one class. Public data only.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

from eval import p8_agent as P
from washeej import config
from washeej.diagnose import diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.team.concern import assess
from washeej.team.context import TeamContext
from washeej.team.tools import _months, _trigger
from washeej.tools import run_all

DATASETS = ("team_v1", "team_v41_central_dev1")


def investigate(ctx, a, switch: str | None) -> dict:
    if switch is None:
        os.environ.pop("WASHEEJ_AGENT_P8", None)
    else:
        os.environ["WASHEEJ_AGENT_P8"] = switch
    items = run_all(ctx, a)
    dx = diagnose(a, items)
    g = apply_gate(template_report(a, dx), dx, a)
    tools: dict[str, list] = {}
    for e in items:
        tools.setdefault(e.tool, []).append((e.hypothesis, e.direction, e.strength, e.available, e.text, sorted(e.values.items())))
    return dict(tools=tools, verdict=dx.verdict.value, concern=assess(a, dx, g.final_report).concern, gate=g.passed,
                failed=sum("error" in e.values for e in items))


def check(name: str) -> dict:
    ctx = TeamContext.load(name)
    flagged = set()
    if ctx.coverage is not None:
        flagged = {(r.customer_id, r.month) for r in ctx.coverage[ctx.coverage.status != "received"].itertuples()}
    sector = ctx.customers.set_index("customer_id").sector
    peers_of = {s: set(g.index) for s, g in sector.groupby(sector)}
    n, tools, moves, gate_failed, failed = Counter(), Counter(), Counter(), 0, 0
    for a in ctx.alerts:
        off, on = investigate(ctx, a, None), investigate(ctx, a, "D")
        gate_failed += not on["gate"]
        failed += on["failed"]
        changed = [t for t in off["tools"].keys() | on["tools"].keys() if off["tools"].get(t) != on["tools"].get(t)]
        w = _months(a)[1]
        card = _trigger(a) == "card_sales"
        own = any((a.customer_id, m) in flagged for m in w)
        peer = any((c, m) in flagged for c in peers_of[sector[a.customer_id]] - {a.customer_id} for m in w)
        kind = "card_sales" if card else "own_flagged_month" if own else "peer_flagged_month" if peer else "other"
        n[f"alerts: {kind}"] += 1
        if not changed:
            continue
        n[f"changed: {kind}"] += 1
        tools.update(f"{kind}: {t}" for t in changed)
        for k in ("verdict", "concern"):
            if off[k] != on[k]:
                moves[f"{kind}: {k} {off[k]} -> {on[k]}"] += 1
    return dict(alerts=len(ctx.alerts), counts=dict(sorted(n.items())), changed_tools=dict(sorted(tools.items())),
                moves=dict(sorted(moves.items())), gate_failed=int(gate_failed), tool_failures=int(failed))


def main() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, **{n: check(n) for n in DATASETS})
    (P.OUT / "p8b_verify.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

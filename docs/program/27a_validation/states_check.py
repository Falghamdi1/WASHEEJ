"""V4(c) on validation, eval-side analysis (no hidden label). SYNTHETIC DATA ONLY.
For every audit case with interactions removed (modes never and stopped, as the audit runs them), list the text of every
`states` item (B.classify == "states") and the products it names. Frozen code only (82ff7e7); writes one JSON."""
import pincheck
pincheck.check()            # refuse to run if doc 27a or 27a_validation/ differs from the pins

import json, os, re, sys
from collections import Counter
for k in ("WASHEEJ_AGENT_S4", "WASHEEJ_AGENT_P8"):
    os.environ.pop(k, None)
from eval import msv2 as H
from eval import p8b_audit as B
from washeej import config
from washeej.team.context import TeamContext

ALLOWED = {"PAYROLL", "CARD", "POS"}
out = dict(label=config.SYNTHETIC_LABEL, rule="each states item: source interactions, a closure item ('closed'), products named only PAYROLL, CARD, POS", datasets={})
for ds in sys.argv[1:]:
    os.environ[H.SWITCH] = "on"
    base = TeamContext.load(ds)
    sample, origin = H.audit_sample(base)
    full = {a.alert_id: H._investigate(base, a) for v in sample.values() for a in v}
    res = {}
    for mode in ("never", "stopped"):
        items, counts, ctx = [], Counter(), None
        for month, alerts in sample.items():
            if mode == "stopped" or ctx is None:
                ctx = B.remove(base, "interactions", None if mode == "never" else month)
                B.predict(ctx)
            for a in alerts:
                f, c = full[a.alert_id], H._investigate(ctx, a)
                for tool in sorted(f["tools"].keys() | c["tools"].keys()):
                    fi, ci = f["tools"].get(tool, []), c["tools"].get(tool, [])
                    if B.classify(fi, ci, "interactions", a) != "states":
                        continue
                    counts[tool] += 1
                    for e in ci:
                        if e.available and B.depends(e, "interactions", a):
                            prods = sorted({p.strip() for g in re.findall(r"\(([A-Z][A-Z_]*(?:\s*,\s*[A-Z][A-Z_]*)*)\)", e.text) for p in g.split(",") if p.strip()})
                            ok = tool == "product_usage_check" and "closed" in e.text and bool(prods) and set(prods) <= ALLOWED
                            items.append(dict(alert_id=a.alert_id, tool=tool, text=e.text, products=prods, ok=ok))
        res[mode] = dict(states_by_tool=dict(counts), items=items, all_ok=all(i["ok"] for i in items))
        print(ds, mode, dict(counts), "items", len(items), "all ok", res[mode]["all_ok"], flush=True)
    out["datasets"][ds] = res
    os.environ.pop(H.SWITCH, None)
(H.OUT / "states_val.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

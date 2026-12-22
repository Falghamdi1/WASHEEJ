"""V4(d) on validation: tool failures with full data and every switch off, on the same audit rows. SYNTHETIC DATA ONLY."""
import pincheck
pincheck.check()            # refuse to run if doc 27a or 27a_validation/ differs from the pins

import json, os, sys
from collections import Counter
for k in ("WASHEEJ_MISSING_V2", "WASHEEJ_AGENT_S4", "WASHEEJ_AGENT_P8"):
    os.environ.pop(k, None)
from eval import msv2 as H
from washeej import config
from washeej.team.context import TeamContext
from washeej.tools import run_all
out = dict(label=config.SYNTHETIC_LABEL, datasets={})
for ds in sys.argv[1:]:
    base = TeamContext.load(ds)
    sample, origin = H.audit_sample(base)
    c, ids = Counter(), []
    for alerts in sample.values():
        for a in alerts:
            for e in run_all(base, a):
                if "error" in e.values:
                    c[f"{e.tool}: {e.values['error']}"] += 1
                    ids.append(a.alert_id)
    out["datasets"][ds] = dict(cases=sum(map(len, sample.values())), failures=dict(c), alerts=sorted(set(ids)))
    print(ds, dict(c), flush=True)
(H.OUT / "keyerror_val_off.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

"""Mechanism check for ALM-02428 (val2, Part M on, average balance removed). SYNTHETIC DATA ONLY. Reads no hidden label.

  python eval/msv2_alm02428.py      (PYTHONPATH=.)   docs/program/26_Missing_Source_V2_Audit.md section 2.2
"""
import json, os, sys
os.environ["WASHEEJ_AGENT_S4"] = "M"
os.environ.pop("WASHEEJ_AGENT_P8", None)
import pandas as pd
from eval import p8b_audit as B
from washeej.diagnose import diagnose
from washeej.missing_source import bound, missing_kinds
from washeej.schemas import HYPOTHESES
from washeej.tools import run_all
from washeej.team.tools import _trigger

base = B.TeamContext.load("team_v41_central_val2")
a = next(x for x in base.alerts if x.alert_id == "ALM-02428")


def show(label, ctx):
    items = run_all(ctx, a)
    dx = diagnose(a, items)
    sums = {h: {d: round(sum(e.strength for e in items if e.available and e.hypothesis == h and e.direction == d), 3)
                for d in ("for", "against")} for h in HYPOTHESES}
    per_item = [(e.tool, e.hypothesis, e.direction, round(e.strength, 3), e.available, e.values.get("missing_source"))
                for e in items if e.direction != "neutral" or not e.available]
    print(json.dumps(dict(run=label, trigger=_trigger(a), tier=a.tier, as_of=str(a.as_of), verdict=dx.verdict.value,
                          scores={s.name: s.score for s in dx.hypotheses}, margin=dx.margin, sums=sums,
                          missing_kinds=sorted(missing_kinds(items)), ruleC_bound_on_verdict=bound(items, dx.verdict.value),
                          items=per_item), ensure_ascii=False))


show("full", base)
month = pd.Timestamp(a.as_of).to_period("M").to_timestamp()
for mode, m in (("never", None), ("stopped", month)):
    ctx = B.remove(base, "avg_balance", m)
    B.predict(ctx)
    show(f"avg_balance {mode}", ctx)

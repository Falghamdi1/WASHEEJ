"""POST-HOC check of `pct_of_baseline` with the local model. SYNTHETIC DATA ONLY.

  python -m eval.agent_pct_check run
  python -m eval.agent_pct_check report

  same    the 50 cases of the agent evaluation again (the fix was DESIGNED on these: not independent evidence)
  fresh   other cases whose evidence now carries the percentage, each run WITH and WITHOUT it (paired), English
  arabic  a few more of those, Arabic report, paired
Writes agent_pct_check.json; the agent evaluation's own result files are not touched.
"""
from __future__ import annotations

import json
import re
import sys

import pandas as pd

from eval import agent_eval_v3 as A
from washeej import agent as G
from washeej import config
from washeej.gate import _PCT, normalise_digits
from washeej.team.context import TeamContext
from washeej.tools import run_all

KEY = "pct_of_baseline"
SEED, FRESH, ARABIC = 20261127, 60, 10
OUT = A.OUT / "agent_pct_check.json"
LEVEL = re.compile(r"^\s*%?\s*(of\s+(the\s+|its\s+|their\s+)?(\w+\s+){0,2}?(baseline|usual)|من\s)", re.I)


def without_key(ctx, alert):
    return [e.model_copy(update={"values": {k: v for k, v in e.values.items() if k != KEY}}) for e in run_all(ctx, alert)]


def one(ctx, alert_id, backend, language, with_key: bool) -> dict:
    G.run_all = run_all if with_key else without_key
    try:
        alert = ctx.alert(alert_id)
        inv = G.investigate(ctx, alert, mode="local", backend=backend, language=language)
    finally:
        G.run_all = run_all
    pcts = {e.values[KEY] for e in run_all(ctx, alert) if KEY in e.values}
    uses = []
    if inv.mode == "local" and inv.gate.passed:                 # what a manager would actually see
        rep = inv.report
        for text in [rep.headline, rep.next_investigation, *[s.text for s in rep.statements]]:
            t = normalise_digits(text)
            for m in _PCT.finditer(t):
                x = float((m.group(1) or m.group(2)).replace(",", ""))
                if x in pcts:
                    uses.append(dict(level_wording=bool(LEVEL.match(t[m.end():])), sentence=text))
    return dict(mode=inv.mode, passed=inv.gate.passed, first_passed=not inv.first_attempt_failures if inv.attempts else None,
                failures=inv.gate.failures, uses=uses, error=inv.llm_error)


def eligible() -> pd.DataFrame:
    """Central validation cases (agent evaluation case table) whose evidence carries the percentage, not in the first sample."""
    d = pd.read_parquet(A.OUT / "agent_scored_val.parquet")
    first = set(A.local_sample().customer_id)
    d = d[~d.customer_id.isin(first) & (d.verdict != "seasonal")].sample(frac=1, random_state=SEED)
    ctxs, keep = {}, []
    for r in d.itertuples():
        name = r.customer_id.split(":")[0]
        ctx = ctxs.get(name) or ctxs.setdefault(name, TeamContext.load(name))
        if any(KEY in e.values for e in run_all(ctx, ctx.alert(r.alert_id))):
            keep.append(dict(customer_id=r.customer_id, alert_id=r.alert_id, scenario=r.scenario_id))
        if len(keep) == FRESH + ARABIC:
            break
    return pd.DataFrame(keep)


def run() -> None:
    from washeej.llm.backends import backend_from_env
    backend = backend_from_env()
    ctxs, rows = {}, []
    first = A.local_sample().sort_values("customer_id")
    other = eligible()
    jobs = [("same", r.customer_id, r.alert_id, r.scenario_id, "en", True) for r in first.itertuples()]
    for i, r in enumerate(other.itertuples()):
        part, lang = ("fresh", "en") if i < FRESH else ("arabic", "ar")
        jobs += [(part, r.customer_id, r.alert_id, r.scenario, lang, k) for k in (False, True)]
    for i, (part, cid, aid, scen, lang, k) in enumerate(jobs, 1):
        name = cid.split(":")[0]
        ctx = ctxs.get(name) or ctxs.setdefault(name, TeamContext.load(name))
        rows.append(dict(part=part, customer_id=cid, scenario=scen, with_key=k) | one(ctx, aid, backend, lang, k))
        OUT.write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, model=backend.model, rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
        print(i, "of", len(jobs), part, scen, "with" if k else "without", rows[-1]["mode"], rows[-1]["passed"], flush=True)


def report() -> None:
    d = pd.DataFrame(json.loads(OUT.read_text(encoding="utf-8"))["rows"])
    m = d[d["mode"] == "local"]
    for (part, k), g in m.groupby(["part", "with_key"]):
        print(f"{part:7s} {'with' if k else 'without':8s} passed {int(g.passed.sum())}/{len(g)}  first draft {int(g.first_passed.astype(bool).sum())}/{len(g)}")
    before = pd.read_parquet(A.OUT / "agent_local_val.parquet")
    same = d[d.part == "same"].reset_index(drop=True)
    assert list(same.scenario) == list(before.scenario)
    was = ~before.gate_passed & (before["mode"] == "local")
    print(f"same cases: evaluation run {int(before.gate_passed[before['mode'] == 'local'].sum())}/{int((before['mode'] == 'local').sum())}; "
          f"of its {int(was.sum())} blocked, now passed {int(same.passed[was].sum())}; of its passed, now blocked {int((~same.passed & before.gate_passed).sum())}")
    print("failures:", sorted((r.part, r.with_key, r.scenario, f) for r in m[~m.passed].itertuples() for f in r.failures))
    uses = [(r.part, u["level_wording"], u["sentence"]) for r in m[m.with_key].itertuples() for u in r.uses]
    print("percentages used in passed reports:", len(uses), "worded as a level:", sum(x[1] for x in uses))
    for x in uses:
        if not x[1]:
            print("  READ:", x[0], x[2])
    print("errors:", int(d.error.notna().sum()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run, "report": report}[sys.argv[1]]()

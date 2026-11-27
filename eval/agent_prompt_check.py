"""POST-HOC comparison of report prompt v2 (default) and v3 (v2 plus the ratio rule), local model. SYNTHETIC DATA ONLY.

  python -m eval.agent_prompt_check run
  python -m eval.agent_prompt_check report

  fresh   the 60 English cases of the earlier percentage check (no-rise item present), paired v2/v3
  arabic  its 10 Arabic cases, paired
  sample  the 50 cases of the agent evaluation, paired (the failure pattern was FOUND on these: not independent)
Each pair is run in this session, alternating which version goes first. Draft texts are saved so they can be read.
Reading fixed before the run: v3 becomes a candidate default only if, on `fresh` and on `sample`, more cases pass only
with v3 than only with v2, and v3 shows no new kind of gate failure. Otherwise the user decides.
Writes agent_prompt_check.json; earlier result files are not touched.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

import pandas as pd

from eval import agent_eval_v3 as A
from washeej import agent as G
from washeej import config
from washeej.gate import _PCT, normalise_digits
from washeej.team.context import TeamContext
from washeej.tools import run_all

OUT = A.OUT / "agent_prompt_check.json"


def kind(failure: str) -> str:
    """A gate failure without its statement number and figures."""
    return re.sub(r"[-+]?\d[\d,.]*", "N", re.sub(r"^statement \d+: ", "", failure))


def ratio_percents(text: str, evidence) -> list[float]:
    """Percentages in a draft that equal 100 x a ratio value of the evidence."""
    ratios = [float(v) * 100 for e in evidence for k, v in e.values.items() if "ratio" in k and isinstance(v, (int, float))]
    out = []
    for m in _PCT.finditer(normalise_digits(text)):
        x = float((m.group(1) or m.group(2)).replace(",", ""))
        if any(abs(x - r) <= 0.51 for r in ratios):
            out.append(x)
    return out


def one(ctx, alert_id, backend, language, version: str) -> dict:
    os.environ["WASHEEJ_PROMPT_VERSION"] = version
    alert = ctx.alert(alert_id)
    inv = G.investigate(ctx, alert, mode="local", backend=backend, language=language)
    evidence = run_all(ctx, alert)
    return dict(mode=inv.mode, passed=inv.gate.passed, first_passed=not inv.first_attempt_failures if inv.attempts else None,
                failures=inv.gate.failures, first_failures=inv.first_attempt_failures, drafts=inv.raw_outputs,
                ratio_percents=[ratio_percents(d, evidence) for d in inv.raw_outputs],
                verdict=inv.report.verdict.value, deterministic=inv.diagnosis.verdict.value, error=inv.llm_error)


def jobs() -> list[tuple]:
    before = json.loads((A.OUT / "agent_pct_check.json").read_text(encoding="utf-8"))["rows"]
    old = [(r["part"], r["customer_id"], r["scenario"]) for r in before if r["part"] != "same" and not r["with_key"]]
    ids = pd.read_parquet(A.OUT / "agent_scored_val.parquet").set_index("customer_id").alert_id.to_dict()
    out = [(part, cid, ids[cid], scen, "ar" if part == "arabic" else "en") for part, cid, scen in old]
    out += [("sample", r.customer_id, r.alert_id, r.scenario_id, "en") for r in A.local_sample().sort_values("customer_id").itertuples()]
    return out


def run() -> None:
    from washeej.llm.backends import backend_from_env
    backend = backend_from_env()
    ctxs, rows, todo = {}, [], jobs()
    for i, (part, cid, aid, scen, lang) in enumerate(todo):
        name = cid.split(":")[0]
        ctx = ctxs.get(name) or ctxs.setdefault(name, TeamContext.load(name))
        for position, version in enumerate(("2", "3") if i % 2 == 0 else ("3", "2")):
            rows.append(dict(part=part, customer_id=cid, scenario=scen, version=version, position=position)
                        | one(ctx, aid, backend, lang, version))
        OUT.write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, model=backend.model, rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
        print(i + 1, "of", len(todo), part, scen, {r["version"]: r["passed"] for r in rows[-2:]}, flush=True)


def report() -> None:
    d = pd.DataFrame(json.loads(OUT.read_text(encoding="utf-8"))["rows"])
    print("errors:", int(d.error.notna().sum()))
    for part, g in d[d["mode"] == "local"].groupby("part"):
        t = g.pivot(index="customer_id", columns="version", values="passed").dropna().astype(bool)
        print(f"{part:7s} v2 {int(t['2'].sum())}/{len(t)}  v3 {int(t['3'].sum())}/{len(t)}  "
              f"only v3 {int((t['3'] & ~t['2']).sum())}  only v2 {int((t['2'] & ~t['3']).sum())}")
        for v, h in g.groupby("version"):
            kinds = Counter(kind(f) for fs in h[~h.passed.astype(bool)].failures for f in fs)
            print(f"   v{v} first draft {int(h.first_passed.astype(bool).sum())}/{len(h)}; drafts writing a ratio as percent "
                  f"{sum(bool(x) for r in h.ratio_percents for x in r)} of {sum(len(r) for r in h.ratio_percents)}; "
                  f"kept deterministic verdict among passed {int((h[h.passed.astype(bool)].verdict == h[h.passed.astype(bool)].deterministic).sum())}"
                  f"/{int(h.passed.astype(bool).sum())}")
            for k, n in kinds.most_common():
                print(f"      {n:3d}  {k}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run, "report": report}[sys.argv[1]]()

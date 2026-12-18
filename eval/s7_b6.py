"""Program Stage 7 Part B, check B6: the Stage 4 step 7 local-model sample redrafted on the final commit. SYNTHETIC DATA ONLY.
Plan: docs/program/23_Stage7_Plan.md section 3 (approved 18 Dec 2026). No gate change; results are reported, with no pass rule.

  python -m eval.s7_b6 draft       the same 100 held-out alerts as step 7 (seed 20261214, team_s4h_central_1), English and
                                   Arabic, local model, both agent switches unset    -> stage7/b6_drafts.jsonl (resumable)
  python -m eval.s7_b6 summary     every saved output through the gate with WASHEEJ_AGENT_S4 off, G and GE, for these drafts and
                                   the 16 Dec step 7 drafts side by side                -> stage7/b6_summary.json

Step 7's own commands refuse to run on changed code (eval.s4_agent.step7_guard), and its outputs are written once; this file
reuses its sample, drafting and replay functions and writes only under stage7/.
"""
from __future__ import annotations

import json
import os
import sys
import time

import pandas as pd

from eval import s4_agent as S
from washeej import config

OUT = config.RESULTS / "stage7"
DRAFTS = OUT / "b6_drafts.jsonl"
STEP7 = S.OUT / "s4_sample_drafts_heldout.jsonl"
N = S.STEP7_N


def draft() -> None:
    S.switch_off()
    from washeej.agent import investigate
    from washeej.team.context import TeamContext
    name = S.NAMES["heldout"][0]
    picks = S.sample_alerts(pd.read_parquet(S.OUT / "s4_cases_heldout_off.parquet"), N, name)
    step7 = [json.loads(x)["case"] for x in STEP7.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert sorted(set(picks)) == sorted(set(step7)), "the sample differs from step 7's"
    ctx = TeamContext.load(name)
    by_id = {a.alert_id: a for a in ctx.alerts}
    OUT.mkdir(parents=True, exist_ok=True)
    done = set()
    if DRAFTS.exists():
        done = {(json.loads(x)["case"], json.loads(x)["language"]) for x in DRAFTS.read_text(encoding="utf-8").splitlines() if x.strip()}
    t0 = time.time()
    with DRAFTS.open("a", encoding="utf-8") as f:
        for pid in picks:
            for lang in ("en", "ar"):
                if (pid, lang) in done:
                    continue
                t1 = time.time()
                inv = investigate(ctx, by_id[pid], mode="local", language=lang)
                if inv.mode != "local" or inv.llm_error:
                    raise SystemExit(f"stopped: {pid} {lang} ran as {inv.mode} ({inv.llm_error})")
                f.write(json.dumps(dict(wall_seconds=round(time.time() - t1, 2), dataset=name, case=pid, language=lang, mode=inv.mode,
                                        model=inv.model, verdict=inv.diagnosis.verdict.value, attempts=inv.attempts, json_valid=inv.json_valid,
                                        first_attempt_failures=inv.first_attempt_failures, gate_passed=inv.gate.passed,
                                        gate_failures=inv.gate.failures, llm_error=inv.llm_error, seconds=round(inv.seconds, 2),
                                        raw_outputs=inv.raw_outputs, final_report=inv.report.model_dump(mode="json"),
                                        label=config.SYNTHETIC_LABEL), ensure_ascii=False) + "\n")
                f.flush()
                print(pid, lang, "gate", inv.gate.passed, f"{inv.seconds:.1f} s", flush=True)
    print("wall", round(time.time() - t0, 1), "s")


def _stats(path) -> dict:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    out = dict(drafts=len(rows), recorded={})
    for lang in ("en", "ar"):
        r = [x for x in rows if x["language"] == lang]
        out["recorded"][lang] = dict(n=len(r), gate_passed=sum(x["gate_passed"] for x in r),
                                     first_attempt_passed=sum(not x["first_attempt_failures"] for x in r))
    for sw in ("off", "G", "GE"):
        if sw == "off":
            os.environ.pop(S.SWITCH, None)
        else:
            os.environ[S.SWITCH] = sw
        try:
            rep = S.replay_drafts(path)
        finally:
            os.environ.pop(S.SWITCH, None)
        last = [r for r in rep if r["last"]]
        out[f"final_output_blocked_{sw}"] = {lang: sum(bool(r["new"]) for r in last if r["language"] == lang) for lang in ("en", "ar")}
    return out


def summary() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, note="reported only; no pass rule and no gate change (plan B6)",
               stage7=_stats(DRAFTS), step7_16dec=_stats(STEP7))
    (OUT / "b6_summary.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1:]
    if cmd not in (["draft"], ["summary"]):
        raise SystemExit(__doc__)
    {"draft": draft, "summary": summary}[cmd[0]]()

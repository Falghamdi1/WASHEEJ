"""Program Stage 4 harness: investigation intelligence. SYNTHETIC DATA ONLY.

  python -m eval.s4_agent fingerprint        # T1 reference at the start commit; recorded once, before any change under washeej/
  python -m eval.s4_agent adversarial        # T3 set through the gate as it is (starting value; T2 reference for the set)
  python -m eval.s4_agent cases --split dev  # case table on public data (Phase 8 rows), switch off
  python -m eval.s4_agent count              # Part X case counts on dev and the number of held-out seeds (from 72020)
  python -m eval.s4_agent sample --n 4       # local model (qwen3:8b), English and Arabic, current gate; every draft saved

Pre-registration: docs/program/17_Stage4_Protocol.md (approved 14 Dec 2026). The held-out commands are added after the
freeze. Hidden labels are joined only in `count` (eval only), after the case table is produced.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

from eval import agent_eval_v3 as A
from eval import early_eval as E
from eval import p8_agent as P8
from washeej import config

SWITCH = "WASHEEJ_AGENT_S4"
START_COMMIT = "90dfedf"                                  # protocol approved; washeej/ unchanged since d873017
OUT = config.RESULTS / "program_stage4"
FIXTURES = config.ROOT / "tests" / "fixtures"
FINGERPRINTS = FIXTURES / "s4_off_fingerprints.json"      # T1, recorded once
ADVERSARIAL = FIXTURES / "s4_adversarial.json"            # T3, labels fixed before any Part G rule
ADVERSARIAL_START = FIXTURES / "s4_adversarial_start.json"   # the start-commit gate's result on T3 (T2 reference)
FINGERPRINTED = P8.FINGERPRINTED                          # team_v1, team_v41_central_val1, weekly dev
NAMES = P8.NAMES
HELD_OUT_FIRST_SEED = 72020
SAMPLE_SEED = 20261214

# Part X: candidate -> generator scenarios it should cover, and their look-alikes (eval only; fixed in step 1, 14 Dec,
# before any case was counted). Payroll change takes P04, so product-specific decline is P05-P06 (one primary each).
X_MAP = {
    "product_specific_decline": dict(cases=("P05", "P06"), look_alikes=("T_renewal", "T_channel")),
    "payment_channel_change": dict(cases=("T_channel",), look_alikes=("P06", "P08")),
    "payer_migration": dict(cases=("P01", "P02"), look_alikes=("T_contraction", "T_season")),
    "payroll_change": dict(cases=("P04",), look_alikes=("T_restructure", "T_contraction")),
    "refinancing": dict(cases=("T_renewal", "T_restructure"), look_alikes=("P04", "P05")),
    "recovery": dict(cases=("R14",), look_alikes=("T_shock",)),
}


def switch_off() -> None:
    assert os.environ.get(SWITCH) is None and os.environ.get("WASHEEJ_AGENT_P8") is None, "run with both switches unset"


# ===================================================================================== T1 fingerprint
def fingerprint(name: str) -> dict:
    """Every alert: diagnosis, gated template report in English and Arabic, gate result; team data also concern, primary
    explanation, breadth and the ten-question check."""
    from washeej.context import DataContext
    from washeej.diagnose import diagnose
    from washeej.gate import apply_gate
    from washeej.i18n import tr
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    team = name.startswith("team_")
    ctx = (TeamContext if team else DataContext).load(name)
    h = hashlib.sha256()
    counts = dict(gate_passed=0, questions_checked=0)          # protocol section 2 starting values (Part G reports both)
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        dx = diagnose(a, run_all(ctx, a))
        g = apply_gate(template_report(a, dx), dx, a)
        r = g.final_report
        counts["gate_passed"] += g.passed
        ar = dict(headline=tr(r.headline), statements=[tr(s.text) for s in r.statements], next=tr(r.next_investigation),
                  missing=[tr(m) for m in r.missing_evidence])
        row = dict(diagnosis=dx.model_dump(mode="json"), report=r.model_dump(mode="json"), report_ar=ar, passed=g.passed)
        if team:
            s = assess(a, dx, r)
            row.update(concern=s.concern, primary=s.primary_explanation, breadth=s.breadth, families=s.families,
                       questions_checked=s.questions_checked, question_failures=s.question_failures)
            counts["questions_checked"] += s.questions_checked
        h.update(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
    if not team:
        counts.pop("questions_checked")
    return dict(alerts=len(ctx.alerts), sha256=h.hexdigest(), **counts)


def main_fingerprint(args) -> None:
    assert not FINGERPRINTS.exists(), f"{FINGERPRINTS} exists: the reference is recorded once, before any change"
    switch_off()
    res = dict(start_commit=START_COMMIT, **{n: fingerprint(n) for n in FINGERPRINTED})
    FINGERPRINTS.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


# ===================================================================================== T3 adversarial set
def hosts() -> dict:
    """One real team_v1 alert per verdict (the first by alert id), with its diagnosis: the context each sentence is judged in."""
    from washeej.diagnose import diagnose
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load("team_v1")
    out = {}
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        dx = diagnose(a, run_all(ctx, a))
        out.setdefault(dx.verdict.value, (a, dx))
    return out


def gate_item(item: dict, evidence: dict, host) -> list[str]:
    """The item's statements in place of the host's template statements; its evidence added to the host's. Gate failures."""
    from washeej.gate import check
    from washeej.report import template_report
    from washeej.schemas import EvidenceItem, Statement
    a, dx = host
    extra = {k: EvidenceItem(evidence_id=f"T3-{k}", text="", strength=0.5, **v) for k, v in evidence.items()}
    dx2 = dx.model_copy(update={"evidence": list(dx.evidence) + list(extra.values())})
    stmts = [Statement(text=s["text"], kind=s["kind"], evidence_ids=[f"T3-{k}" for k in s["evidence"]]) for s in item["statements"]]
    rep = template_report(a, dx).model_copy(update={"statements": stmts})
    return check(rep, dx2, a)


def spec_sha() -> str:
    """Hash of the T3 set with line endings normalised: the labels may not change after the start result is recorded."""
    return hashlib.sha256(ADVERSARIAL.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def run_adversarial(spec: dict | None = None) -> list[dict]:
    spec = spec or json.loads(ADVERSARIAL.read_text(encoding="utf-8"))
    hs = hosts()
    out = []
    for it in spec["items"]:
        fails = gate_item(it, spec["evidence"], hs[it["host"]])
        out.append(dict(id=it["id"], lang=it["lang"], category=it["category"], label=it["label"],
                        result="block" if fails else "pass", failures=fails))
    return out


def main_adversarial(args) -> None:
    switch_off()
    rows = run_adversarial()
    agree = sum(r["result"] == r["label"] for r in rows)
    res = dict(label=config.SYNTHETIC_LABEL, start_commit=START_COMMIT, spec_sha256=spec_sha(), items=len(rows), agree_with_label=agree,
               by_category={c: [sum(r["result"] == r["label"] for r in g), len(g)]
                            for c, g in pd.DataFrame(rows).groupby("category").apply(lambda d: d.to_dict("records")).items()},
               rows=rows)
    if not ADVERSARIAL_START.exists():                      # the T2 reference for the set: recorded once, at the start commit
        ADVERSARIAL_START.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, ensure_ascii=False))
    for r in rows:
        print(r["id"], r["lang"], r["category"], "label", r["label"], "gate", r["result"])


# ===================================================================================== cases and counts
def cases_path(split: str, switch: str = "off"):
    return OUT / f"s4_cases_{split}_{switch}.parquet"


def main_cases(args) -> None:
    switch_off()
    names = NAMES[args.split]
    parts = [A.rows_for(n) for n in names]                 # one dataset at a time (machine limits)
    cases = pd.concat([E.prefix(p, n) for n, p in zip(names, parts)], ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cases.to_parquet(cases_path(args.split))
    print(args.split, "alerts", len(cases))


def recovery_starts(names) -> pd.DataFrame:
    """R14 has no onset_at (the generator sets it for decline and distress only). Its slip peaks 90 days before
    recovery_at and then reverses, so the recovery window starts at that peak. Hidden truth: eval only."""
    out = []
    for n in names:
        t = pd.read_parquet(config.SYNTH / n / "hidden" / "v3_truth_hidden.parquet", columns=["customer_id", "role", "recovery_at"])
        t = E.prefix(t[t.role == "recovery"], n)
        out.append(t.assign(t0_month=(t.recovery_at - pd.Timedelta(days=90)).dt.to_period("M").dt.to_timestamp())[["customer_id", "t0_month"]])
    return pd.concat(out, ignore_index=True)


def recovery_after(cases: pd.DataFrame, truth: pd.DataFrame, starts: pd.DataFrame) -> pd.DataFrame:
    """Recovery customers are not in Phase 8's 'after' unit: first alert from the peak of the slip to 5 months later."""
    j = (cases.merge(truth[truth.role == "recovery"], on="customer_id").merge(starts, on="customer_id")
         .sort_values(["customer_id", "month", "tier", "alert_id"]))
    rel = (j.month.dt.year - j.t0_month.dt.year) * 12 + j.month.dt.month - j.t0_month.dt.month
    return j[rel.between(0, 5)].groupby("customer_id", sort=False).head(1).drop(columns="t0_month").reset_index(drop=True)


def x_units(cases: pd.DataFrame, names) -> pd.DataFrame:
    """Part X's unit: Phase 8's 'after' unit, plus recovery customers by recovery_after."""
    u = P8.units(cases, names)
    after = u[u.unit == "after"]
    rec = recovery_after(cases, P8.load_truth(names), recovery_starts(names)).assign(unit="after")
    return pd.concat([after, rec], ignore_index=True)


def seeds_needed(counts: dict) -> int:
    """Phase 8 rule: fewest seeds (6 to 12) giving every judged candidate at least 30 expected cases."""
    return P8.seeds_needed(counts)


def main_count(args) -> None:
    names = NAMES["dev"]
    cases = pd.read_parquet(cases_path("dev"))
    u = x_units(cases, names)
    counts, look, start = {}, {}, {}
    for cand, m in X_MAP.items():
        g = u[u.scenario_id.isin(m["cases"])]
        counts[cand] = int(len(g))
        look[cand] = int(u.scenario_id.isin(m["look_alikes"]).sum())
        start[cand] = dict(primary=g.primary.value_counts().to_dict(), verdicts=g.verdict.value_counts().to_dict())
    reachable = {c: n for c, n in counts.items() if n / 3 * 12 >= P8.MIN_CASES}      # at least 20 cases within 12 seeds
    n = seeds_needed(reachable) if reachable else 12
    res = dict(label=config.SYNTHETIC_LABEL, start_commit=START_COMMIT, datasets=list(names), x_map=X_MAP,
               dev_cases=counts, dev_look_alike_cases=look, starting_values=start,
               not_judgeable=sorted(set(counts) - set(reachable)), held_out_seeds=n,
               held_out_seed_list=list(range(HELD_OUT_FIRST_SEED, HELD_OUT_FIRST_SEED + n)),
               expected_held_out_cases={c: round(k / 3 * n, 1) for c, k in counts.items()},
               all_alerts=int(len(cases)))
    from eval.s2_seeds import USED
    assert not set(res["held_out_seed_list"]) & USED, "a held-out seed is in the used list"
    (OUT / "s4_step1_counts.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


# ===================================================================================== local-model sample
def sample_alerts(cases: pd.DataFrame, n: int) -> list[str]:
    """Fixed-seed sample of dev1 alerts, spread over verdicts the local model writes (seasonal goes to the pre-check)."""
    d = cases[cases.customer_id.str.startswith(NAMES["dev"][0] + ":") & (cases.verdict != "seasonal")].sort_values("alert_id")
    rng = np.random.default_rng(SAMPLE_SEED)
    per = {v: g.alert_id.tolist() for v, g in d.groupby("verdict")}
    picks: list[str] = []
    while len(picks) < n and any(per.values()):
        for v in sorted(per):
            if per[v] and len(picks) < n:
                picks.append(per[v].pop(int(rng.integers(len(per[v])))))
    return picks


def main_sample(args) -> None:
    """Runs the agent in local mode on the sample, English then Arabic per case, and appends every draft to a JSONL file."""
    switch_off()
    from washeej.agent import investigate
    from washeej.team.context import TeamContext
    cases = pd.read_parquet(cases_path("dev"))
    picks = sample_alerts(cases, args.n)
    name = NAMES["dev"][0]
    ctx = TeamContext.load(name)
    by_id = {a.alert_id: a for a in ctx.alerts}            # case tables prefix customer ids only; alert ids are raw
    path = OUT / f"s4_sample_drafts_{args.tag}.jsonl"
    done = set()
    if path.exists():
        done = {(json.loads(x)["case"], json.loads(x)["language"]) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()}
    t0 = time.time()
    with path.open("a", encoding="utf-8") as f:
        for pid in picks:
            for lang in ("en", "ar"):
                if (pid, lang) in done:
                    continue
                t1 = time.time()
                inv = investigate(ctx, by_id[pid], mode="local", language=lang)
                if inv.mode != "local" or inv.llm_error:      # model down: stop rather than save template reports as drafts
                    raise SystemExit(f"stopped: {pid} {lang} ran as {inv.mode} ({inv.llm_error})")
                row = dict(wall_seconds=round(time.time() - t1, 2),case=pid, language=lang, mode=inv.mode, model=inv.model, verdict=inv.diagnosis.verdict.value,
                           tools_called=inv.tools_called, invalid_tool_calls=inv.invalid_tool_calls,
                           tool_selection_fallback=inv.tool_selection_fallback, attempts=inv.attempts, json_valid=inv.json_valid,
                           first_attempt_failures=inv.first_attempt_failures, gate_passed=inv.gate.passed,
                           gate_failures=inv.gate.failures, llm_error=inv.llm_error, seconds=round(inv.seconds, 2),
                           output_tokens=inv.output_tokens, raw_outputs=inv.raw_outputs,
                           final_report=inv.report.model_dump(mode="json"), start_commit=START_COMMIT,
                           label=config.SYNTHETIC_LABEL)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(pid, lang, inv.mode, "gate", inv.gate.passed, f"{inv.seconds:.1f} s", flush=True)
    print("wall", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = dict(fingerprint=main_fingerprint, adversarial=main_adversarial, cases=main_cases, count=main_count, sample=main_sample)
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=cmds)
    ap.add_argument("--split", choices=NAMES, default="dev")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--tag", default="timing")
    ns = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cmds[ns.cmd](ns)

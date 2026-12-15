"""Program Stage 4 harness: investigation intelligence. SYNTHETIC DATA ONLY.

  python -m eval.s4_agent fingerprint        # T1 reference at the start commit; recorded once, before any change under washeej/
  python -m eval.s4_agent adversarial        # T3 set through the gate as it is (starting value; T2 reference for the set)
  python -m eval.s4_agent cases --split dev  # case table on public data (Phase 8 rows), switch off
  python -m eval.s4_agent count              # Part X case counts on dev and the number of held-out seeds (from 72020)
  python -m eval.s4_agent sample --n 4       # local model (qwen3:8b), English and Arabic, current gate; every draft saved
  python -m eval.s4_agent replay --tag start # T2 on the saved drafts: start-commit gate vs the gate now (switch as set)
  python -m eval.s4_agent templates --datasets team_v1,dev   # T4 and T2 on template reports, ten-question check

Pre-registration: docs/program/17_Stage4_Protocol.md (approved 14 Dec 2026). The held-out commands are added after the
freeze. Hidden labels are joined only in `count` (eval only), after the case table is produced.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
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
HELD_OUT_FIRST_SEED = 72020
# Step 6 (amendment 15 Dec 2026, before any held-out data): seven held-out datasets, seeds 72020-72026 (step 1 count)
HELD_OUT_SEEDS = tuple(range(HELD_OUT_FIRST_SEED, HELD_OUT_FIRST_SEED + 7))
NAMES = {**P8.NAMES, "heldout": tuple(f"team_s4h_central_{i}" for i in range(1, 8))}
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


def gate_item(item: dict, evidence: dict, host, check=None) -> list[str]:
    """The item's statements in place of the host's template statements; its evidence added to the host's. Gate failures
    (from `check`, default the gate as it is now, switch as set)."""
    if check is None:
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


def run_adversarial(spec: dict | None = None, check=None) -> list[dict]:
    spec = spec or json.loads(ADVERSARIAL.read_text(encoding="utf-8"))
    hs = hosts()
    out = []
    for it in spec["items"]:
        fails = gate_item(it, spec["evidence"], hs[it["host"]], check)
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
def sample_alerts(cases: pd.DataFrame, n: int, dataset: str = NAMES["dev"][0]) -> list[str]:
    """Fixed-seed sample of one dataset's alerts (dev1 in step 1, the first held-out dataset in step 7), spread over
    verdicts the local model writes (seasonal goes to the pre-check)."""
    d = cases[cases.customer_id.str.startswith(dataset + ":") & (cases.verdict != "seasonal")].sort_values("alert_id")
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
    if args.split == "heldout":                             # step 7 (amendment 15 Dec 2026): frozen code, fixed n and tag
        s7 = step7_guard()
        assert args.n == s7["sample_n"] and args.tag == "heldout", "step 7 runs the recorded sample only"
        cases, name = pd.read_parquet(OUT / "s4_cases_heldout_off.parquet"), NAMES["heldout"][0]
    else:
        cases, name = pd.read_parquet(cases_path("dev")), NAMES["dev"][0]
    picks = sample_alerts(cases, args.n, name)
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
                row = dict(wall_seconds=round(time.time() - t1, 2), dataset=name, case=pid, language=lang, mode=inv.mode, model=inv.model, verdict=inv.diagnosis.verdict.value,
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


# ===================================================================================== Part G: start gate, replay, templates
_START_GATE = None
G_RULES = ("G1 direction", "G2 measure", "G3 near-repeat", "G4 verdict")    # tags on Part G failure messages


def start_gate():
    """washeej/gate.py exactly as at the start commit, loaded from git: the reference for T2 and T7."""
    global _START_GATE
    if _START_GATE is None:
        import subprocess
        import types
        src = subprocess.run(["git", "show", f"{START_COMMIT}:washeej/gate.py"], cwd=config.ROOT, capture_output=True,
                             check=True).stdout.decode("utf-8")
        mod = types.ModuleType("s4_start_gate")
        mod.__file__ = f"git:{START_COMMIT}:washeej/gate.py"
        sys.modules["s4_start_gate"] = mod
        exec(compile(src, mod.__file__, "exec"), mod.__dict__)
        _START_GATE = mod
    return _START_GATE


def check_abstain(check, rep, dx, alert) -> list[str]:
    """As washeej.agent._check_with_abstain, with the gate's check passed in."""
    from washeej.schemas import Verdict
    if rep.verdict == Verdict.INCONCLUSIVE and dx.verdict != Verdict.INCONCLUSIVE:
        dx = dx.model_copy(update={"verdict": Verdict.INCONCLUSIVE, "confidence": "n/a"})
    return check(rep, dx, alert)


def rules_hit(failures: list[str]) -> list[str]:
    return sorted({r for f in failures for r in G_RULES if r + ":" in f})


def replay_drafts(path) -> list[dict]:
    """Every saved model output (each attempt), re-parsed with the agent's parser and checked by the start gate and by
    the gate as it is now (switch as set). `recorded` is what the run itself logged for that attempt."""
    from washeej.agent import _parse_report
    from washeej.diagnose import diagnose
    from washeej.gate import check
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    ctxs, old, dxs, out = {}, start_gate().check, {}, []
    for r in rows:
        name = r.get("dataset", NAMES["dev"][0])           # step 1 rows carry no dataset: dev1
        if name not in ctxs:
            ctx = TeamContext.load(name)
            ctxs[name] = (ctx, {a.alert_id: a for a in ctx.alerts})
        ctx, by_id = ctxs[name]
        a = by_id[r["case"]]
        if (name, r["case"]) not in dxs:
            dxs[(name, r["case"])] = diagnose(a, run_all(ctx, a))
        dx = dxs[(name, r["case"])]
        for i, raw in enumerate(r["raw_outputs"], 1):
            try:
                rep = _parse_report(raw, a, dx, r["language"])
                f_old, f_new = check_abstain(old, rep, dx, a), check_abstain(check, rep, dx, a)
            except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
                f_old = f_new = [f"output is not a valid report JSON ({type(e).__name__})"]
            last = i == len(r["raw_outputs"])
            recorded = r["first_attempt_failures"] if i == 1 else ([] if r["gate_passed"] else r["gate_failures"])
            if last and i == 1 and not r["gate_passed"]:
                recorded = r["gate_failures"]
            out.append(dict(case=r["case"], language=r["language"], verdict=r["verdict"], attempt=i, last=last,
                            recorded=recorded, old=f_old, new=f_new, rules=rules_hit(f_new)))
    return out


def main_replay(args) -> None:
    """T2 on the step 1 drafts, and what Part G blocks on them (switch as set). Summary to program_stage4/."""
    sw = os.environ.get(SWITCH) or "off"
    if args.tag == "heldout":
        step7_guard(OUT / f"s4_replay_{args.tag}_{sw}.json")
    path = OUT / f"s4_sample_drafts_{args.tag}.jsonl"
    rows = replay_drafts(path)
    same = sum(r["old"] == r["recorded"] for r in rows)
    loosened = [(r["case"], r["language"], r["attempt"]) for r in rows if r["old"] and not r["new"]]
    newly = [r for r in rows if not r["old"] and r["new"]]
    res = dict(label=config.SYNTHETIC_LABEL, switch=sw, drafts=args.tag, outputs=len(rows),
               start_gate_reproduces_recorded=[same, len(rows)], t2_loosened=loosened,
               blocked_old={lang: sum(bool(r["old"]) for r in rows if r["language"] == lang) for lang in ("en", "ar")},
               blocked_new={lang: sum(bool(r["new"]) for r in rows if r["language"] == lang) for lang in ("en", "ar")},
               newly_blocked={lang: sum(r["language"] == lang for r in newly) for lang in ("en", "ar")},
               rule_hits_all={lang: {g: sum(g in r["rules"] for r in rows if r["language"] == lang) for g in G_RULES} for lang in ("en", "ar")},
               rule_hits_newly={lang: {g: sum(g in r["rules"] for r in newly if r["language"] == lang) for g in G_RULES} for lang in ("en", "ar")})
    (OUT / f"s4_replay_{args.tag}_{sw}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / f"s4_replay_{args.tag}_{sw}_rows.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")


def _texts(rep) -> list[str]:
    return [rep.headline, rep.next_investigation, *rep.missing_evidence, *[s.text for s in rep.statements]]


def _figures(texts) -> list[float]:
    out = []
    for t in texts:
        t = re.sub(r"(?<=\d)[,٬](?=\d)", "", (t or "").translate(_INDIC))
        out += [float(x) for x in re.findall(r"\d+(?:\.\d+)?", t)]
    return sorted(out)


def ar_checks(en_texts, ar_texts) -> dict:
    """Part AR, deterministic (section 4): no en-dash range, same figures as the English report (sign and order not
    compared), and where "%" sits. The protocol writes the placement as "%15"; the catalog writes "{p}%", so both
    placements are counted and the reading is left to the user."""
    ar = " ".join(t or "" for t in ar_texts).translate(_INDIC)
    return dict(en_dash_range=bool(re.search(r"\d\s*[–—]\s*\d", ar)), figures_differ=_figures(en_texts) != _figures(ar_texts),
                pct_after_number=len(re.findall(r"\d%", ar)), pct_before_number=len(re.findall(r"%\d", ar)))


def template_rows(name: str) -> list[dict]:
    """Every alert's template report, English and Arabic, through the start gate and the gate as it is now (switch as
    set); team data also the ten-question check."""
    from washeej.context import DataContext
    from washeej.diagnose import diagnose
    from washeej.gate import check
    from washeej.i18n import tr
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    team = name.startswith("team_")
    ctx = (TeamContext if team else DataContext).load(name)
    old, out = start_gate().check, []
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        dx = diagnose(a, run_all(ctx, a))
        en = template_report(a, dx)
        ar = en.model_copy(update=dict(headline=tr(en.headline), next_investigation=tr(en.next_investigation),
                                       missing_evidence=[tr(m) for m in en.missing_evidence],
                                       statements=[s.model_copy(update={"text": tr(s.text)}) for s in en.statements]))
        for lang, rep in (("en", en), ("ar", ar)):
            row = dict(dataset=name, alert_id=a.alert_id, language=lang, verdict=dx.verdict.value,
                       old=old(rep, dx, a), new=check(rep, dx, a))
            if lang == "ar":                    # Part AR deterministic checks (section 4), report fields
                row["ar"] = ar_checks(_texts(en), _texts(ar))
                row["ar"]["ids_or_verdict_differ"] = ([s.evidence_ids for s in en.statements] != [s.evidence_ids for s in ar.statements]
                                                      or en.verdict != ar.verdict)
            if team and lang == "en":
                s = assess(a, dx, en)
                row.update(questions_checked=s.questions_checked, question_failures=s.question_failures)
            out.append(row)
    return out


def main_templates(args) -> None:
    """T4 (templates pass with the switch on), T2 on templates, ten-question pass rate (switch as set)."""
    sw = os.environ.get(SWITCH) or "off"
    if args.tag == "heldout":
        heldout_output_guard(OUT / f"s4_templates_{args.tag}_{sw}.json")
    res = dict(label=config.SYNTHETIC_LABEL, switch=sw, datasets={})
    for name in args.datasets.split(","):
        rows = template_rows(name)
        d = {}
        for lang in ("en", "ar"):
            R = [r for r in rows if r["language"] == lang]
            d[lang] = dict(alerts=len(R), pass_old=sum(not r["old"] for r in R), pass_new=sum(not r["new"] for r in R),
                           t2_loosened=[r["alert_id"] for r in R if r["old"] and not r["new"]],
                           failing_new=[(r["alert_id"], r["new"][:3]) for r in R if r["new"]][:20],
                           rule_hits={g: sum(g in rules_hit(r["new"]) for r in R) for g in G_RULES})
        A_ = [r["ar"] for r in rows if "ar" in r]
        d["ar_checks"] = dict(reports=len(A_), en_dash_range=sum(x["en_dash_range"] for x in A_),
                              figures_differ=sum(x["figures_differ"] for x in A_),
                              ids_or_verdict_differ=sum(x["ids_or_verdict_differ"] for x in A_),
                              reports_with_pct_after_number=sum(x["pct_after_number"] > 0 for x in A_),
                              reports_with_pct_before_number=sum(x["pct_before_number"] > 0 for x in A_),
                              reports_with_both=sum(x["pct_after_number"] > 0 and x["pct_before_number"] > 0 for x in A_),
                              first_differ=[r["alert_id"] for r in rows if "ar" in r and (r["ar"]["en_dash_range"] or r["ar"]["figures_differ"]
                                                                                          or r["ar"]["ids_or_verdict_differ"])][:20])
        q = [r for r in rows if "questions_checked" in r]
        if q:
            d["questions_checked"] = [sum(r["questions_checked"] for r in q), len(q)]
            d["question_failures_sample"] = [(r["alert_id"], r["question_failures"][:2]) for r in q if not r["questions_checked"]][:10]
        res["datasets"][name] = d
        print(name, json.dumps({k: (v if k.startswith("question") else {x: y for x, y in v.items() if x != "failing_new"})
                                for k, v in d.items()}, ensure_ascii=False), flush=True)
    (OUT / f"s4_templates_{args.tag}_{sw}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


# ===================================================================================== Part E: independent type check
# Keys that come from the interactions or the product register, not the monthly table (eval's own list; section 6 E).
E_NOT_MONTHLY = frozenset({"interactions_last_120_days", "messages_external_offer_or_exit", "pricing_requests", "service_complaints",
                           "management_changes", "distress_messages", "seasonal_explanations", "positive_interactions",
                           "renewal_notes", "service_complaints_120d", "closed_products", "products_held", "recorded_employees"})


def expected_types(ctx, alert, items) -> list[str]:
    """The type each item should have, from the public tables: whether its tool raises (called here directly), whether
    a month the alert reads (window and baseline) is not received in public/data_coverage, and whether the item reads the
    monthly table. "Missing" and the direction are the tool's own result for that item."""
    raised = set()
    for name, fn in ctx.tools.items():
        try:
            fn(ctx, alert)
        except Exception:
            raised.add(name)
    end = pd.Period(str(alert.as_of)[:7], "M")
    months = {(end - k).to_timestamp() for k in range(0, 9)}           # window (3 months) and baseline (6 months before it)
    cov = getattr(ctx, "coverage", None)
    flagged = cov is not None and bool(((cov.customer_id == alert.customer_id) & cov.month.isin(months)
                                        & (cov.status != "received")).any())
    last_year = {(end - 12 - k).to_timestamp() for k in range(0, 3)}    # the calendar check's same months last year
    flagged_ly = cov is not None and bool(((cov.customer_id == alert.customer_id) & cov.month.isin(last_year)
                                           & (cov.status != "received")).any())
    out = []
    for e in items:
        numeric = {k for k, v in e.values.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        monthly = e.tool not in ("data_coverage_check", "interactions_check") and not (numeric and numeric <= E_NOT_MONTHLY)
        if e.tool in raised:
            out.append("unavailable: tool error")
        elif not e.available:
            out.append("missing")
        elif (flagged and monthly) or (flagged_ly and "change_vs_same_months_last_year_pct" in e.values):
            out.append("unreliable")
        else:
            out.append({"for": "supporting", "against": "contradicting", "neutral": "neutral"}[e.direction])
    return out


def main_types(args) -> None:
    """Part E pass rule on one dataset: product type == independent type on every item (switch as set)."""
    from washeej.diagnose import diagnose
    from washeej.evidence_types import types_for
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    sw = os.environ.get(SWITCH) or "off"
    if args.tag == "heldout":
        heldout_output_guard(OUT / f"s4_types_{args.tag}_{sw}.json")
    res = dict(label=config.SYNTHETIC_LABEL, switch=sw, datasets={})
    for name in args.datasets.split(","):
        ctx = TeamContext.load(name)
        counts, wrong, alerts_with = {}, [], dict(unreliable=0, tool_error=0)
        for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
            items = diagnose(a, run_all(ctx, a)).evidence
            got, exp = types_for(items), expected_types(ctx, a, items)
            for e, g, x in zip(items, got, exp):
                counts[g] = counts.get(g, 0) + 1
                if g != x:
                    wrong.append((a.alert_id, e.evidence_id, g, x))
            alerts_with["unreliable"] += "unreliable" in got
            alerts_with["tool_error"] += "unavailable: tool error" in got
        res["datasets"][name] = dict(alerts=len(ctx.alerts), items_by_type=counts, mismatches=len(wrong), first_mismatches=wrong[:20],
                                     alerts_with=alerts_with)
        print(name, json.dumps(res["datasets"][name], ensure_ascii=False), flush=True)
    (OUT / f"s4_types_{args.tag}_{sw}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


# ===================================================================================== Part M on complete data
def main_mfull(args) -> None:
    """Part M on the full (complete) data: every alert with the switch off and with M. Rule C must withhold nothing that
    is not on an alert whose own months were not received; the F2 peer-flagged group is reported on its own. Hidden roles
    are joined after both runs."""
    from washeej.diagnose import diagnose
    from washeej.gate import apply_gate
    from washeej.missing_source import WITHHELD_LINE
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    from collections import Counter
    res = dict(label=config.SYNTHETIC_LABEL, datasets={})
    for name in args.datasets.split(","):
        ctx = TeamContext.load(name)
        cov = ctx.coverage
        bad = set() if cov is None else set(zip(*cov[cov.status != "received"][["customer_id", "month"]].values.T))
        rows = []
        for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
            out = {}
            for sw in (None, "M"):
                if sw:
                    os.environ[SWITCH] = sw
                else:
                    os.environ.pop(SWITCH, None)
                items = run_all(ctx, a)
                dx = diagnose(a, items)
                g = apply_gate(template_report(a, dx), dx, a)
                out[sw] = (items, dx, g, assess(a, dx, g.final_report))
            os.environ.pop(SWITCH, None)
            (i0, d0, g0, s0), (i1, d1, g1, s1) = out[None], out["M"]
            end = pd.Period(str(a.as_of)[:7], "M")
            own = any((a.customer_id, (end - k).to_timestamp()) in bad for k in range(9))
            key = lambda it: sorted((e.tool, e.hypothesis, e.direction, e.strength, e.available, e.text) for e in it)
            tools = sorted({e.tool for e in i0 + i1} - {t for t in {e.tool for e in i0 + i1}
                                                       if key([e for e in i0 if e.tool == t]) == key([e for e in i1 if e.tool == t])})
            rows.append(dict(alert_id=a.alert_id, customer_id=f"{name}:{a.customer_id}", own_flagged=own, tools_changed=",".join(tools),
                             verdict=d0.verdict.value, verdict_on=d1.verdict.value, concern=s0.concern, concern_on=s1.concern,
                             gate=g0.passed, gate_on=g1.passed, withheld=WITHHELD_LINE in d1.missing_evidence,
                             marked=sorted({str(e.values["missing_source"]) for e in i1 if "missing_source" in e.values})))
        d = pd.DataFrame(rows)
        truth = P8.load_truth((name,))[["customer_id", "role"]]
        d = d.merge(truth, on="customer_id", how="left")
        changed = d[d.tools_changed != ""]
        d["group"] = ["own month not received" if o else ("peer only (sector_compare)" if t == "sector_compare" else ("none" if t == "" else "other"))
                      for o, t in zip(d.own_flagged, d.tools_changed)]
        moved = d[(d.verdict != d.verdict_on) | (d.concern != d.concern_on)]
        res["datasets"][name] = dict(
            alerts=len(d), alerts_with_items_changed=int(len(changed)), by_group=d[d.group != "none"].group.value_counts().to_dict(),
            tools_changed=Counter(t for ts in changed.tools_changed for t in ts.split(",")),
            rule_c_withheld=int(d.withheld.sum()), rule_c_withheld_without_own_month=int((d.withheld & ~d.own_flagged).sum()),
            alerts_with_a_marker=int((d.marked.str.len() > 0).sum()), markers=Counter(k for ks in d.marked for k in ks),
            gate_failed_on=int((~d.gate_on).sum()), gate_failed_off=int((~d.gate).sum()),
            moves={f"{g} | {r} | verdict {a}->{b} | concern {c}->{e}": int(n) for (g, r, a, b, c, e), n in
                   moved.groupby(["group", "role", "verdict", "verdict_on", "concern", "concern_on"]).size().items()},
            decliners_newly_seasonal=int(((d.role == "decline") & (d.verdict != "seasonal") & (d.verdict_on == "seasonal")).sum()))
        print(name, json.dumps(res["datasets"][name], default=int), flush=True)
    (OUT / f"s4_mfull_{args.tag}.json").write_text(json.dumps(res, indent=1, default=int), encoding="utf-8")


# ===================================================================================== step 5: freeze and validation go / no-go
# Reading rules: docs/program/17a_Stage4_Freeze.md (written before the freeze commit and before any validation run).
FREEZE = OUT / "s4_freeze.json"
S4_SWITCHES = ("off", "G", "E", "M", "GEM", "GE")        # GE: amendment 15 Dec 2026 (M dropped)
TOP2 = ("early_warning", "high_priority")


def set_s4_switch(sw: str) -> None:
    """The Stage 4 switch for this process; the Phase 8 switch is never set here."""
    assert os.environ.get("WASHEEJ_AGENT_P8") is None, "the Phase 8 switch must be unset"
    if sw == "off":
        os.environ.pop(SWITCH, None)
    else:
        os.environ[SWITCH] = sw


def _git(*a) -> str:
    import subprocess
    return subprocess.run(["git", *a], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()


def frozen_files() -> list[str]:
    return sorted(f for f in _git("ls-files", "--", "washeej", "eval").splitlines() if f)


FREEZE_HO = OUT / "s4_freeze_heldout.json"                 # step 6: the commit held-out is scored at (amendment 15 Dec)


def s4_val_guard(switch: str, code_changed: bool, dirty: bool, out=OUT, split: str = "val") -> None:
    """Validation and held-out are one go / no-go per switch, on the frozen code (later commits may change only docs and
    tests)."""
    assert not code_changed, "code under washeej/ or eval/ differs from the freeze commit"
    assert not dirty, "there are uncommitted changes under washeej/ or eval/"
    assert not (out / f"s4_judge_{split}_{switch}.json").exists(), f"switch {switch} has already been judged on {split}"


def _code_guard(split: str = "val") -> tuple[str, bool, bool]:
    frozen = json.loads((FREEZE_HO if split == "heldout" else FREEZE).read_text(encoding="utf-8"))["commit"]
    changed = bool(_git("diff", "--name-only", frozen, "HEAD", "--", "washeej", "eval"))
    return frozen, changed, bool(_git("status", "--porcelain", "--", "washeej", "eval"))


def _frozen_guard(switch: str, split: str = "val") -> str:
    frozen, changed, dirty = _code_guard(split)
    s4_val_guard(switch, changed, dirty, split=split)
    return frozen


def heldout_output_guard(path) -> str:
    """Held-out outputs are written once, on the held-out freeze commit."""
    frozen, changed, dirty = _code_guard("heldout")
    s4_val_guard("-", changed, dirty, split="heldout")
    assert not path.exists(), f"{path.name} exists: held-out is scored once"
    return frozen


def verdict_moves(off: pd.DataFrame, on: pd.DataFrame) -> dict:
    """Verdict moves off -> on, pairing each alert within its own dataset (customer ids carry the dataset prefix)."""
    m = off.merge(on[["customer_id", "alert_id", "verdict"]], on=["customer_id", "alert_id"], suffixes=("", "_on"), validate="1:1")
    assert len(m) == len(off) == len(on), "switch off and on must have the same alerts"
    return {f"{a}->{b}": int(n) for (a, b), n in m.groupby(["verdict", "verdict_on"]).size().items() if a != b}


def main_freeze(args) -> None:
    """Record the frozen commit, every file under washeej/ and eval/ with its SHA-256, and library versions."""
    import platform
    from importlib.metadata import version
    assert not _git("status", "--porcelain", "--", "washeej", "eval", "tests"), "commit everything before the freeze"
    path = FREEZE_HO if args.split == "heldout" else FREEZE
    assert not path.exists(), "the freeze is recorded once"
    extra = {}
    if args.split == "heldout":                                   # amendment 15 Dec 2026: no product code changed since validation
        val = json.loads(FREEZE.read_text(encoding="utf-8"))["commit"]
        assert not _git("diff", "--name-only", val, "HEAD", "--", "washeej"), "washeej/ changed since the validation freeze"
        assert not any((config.SYNTH / n).exists() for n in NAMES["heldout"]), "held-out data must not exist at the freeze"
        extra = dict(validation_freeze=val, eval_changed_since=_git("diff", "--name-only", val, "HEAD", "--", "eval").split(),
                     amendment="user, 15 Dec 2026: \"Accept, score G, E, GE\"", switches=["off", "G", "E", "GE"],
                     datasets=dict(zip(NAMES["heldout"], HELD_OUT_SEEDS)))
    files = {f: hashlib.sha256((config.ROOT / f).read_bytes()).hexdigest() for f in frozen_files()}
    libs = {}
    for p in ("numpy", "pandas", "pyarrow", "scipy", "statsmodels", "scikit-learn", "hijridate", "pydantic", "openpyxl"):
        try:
            libs[p] = version(p)
        except Exception:
            libs[p] = None
    res = dict(label=config.SYNTHETIC_LABEL, commit=_git("rev-parse", "HEAD"), parts="G,E,M (X: none)", python=platform.python_version(),
               libraries=libs, files=files, recorded=time.strftime("%Y-%m-%d %H:%M:%S"), **extra)
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(res["commit"], len(files), "files", libs)


def compare_tables(a, b, name_a: str, name_b: str) -> dict:
    """Every parquet table of two dataset folders, frame by frame, with each folder's own name replaced in text columns."""
    from pathlib import Path
    a, b = Path(a), Path(b)
    ta = {str(p.relative_to(a).with_suffix("")).replace("\\", "/"): p for p in a.rglob("*.parquet")}
    tb = {str(p.relative_to(b).with_suffix("")).replace("\\", "/"): p for p in b.rglob("*.parquet")}

    def norm(p, name):
        d = pd.read_parquet(p)
        for c in d.columns:
            if d[c].dtype == object or pd.api.types.is_string_dtype(d[c]):
                d[c] = d[c].astype(object).map(lambda v: v.replace(name, "<NAME>") if isinstance(v, str) else v)
        return d

    differ = []
    for k in sorted(set(ta) & set(tb)):
        try:
            pd.testing.assert_frame_equal(norm(ta[k], name_a), norm(tb[k], name_b), check_exact=True)
        except AssertionError:
            differ.append(k)
    return dict(tables=len(set(ta) & set(tb)), differ=differ, only_in_one=sorted(set(ta) ^ set(tb)))


def main_idcheck(args) -> None:
    """Generator identity check: val1 regenerated under a new name with the frozen v3.1 settings, compared table by table."""
    import subprocess
    json.loads(FREEZE.read_text(encoding="utf-8"))                      # only after the freeze
    src, new = "team_v41_central_val1", args.idname
    root = config.ROOT / "data" / "processed" / "synthetic"
    cfg = json.loads((root / src / "meta" / "v3_config.json").read_text(encoding="utf-8"))
    regenerated = not (root / new).exists()
    if regenerated:
        subprocess.run([sys.executable, "-m", "washeej.sim.team_generator_v3", new, "--seed", str(cfg["seed"])], cwd=config.ROOT, check=True)
    res = dict(label=config.SYNTHETIC_LABEL, source=src, regenerated=new, **compare_tables(root / src, root / new, src, new))
    meta = {}
    for p in sorted((root / src / "meta").glob("*.json")):
        x = json.loads(p.read_text(encoding="utf-8").replace(src, "<NAME>"))
        y = json.loads((root / new / "meta" / p.name).read_text(encoding="utf-8").replace(new, "<NAME>"))
        meta[p.name] = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k)) if isinstance(x, dict) else (x != y)
    res["meta_fields_that_differ"] = meta
    res["identical"] = not res["differ"] and not res["only_in_one"]
    res["regenerated_now"] = regenerated
    (OUT / ("s4_idcheck.json" if new == "team_v41_central_val1_idcheck" else f"s4_idcheck_{new}.json")).write_text(
        json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def judge_s4(off: pd.DataFrame, on: pd.DataFrame, on_alerts: pd.DataFrame | None = None) -> dict:
    """Guardrails 1 to 8 (Phase 8 judge, its parts A to C dropped), plus 9 and 10, on both units."""
    from washeej.team.concern import ROLL_UP
    base = P8.judge(off, on, on_alerts)
    key = ["unit", "customer_id"]
    m = off.merge(on[key + ["alert_id", "primary", "concern"]], on=key, suffixes=("", "_on"), validate="1:1")
    non_det = lambda p: p.map(lambda x: ROLL_UP.get(x) in ("seasonal", "contraction", "none"))
    rails, broken = dict(base["guardrails"]), list(base["broken_guardrails"])
    for unit in ("first", "after"):
        d = m[(m.unit == unit) & (m.role == "decline")]
        if not len(d):
            continue
        for label, a, b, floor, ceiling in (
                ("9 decliners with a non-deterioration primary", non_det(d.primary), non_det(d.primary_on), None, 0.02),
                ("10 decliners at the two highest levels", d.concern.isin(TOP2), d.concern_on.isin(TOP2), -0.02, None)):
            a, b = a.to_numpy(float), b.to_numpy(float)
            r = dict(cases=int(len(d)), off=float(a.mean()), on=float(b.mean()), change=float((b - a).mean()))
            rails[f"{unit}: {label}"] = r
            if (floor is not None and r["change"] < floor - P8.EPS) or (ceiling is not None and r["change"] > ceiling + P8.EPS):
                broken.append(f"{unit}: {label} changed by {100 * r['change']:+.2f} points")
    return dict(guardrails=rails, broken_guardrails=broken)


def main_s4cases(args) -> None:
    """Case table with the Stage 4 switch as given (validation: frozen code only)."""
    if args.split == "val" and args.switch != "off":
        _frozen_guard(args.switch)
    if args.split == "heldout":
        heldout_output_guard(cases_path(args.split, args.switch))
    set_s4_switch(args.switch)
    names = NAMES[args.split]
    parts = [A.rows_for(n) for n in names]
    cases = pd.concat([E.prefix(p, n) for n, p in zip(names, parts)], ignore_index=True)
    cases.to_parquet(cases_path(args.split, args.switch))
    print(args.split, args.switch, "alerts", len(cases))


def main_judge(args) -> None:
    frozen = _frozen_guard(args.switch, args.split) if args.split in ("val", "heldout") else None
    names = NAMES[args.split]
    off, on = (pd.read_parquet(cases_path(args.split, s)) for s in ("off", args.switch))
    res = dict(label=config.SYNTHETIC_LABEL, split=args.split, switch=args.switch, frozen_commit=frozen,
               moves=verdict_moves(off, on),
               **judge_s4(P8.units(off, names), P8.units(on, names), on))
    (OUT / f"s4_judge_{args.split}_{args.switch}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def main_eident(args) -> None:
    """Part E, "identical when nothing is flagged": E on against off on every alert of each dataset."""
    from washeej.diagnose import diagnose
    from washeej.evidence_types import types_for
    from washeej.gate import apply_gate
    from washeej.i18n import tr
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    if args.tag == "heldout":
        heldout_output_guard(OUT / f"s4_eident_{args.tag}.json")
    res = dict(label=config.SYNTHETIC_LABEL, datasets={})
    for name in args.datasets.split(","):
        ctx = TeamContext.load(name)
        n = dict(alerts=0, flagged=0, unflagged_report_differs=[], verdict_or_concern_differs=[])
        for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
            out = {}
            for sw in ("off", "E"):
                set_s4_switch(sw)
                dx = diagnose(a, run_all(ctx, a))
                g = apply_gate(template_report(a, dx), dx, a)
                fr = g.final_report
                ar = [tr(x) for x in [fr.headline, fr.next_investigation, *fr.missing_evidence, *[s.text for s in fr.statements]]]
                out[sw] = (dx, fr.model_dump(mode="json"), ar, assess(a, dx, fr).concern)
            set_s4_switch("off")
            (d0, r0, a0, c0), (d1, r1, a1, c1) = out["off"], out["E"]
            n["alerts"] += 1
            flagged = bool({"unreliable", "unavailable: tool error"} & set(types_for(d1.evidence)))
            n["flagged"] += flagged
            if d0.verdict != d1.verdict or c0 != c1:
                n["verdict_or_concern_differs"].append(a.alert_id)
            if not flagged and (r0 != r1 or a0 != a1):
                n["unflagged_report_differs"].append(a.alert_id)
        n["passes"] = not n["unflagged_report_differs"] and not n["verdict_or_concern_differs"]
        res["datasets"][name] = n
        print(name, json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in n.items()}), flush=True)
    (OUT / f"s4_eident_{args.tag}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


# ===================================================================================== step 6: held-out (amendment 15 Dec)
def main_hgen(args) -> None:
    """Generate the held-out datasets, only after the held-out freeze record; an existing dataset is never regenerated."""
    import subprocess
    json.loads(FREEZE_HO.read_text(encoding="utf-8"))
    for name, seed in zip(NAMES["heldout"], HELD_OUT_SEEDS):
        if not (config.SYNTH / name).exists():
            subprocess.run([sys.executable, "-m", "washeej.sim.team_generator_v3", name, "--seed", str(seed)], cwd=config.ROOT, check=True)
            print("generated", name, seed, flush=True)


def main_hfinger(args) -> None:
    """Held-out data fingerprint, once: SHA-256 of every file, and each v3 config against val2's (only name and seed may
    differ)."""
    path = OUT / "s4_heldout_data.json"
    assert not path.exists(), "recorded once"
    ref = json.loads((config.SYNTH / "team_v41_central_val2" / "meta" / "v3_config.json").read_text(encoding="utf-8"))
    res = dict(label=config.SYNTHETIC_LABEL, datasets={})
    for name, seed in zip(NAMES["heldout"], HELD_OUT_SEEDS):
        d = config.SYNTH / name
        cfg = json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        differ = sorted(k for k in set(cfg) | set(ref) if cfg.get(k) != ref.get(k))
        assert cfg.get("seed") == seed, (name, cfg.get("seed"))
        files = {str(f.relative_to(d)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in sorted(d.rglob("*")) if f.is_file()}
        res["datasets"][name] = dict(seed=seed, config_fields_differ_from_val2=differ, files=files)
        print(name, seed, "config differs from val2 in:", differ, len(files), "files", flush=True)
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")


def main_baselines(args) -> None:
    """Rule 7, report only (Stage 4 does not change detection): detection-only results of each single monthly baseline on
    the given datasets. lag12 (same months last year) is the monthly path's counterpart of lag-52; level6 (own recent level,
    no calendar) is its calendar-blind baseline (the monthly path has no Gregorian-only regression). Hidden roles are
    joined after detection."""
    from washeej.context import PRIMARY, SECONDARY
    from washeej.detect import breach_table
    from washeej.team.context import LAG, TeamContext
    from washeej.team.monthly import CORE_MEASURES, MONTHLY_DETECT
    out = OUT / f"s4_baselines_{args.tag}.json"
    if args.tag == "heldout":
        heldout_output_guard(out)
    res = dict(label=config.SYNTHETIC_LABEL, note="detection only; unchanged by every Stage 4 switch", datasets={})
    for name in args.datasets.split(","):
        ctx = TeamContext.load(name)
        truth = E._public(name)[0]
        r = {}
        for key, nm in ((LAG, "lag12 (same months last year)"), (SECONDARY, "level6 (own recent level, no calendar)"),
                        (PRIMARY, "level6_sector (WASHEEJ primary)")):
            p = ctx.preds[key]
            bt = breach_table(p[p.measure.isin(CORE_MEASURES)], MONTHLY_DETECT)
            fires = bt[bt.fire].groupby("customer_id").week_start.min()
            x = truth.assign(first=truth.customer_id.map(fires))
            row = {}
            for role in ("decline", "distress"):
                g = x[x.role == role]
                row[role] = dict(customers=int(len(g)), by_onset=int((g["first"] <= g.onset_at).sum()),
                                 by_onset_3m=int((g["first"] <= g.onset_at + pd.DateOffset(months=3)).sum()))
            h = x[x.role == "healthy"]
            row["healthy"] = dict(customers=int(len(h)), with_a_fire=int(h["first"].notna().sum()))
            r[nm] = row
        res["datasets"][name] = r
        print(name, json.dumps(r), flush=True)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")


# ===================================================================================== step 7: local model on held-out
# Amendment 15 Dec 2026 (user: "Yes, amend and run"): the step 1 sample command read dev1 only. Step 7 runs the same
# sample (100 alerts, seed 20261214, switches off, English and Arabic) on the first held-out dataset, replays every draft
# through the start gate and the gate with G and GE (T2), and reports Parts T and AR (D4: reported, no pass rule).
FREEZE_S7 = OUT / "s4_freeze_step7.json"
STEP7_N = 100                                              # as step 1: 200 drafts took 5,440 s, under the 3-hour cap


def step7_guard(out=None) -> dict:
    """Step 7 runs on the code recorded in FREEZE_S7 with a clean tree; an output named here is written once."""
    s7 = json.loads(FREEZE_S7.read_text(encoding="utf-8"))
    assert not _git("diff", "--name-only", s7["commit"], "HEAD", "--", "washeej", "eval"), "code changed since the step 7 freeze"
    assert not _git("status", "--porcelain", "--", "washeej", "eval"), "uncommitted changes under washeej/ or eval/"
    assert out is None or not out.exists(), f"{out.name} exists: held-out is scored once"
    return s7


def main_freeze7(args) -> None:
    assert not _git("status", "--porcelain", "--", "washeej", "eval", "tests"), "commit everything before the freeze"
    assert not FREEZE_S7.exists(), "the freeze is recorded once"
    ho = json.loads(FREEZE_HO.read_text(encoding="utf-8"))["commit"]
    val = json.loads(FREEZE.read_text(encoding="utf-8"))["commit"]
    assert not _git("diff", "--name-only", val, "HEAD", "--", "washeej"), "washeej/ changed since the validation freeze"
    assert not (OUT / "s4_sample_drafts_heldout.jsonl").exists(), "no step 7 draft may exist at the freeze"
    commit = _git("rev-parse", "HEAD").strip()
    files = {f: hashlib.sha256((config.ROOT / f).read_bytes()).hexdigest() for f in frozen_files()}
    res = dict(label=config.SYNTHETIC_LABEL, commit=commit, heldout_freeze=ho, validation_freeze=val,
               eval_changed_since_heldout_freeze=_git("diff", "--name-only", ho, "HEAD", "--", "eval").split(),
               amendment="user, 15 Dec 2026: \"Yes, amend and run\"", dataset=NAMES["heldout"][0], sample_n=STEP7_N,
               sample_seed=SAMPLE_SEED, switches_while_drafting="off", replay_switches=["G", "GE"], files=files)
    FREEZE_S7.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(commit, len(files), "files")


def expected_tools(evidence, verdict: str, choosable) -> dict:
    """Part T (section 4), defined in eval/: tools the model may choose whose items are available and not neutral, and
    the strongest tool for and against the verdict (none for inconclusive)."""
    ok = [e for e in evidence if e.tool in set(choosable) and e.available]
    exp = sorted({e.tool for e in ok if e.direction != "neutral"})

    def strongest(direction):
        c = [e for e in ok if e.hypothesis == verdict and e.direction == direction]
        return max(c, key=lambda e: e.strength).tool if c else None
    return dict(expected=exp, strongest_for=strongest("for"), strongest_against=strongest("against"))


def part_t(rows) -> dict:
    out = {}
    for lang in ("en", "ar"):
        rs = [r for r in rows if r["language"] == lang]
        hit = sum(len(set(r["tools_called"]) & set(r["expected"]["expected"])) for r in rs)
        tot = sum(len(r["expected"]["expected"]) for r in rs)
        sf = [r for r in rs if r["expected"]["strongest_for"]]
        sa = [r for r in rs if r["expected"]["strongest_against"]]
        out[lang] = dict(drafts=len(rs), expected_tool_recall_pooled=hit / tot if tot else None,
                         strongest_for_called=[sum(r["expected"]["strongest_for"] in r["tools_called"] for r in sf), len(sf)],
                         strongest_against_called=[sum(r["expected"]["strongest_against"] in r["tools_called"] for r in sa), len(sa)],
                         invalid_tool_calls=sum(len(r["invalid_tool_calls"]) for r in rs),
                         fallback=sum(bool(r["tool_selection_fallback"]) for r in rs),
                         gate_passed=sum(bool(r["gate_passed"]) for r in rs))
    return out


def ar_local(replay_rows) -> dict:
    """Part AR, local model (reported): per language, drafts whose final attempt hits each Part G check."""
    out = {}
    for lang in ("en", "ar"):
        rs = [r for r in replay_rows if r["language"] == lang and r["last"]]
        out[lang] = dict(drafts=len(rs), **{g: sum(g in r["rules"] for r in rs) for g in G_RULES}, any=sum(bool(r["rules"]) for r in rs))
    return out


def reading_sample(rows, k: int = 12) -> list[dict]:
    ar = sorted((r for r in rows if r["language"] == "ar"), key=lambda r: r["case"])
    idx = np.random.default_rng(SAMPLE_SEED).choice(len(ar), size=min(k, len(ar)), replace=False)
    return [ar[i] for i in sorted(idx)]


def shown_report(row: dict, parse) -> dict:
    """What the reader sees: a passed draft's final report; for a draft the gate blocked twice, the model's last output
    (the run's final report is then the gate's withheld stub, not the model's text), with the gate's failures."""
    if row["gate_passed"]:
        return dict(source="final report (passed the gate)", **{k: row["final_report"][k] for k in ("headline", "statements", "next_investigation")})
    try:
        r = parse(row["raw_outputs"][-1])
        return dict(source="model's last output (blocked by the gate)", headline=r["headline"], statements=r["statements"],
                    next_investigation=r["next_investigation"], gate_failures=row["gate_failures"])
    except (json.JSONDecodeError, KeyError, ValueError, TypeError):
        return dict(source="model's last output, not a valid report (raw text)", headline=row["raw_outputs"][-1][:2000],
                    statements=[], next_investigation="", gate_failures=row["gate_failures"])


def main_step7(args) -> None:
    """Parts T and AR on the held-out drafts and G's T2 from the replays (written once)."""
    from washeej.agent import TOOL_DESCRIPTIONS, _parse_report
    from washeej.diagnose import diagnose
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    out = OUT / "s4_step7_heldout.json"
    s7 = step7_guard(out)
    switch_off()
    rows = [json.loads(x) for x in (OUT / "s4_sample_drafts_heldout.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 2 * s7["sample_n"], f"{len(rows)} drafts, expected {2 * s7['sample_n']}"
    ctx = TeamContext.load(s7["dataset"])
    by_id, choosable = {a.alert_id: a for a in ctx.alerts}, list(getattr(ctx, "tool_descriptions", None) or TOOL_DESCRIPTIONS)
    exp, dxs = {}, {}
    for r in rows:
        if r["case"] not in exp:
            a = by_id[r["case"]]
            ev = run_all(ctx, a)
            dxs[r["case"]] = diagnose(a, ev)
            exp[r["case"]] = expected_tools(ev, dxs[r["case"]].verdict.value, choosable)
        r["expected"] = exp[r["case"]]
    res = dict(label=config.SYNTHETIC_LABEL, step7_freeze=s7["commit"], dataset=s7["dataset"], cases=s7["sample_n"],
               verdicts=pd.Series([r["verdict"] for r in rows if r["language"] == "en"]).value_counts().to_dict(),
               part_t=part_t(rows), seconds_median={l: float(np.median([r["seconds"] for r in rows if r["language"] == l])) for l in ("en", "ar")})
    for sw in s7["replay_switches"]:
        rp = [json.loads(x) for x in (OUT / f"s4_replay_heldout_{sw}_rows.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        summ = json.loads((OUT / f"s4_replay_heldout_{sw}.json").read_text(encoding="utf-8"))
        res[f"replay_{sw}"] = dict(outputs=summ["outputs"], start_gate_reproduces_recorded=summ["start_gate_reproduces_recorded"],
                                   t2_loosened=summ["t2_loosened"], blocked_old=summ["blocked_old"], blocked_new=summ["blocked_new"],
                                   final_drafts_passing_new_gate={l: sum(r["last"] and not r["new"] for r in rp if r["language"] == l) for l in ("en", "ar")},
                                   ar_local=ar_local(rp))
    res["g_t2_holds"] = all(not res[f"replay_{sw}"]["t2_loosened"] for sw in s7["replay_switches"])
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    en = {r["case"]: r for r in rows if r["language"] == "en"}
    md = [f"# Stage 4 step 7: twelve Arabic drafts to read ({config.SYNTHETIC_LABEL})", "",
          f"Dataset `{s7['dataset']}`, qwen3:8b, switches off while drafting; chosen by seed {SAMPLE_SEED}. Gate = the gate the run used.", ""]
    def parser(case, lang):
        a = by_id[case]
        return lambda raw: _parse_report(raw, a, dxs[case], lang).model_dump(mode="json")
    for r in reading_sample(rows):
        e0 = en[r["case"]]
        f, e = shown_report(r, parser(r["case"], "ar")), shown_report(e0, parser(r["case"], "en"))
        md += [f"## {r['case']} ({r['verdict']})", "", f"**Arabic** ({f['source']})", "", f["headline"], "",
               *[f"- {s['text']} `{','.join(s['evidence_ids'])}`" for s in f["statements"]], "", f["next_investigation"], "",
               *([f"Gate failures: {'; '.join(f['gate_failures'])}", ""] if f.get("gate_failures") else []),
               f"**English draft of the same case** ({e['source']})", "", e["headline"], "",
               *[f"- {s['text']} `{','.join(s['evidence_ids'])}`" for s in e["statements"]], ""]
    (OUT / "s4_step7_ar_reading.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = dict(fingerprint=main_fingerprint, adversarial=main_adversarial, cases=main_cases, count=main_count, sample=main_sample,
                replay=main_replay, templates=main_templates, types=main_types, mfull=main_mfull, freeze=main_freeze,
                idcheck=main_idcheck, s4cases=main_s4cases, judge=main_judge, eident=main_eident, hgen=main_hgen, hfinger=main_hfinger,
                baselines=main_baselines, freeze7=main_freeze7, step7=main_step7)
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=cmds)
    ap.add_argument("--split", choices=NAMES, default="dev")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--tag", default="timing")
    ap.add_argument("--datasets", default="team_v1")
    ap.add_argument("--switch", choices=S4_SWITCHES, default="off")
    ap.add_argument("--idname", default="team_v41_central_val1_idcheck")
    ns = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cmds[ns.cmd](ns)

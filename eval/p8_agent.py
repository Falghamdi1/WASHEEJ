"""Program Phase 8a harness: the investigation of a case with the switch off and on. SYNTHETIC DATA ONLY.

  python -m eval.p8_agent fingerprint                         # T2 reference; run once, before any change under washeej/
  python -m eval.p8_agent cases --split dev [--switch off]    # product code on public data only
  python -m eval.p8_agent count                               # step 1: dev case counts, starting values, held-out seed number
  python -m eval.p8_agent judge --split dev --switch A        # pass rules and guardrails; hidden labels joined here, after

Pre-registration: deliverables/data_intelligence/25_Phase8_Protocol.md. Only development and validation can be named; the
held-out command is added after the freeze.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from eval import agent_eval_posthoc as PH
from eval import agent_eval_v3 as A
from eval import early_eval as E
from washeej import config

NAMES = {split: tuple(f"team_v41_central_{split}{i}" for i in (1, 2, 3)) for split in ("dev", "val")}
OUT = config.RESULTS / "data_intelligence"
SWITCHES = ("off", "A", "B", "C", "AB", "AC", "BC", "ABC", "D")          # D: Phase 8b missing sources
FINGERPRINTED = ("team_v1", "team_v41_central_val1", "dev")          # monthly team data, v3.1 validation, weekly ledger
FINGERPRINTS = config.ROOT / "tests" / "fixtures" / "p8_off_fingerprints.json"          # 29 Nov, never rewritten
FINGERPRINTS_POST_P5 = config.ROOT / "tests" / "fixtures" / "p8_off_fingerprints_post_p5.json"   # 5 Dec, after rule 8
THREE = ("T_renewal", "T_restructure", "T_treasury")
SEED, N_BOOT, MIN_CASES, EPS = 20261129, 2000, 20, 1e-9


# ===================================================================================== T2 fingerprint
def fingerprint(name: str) -> dict:
    """Every alert's diagnosis (verdict, scope, evidence), gated template report and, for team data, concern."""
    from washeej.context import DataContext
    from washeej.diagnose import diagnose
    from washeej.gate import apply_gate
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    team = name.startswith("team_")
    ctx = (TeamContext if team else DataContext).load(name)
    h = hashlib.sha256()
    for a in sorted(ctx.alerts, key=lambda a: a.alert_id):
        dx = diagnose(a, run_all(ctx, a))
        g = apply_gate(template_report(a, dx), dx, a)
        row = dict(diagnosis=dx.model_dump(mode="json"), report=g.final_report.model_dump(mode="json"), passed=g.passed,
                   concern=assess(a, dx, g.final_report).concern if team else None)
        h.update(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
    return dict(alerts=len(ctx.alerts), sha256=h.hexdigest())


def reference(name: str) -> dict:
    """The switch-off reference for a dataset: the 5 Dec post-P5 entry where one was recorded, else the 29 Nov one."""
    newer = json.loads(FINGERPRINTS_POST_P5.read_text(encoding="utf-8")) if FINGERPRINTS_POST_P5.exists() else {}
    return newer.get(name) or json.loads(FINGERPRINTS.read_text(encoding="utf-8"))[name]


def main_fingerprint(args) -> None:
    assert not FINGERPRINTS.exists(), f"{FINGERPRINTS} exists: the reference is recorded once, before any change"
    assert os.environ.get("WASHEEJ_AGENT_P8") is None
    FINGERPRINTS.parent.mkdir(parents=True, exist_ok=True)
    res = {n: fingerprint(n) for n in FINGERPRINTED}
    FINGERPRINTS.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


# ===================================================================================== cases (public data only)
def cases_path(split: str, switch: str):
    return OUT / f"p8_cases_{split}_{switch}.parquet"


def val_guard(switch: str, frozen: str | None, head: str, dirty: bool, out=OUT) -> None:
    """Validation is one go / no-go: frozen committed code, one judgement per switch, the same commit for all of them."""
    assert frozen and head.startswith(frozen) and len(frozen) >= 7, "validation needs --frozen-commit equal to the checked-out commit"
    assert not dirty, "validation needs no uncommitted change under washeej/ or eval/"
    done = {p.stem.removeprefix("p8_judge_val_"): json.loads(p.read_text(encoding="utf-8")) for p in out.glob("p8_judge_val_*.json")}
    assert switch not in done, f"switch {switch} has already been judged on validation"
    assert all(r["frozen_commit"] == head for r in done.values()), "validation was already judged with other code"


def guard_if_val(args) -> str | None:
    if args.split != "val" or args.switch == "off":
        return None
    git = lambda *a: subprocess.run(["git", *a], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()
    head = git("rev-parse", "HEAD")
    val_guard(args.switch, args.frozen_commit, head, bool(git("status", "--porcelain", "--", "washeej", "eval")))
    return head


def main_cases(args) -> None:
    guard_if_val(args)
    names = NAMES[args.split]
    if args.switch == "off":
        os.environ.pop("WASHEEJ_AGENT_P8", None)
    else:
        os.environ["WASHEEJ_AGENT_P8"] = args.switch          # inherited by the worker processes
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        parts = list(ex.map(A.rows_for, names))
    cases = pd.concat([E.prefix(p, n) for n, p in zip(names, parts)], ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cases.to_parquet(cases_path(args.split, args.switch))
    print(args.split, args.switch, "alerts", len(cases))


# ===================================================================================== units (hidden truth joined here)
def load_truth(names) -> pd.DataFrame:
    cols = ["customer_id", "scenario_id", "role", "onset_at", "scenario_secondary"]
    return pd.concat([E.prefix(E._public(n)[0][cols], n) for n in names], ignore_index=True)


def after_unit(cases: pd.DataFrame, truth: pd.DataFrame, starts: pd.DataFrame) -> pd.DataFrame:
    """First alert from the onset month (decline, distress) or the pattern's start month (patterned healthy) to 5 months later."""
    j = cases.merge(truth, on="customer_id").merge(starts, on="customer_id").sort_values(["customer_id", "month", "tier", "alert_id"])
    patterned = (j.role == "healthy") & j.scenario_id.str.startswith("T_") & (j.scenario_id != "T_season")
    start = j.t0_month.where(patterned, j.onset_at.where(j.role.isin(["decline", "distress"])))
    rel = (j.month.dt.year - start.dt.year) * 12 + j.month.dt.month - start.dt.month
    return j[rel.between(0, PH.AFTER_MONTHS)].groupby("customer_id", sort=False).head(1).drop(columns="t0_month").reset_index(drop=True)


def check_starts(truth: pd.DataFrame, starts: pd.DataFrame, gaps: pd.DataFrame) -> int:
    """The re-derived start months are only trusted if, for every feed-gap customer, it is the first missing month."""
    feed = truth[(truth.role == "healthy") & (truth.scenario_secondary == "T_feed")].customer_id
    first_gap, t0 = gaps.groupby("customer_id").month.min(), starts.set_index("customer_id").t0_month
    wrong = [c for c in feed if first_gap.get(c) != t0[c]]
    assert len(feed) and not wrong, f"pattern start does not match the first missing month: {len(wrong)} of {len(feed)} feed-gap customers"
    return int(len(feed))


def units(cases: pd.DataFrame, names) -> pd.DataFrame:
    truth, (starts, gaps) = load_truth(names), PH.pattern_starts(names)
    check_starts(truth, starts, gaps)
    first = A.one_case_per_customer(cases, truth).assign(unit="first")
    after = after_unit(cases, truth, starts).assign(unit="after")
    return pd.concat([first, after], ignore_index=True)


def published_figures(cases: pd.DataFrame, names) -> dict:
    """The doc 12 section 6.7 figures: (cases, deterioration) per pattern; distress at or after onset (cases, contraction)."""
    u = units(cases, names)
    after = u[(u.unit == "after") & (u.role == "healthy")]
    out = {s: (int(len(g)), int((g.verdict == "deterioration").sum())) for s, g in after.groupby("scenario_id")}
    d = u[(u.unit == "first") & (u.role == "distress")]
    d = d[(d.month.dt.year - d.onset_at.dt.year) * 12 + d.month.dt.month - d.onset_at.dt.month >= 0]
    out["distress_at_or_after_onset"] = (int(len(d)), int((d.verdict == "contraction").sum()))
    return out


# ===================================================================================== sizing and pass rules (fixed before development)
def seeds_needed(dev_counts: dict) -> int:
    """Fewest held-out seeds (6 to 12) giving every part at least 30 expected cases; dev_counts is the total over 3 datasets."""
    return next((n for n in range(6, 13) if all(c * n >= 30 * 3 for c in dev_counts.values())), 12)


def part_masks(u: pd.DataFrame) -> dict:
    return dict(A=(u.role == "healthy") & u.scenario_id.isin(THREE), B=u.role == "distress",
                C=(u.role == "decline") & u.scenario_id.isin(A.SINGLE))


def part_indicator(part: str, verdict: pd.Series, scope: pd.Series) -> pd.Series:
    if part == "A":
        return verdict == "deterioration"
    if part == "B":
        return verdict == "contraction"
    return (verdict == "deterioration") & (scope == "single_product")


def judge(off: pd.DataFrame, on: pd.DataFrame, on_alerts: pd.DataFrame | None = None) -> dict:
    """`off` and `on`: one row per (unit, customer), same customers and same alerts. Section 5 of the protocol."""
    key = ["unit", "customer_id"]
    m = off.merge(on[key + ["alert_id", "verdict", "scope", "concern"]], on=key, suffixes=("", "_on"), validate="1:1")
    assert len(m) == len(off) == len(on), "switch off and on must cover the same cases"
    assert (m.alert_id == m.alert_id_on).all(), "switch off and on must be paired on the same alert"
    rng = np.random.default_rng(SEED)
    det = lambda d, s: d["verdict" + s] == "deterioration"
    con = lambda d, s: d["verdict" + s] == "contraction"
    rm = lambda d, s: d["concern" + s].isin(A.RM)

    def change(mask, ind, interval=False) -> dict | None:
        d = m[mask]
        if not len(d):
            return None
        a, b = ind(d, "").to_numpy(float), ind(d, "_on").to_numpy(float)
        res = dict(cases=int(len(d)), off=float(a.mean()), on=float(b.mean()), change=float((b - a).mean()))
        if interval:
            boot = (b - a)[rng.integers(0, len(d), (N_BOOT, len(d)))].mean(axis=1)
            res["ci95"] = [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]
        return res

    after = m.unit == "after"
    parts = {}
    for part, mask in part_masks(m).items():
        ind = lambda d, s, p=part: part_indicator(p, d["verdict" + s], d["scope" + s])
        r = change(after & mask, ind, interval=True) or dict(cases=0)
        r["judged"] = r["cases"] >= MIN_CASES
        ok = False
        if r["judged"] and part == "A":
            each = [change(after & mask & (m.scenario_id == s), ind) for s in THREE]
            ok = r["change"] <= -0.10 + EPS and r["ci95"][1] < 0 and all(x is None or x["change"] <= EPS for x in each)
        elif r["judged"]:
            ok = r["change"] >= 0.15 - EPS and r["ci95"][0] > 0
            if part == "C":
                wide = change(after & (m.role == "decline") & ~m.scenario_id.isin(A.SINGLE),
                              lambda d, s: det(d, s) & (d["scope" + s] != "single_product"))
                ok = ok and (wide is None or wide["change"] >= -0.05 - EPS)
        r["passes"] = bool(ok)
        parts[part] = r

    broken, rails = [], {}
    for unit in ("first", "after"):
        U = m.unit == unit
        decline, healthy = U & (m.role == "decline"), U & m.role.isin(["healthy", "recovery"])
        checks = [("1 decliners deterioration", decline, det, -0.02, None),
                  ("2 decliners reaching an RM", decline, rm, -0.02, None),
                  *[(f"3 look-alike {s} deterioration", decline & (m.scenario_id == s), det, -0.05, None) for s in ("P03", "P04", "P05")],
                  ("3 look-alike P12 deterioration or contraction", U & (m.scenario_id == "P12"), lambda d, s: det(d, s) | con(d, s), -0.05, None),
                  ("4 other healthy and recovery deterioration", healthy & ~m.scenario_id.isin(THREE), det, None, 0.02),
                  ("5 healthy and recovery reaching an RM", healthy, rm, None, 0.005),
                  ("6 healthy contraction without that pattern",
                   U & (m.role == "healthy") & (m.scenario_id != "T_contraction") & (m.scenario_secondary != "T_contraction"), con, None, 0.005),
                  ("7 distress deterioration", U & (m.role == "distress"), det, None, 0.0)]
        for label, mask, ind, floor, ceiling in checks:
            r = change(mask, ind)
            if r is None:
                continue
            rails[f"{unit}: {label}"] = r
            if (floor is not None and r["change"] < floor - EPS) or (ceiling is not None and r["change"] > ceiling + EPS):
                broken.append(f"{unit}: {label} changed by {100 * r['change']:+.2f} points")
    every = on if on_alerts is None else on_alerts
    if not every.gate_passed.all() or every.forbidden.sum():
        broken.append(f"8: {int((~every.gate_passed).sum())} gate failures, {int(every.forbidden.sum())} forbidden claims")
    return dict(parts=parts, guardrails=rails, broken_guardrails=broken)


def main_count(args) -> None:
    names = NAMES["dev"]
    u = units(pd.read_parquet(cases_path("dev", "off")), names)
    after = u[u.unit == "after"]
    counts, start_values = {}, {}
    for part, mask in part_masks(after).items():
        g = after[mask]
        counts[part] = int(len(g))
        start_values[part] = dict(cases=int(len(g)), indicator=int(part_indicator(part, g.verdict, g.scope).sum()),
                                  verdicts=g.verdict.value_counts().to_dict(),
                                  by_scenario={s: [int(part_indicator(part, x.verdict, x.scope).sum()), int(len(x))] for s, x in g.groupby("scenario_id")})
    res = dict(label=config.SYNTHETIC_LABEL, datasets=list(names), dev_cases=counts, starting_values=start_values,
               held_out_seeds=seeds_needed(counts))
    res["held_out_seed_list"] = list(range(72014, 72014 + res["held_out_seeds"]))
    res["expected_held_out_cases"] = {p: round(c / 3 * res["held_out_seeds"], 1) for p, c in counts.items()}
    (OUT / "p8_step1.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def main_judge(args) -> None:
    frozen = guard_if_val(args)
    names = NAMES[args.split]
    off, on = (pd.read_parquet(cases_path(args.split, s)) for s in ("off", args.switch))
    res = dict(label=config.SYNTHETIC_LABEL, split=args.split, switch=args.switch, frozen_commit=frozen, **judge(units(off, names), units(on, names), on))
    (OUT / f"p8_judge_{args.split}_{args.switch}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = dict(fingerprint=main_fingerprint, cases=main_cases, count=main_count, judge=main_judge)
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=cmds)
    ap.add_argument("--split", choices=NAMES, default="dev")
    ap.add_argument("--switch", choices=SWITCHES, default="off")
    ap.add_argument("--frozen-commit")                      # required for validation with a part switched on
    ap.add_argument("--workers", type=int, default=1)       # each worker holds a whole dataset in memory
    ns = ap.parse_args()
    cmds[ns.cmd](ns)

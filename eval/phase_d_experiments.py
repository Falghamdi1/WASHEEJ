"""Phase D experiments: candidate changes to the concern layer, tested ONE AT A TIME on development data. SYNTHETIC DATA.

  python -m eval.phase_d_experiments run --tag dev1

Each variant re-assesses the same cached investigations with a different rule for which signal families count
towards breadth (and nothing else). Production code is not touched here. Data used:
  tune        team_v2_dev, team_v2_dev_high
  regression  team_bench_s1001 .. s1003  (v1 generator, calm data: a fix must not lose more than 2 points of recall there)
Datasets named team_v2_h* (holdout) are refused.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np
import pandas as pd

from eval import benchmark as B
from eval import benchmark_v2 as B2
from washeej import config
from washeej.agent import investigate
from washeej.team import concern as C
from washeej.team.context import TeamContext

TUNE = ["team_v2_dev", "team_v2_dev_high"]
REGRESSION = ["team_bench_s1001", "team_bench_s1002", "team_bench_s1003"]
OUT = config.RESULTS / "phase_d"
V1_DECLINE = [f"S0{i}" for i in range(1, 9)]
V1_NON = ["S10", "S11", "S12", "S13"]


def _refuse(names):
    bad = [n for n in names if n.startswith(("team_v2_h", "team_gen_holdout"))]
    if bad:
        raise SystemExit(f"holdout datasets may not be used in Phase D experiments: {bad}")


# ------------------------------------------------------------------------------------------------ variants
def family_items(dx) -> dict[str, list]:
    out: dict[str, list] = {}
    for e in dx.evidence:
        if e.available and e.direction == "for" and e.hypothesis == "deterioration":
            f = C._family(e)
            if f:
                out.setdefault(f, []).append(e)
    return out


def make_breadth(drop=(), min_strength=0.0, half=()):
    """Breadth = number of families whose strongest 'for deterioration' item is at least `min_strength`; families in
    `drop` never count; families in `half` count 0.5."""
    def breadth(dx) -> float:
        n = 0.0
        for f, items in family_items(dx).items():
            if f in drop or max(e.strength for e in items) < min_strength:
                continue
            n += 0.5 if f in half else 1.0
        return n
    return breadth


VARIANTS = {
    "V0 current rules": make_breadth(),
    "D2 money-in family does not count": make_breadth(drop=("money_in",)),
    "D3a family needs strength >= 0.2": make_breadth(min_strength=0.2),
    "D3b family needs strength >= 0.3": make_breadth(min_strength=0.3),
    "D3c engagement and service count half": make_breadth(half=("engagement", "service")),
    "D2+D3c": make_breadth(drop=("money_in",), half=("engagement", "service")),
    "D2+D3b": make_breadth(drop=("money_in",), min_strength=0.3),
}


def assess_level(alert, dx, breadth_fn) -> str:
    """Same decision logic as washeej.team.concern.assess, with a replaceable breadth. Level only (no questions)."""
    ex = C._score_all(dx.evidence)
    by = {e.name: e for e in ex}
    breadth = breadth_fn(dx)
    v, tier, conf = dx.verdict.value, alert.tier, dx.confidence
    move, svc = by["migration_to_other_provider"].score, by["operational_problem"].score
    benign = max(("seasonal", "channel_migration", "temporary_disruption"), key=lambda n: by[n].score)
    if by["incomplete_data"].score >= 0.5:
        level = "inconclusive"
    elif v == "seasonal" or (by[benign].score >= 0.5 and move < 0.3 and v != "contraction"
                             and by[benign].score > max(by["financial_distress"].score, by["business_contraction"].score, svc)):
        level = "contextual_change"
    elif v == "deterioration" and breadth >= 3 and tier == "alert" and conf == "high":
        level = "high_priority"
    elif v == "deterioration" and (breadth >= 2 or (conf == "high" and tier == "alert")):
        level = "early_warning"
    elif v == "contraction" and by["financial_distress"].score >= 0.5:
        level = "early_warning"
    elif v in ("deterioration", "contraction") or move >= 0.3 or svc >= 0.3:
        level = "monitor"
    else:
        level = "inconclusive"
    if breadth <= 1 and level in ("early_warning", "high_priority") and v == "deterioration" and tier != "alert":
        level = "monitor"
    if tier == "watch" and level == "high_priority":
        level = "early_warning"
    return level


# ------------------------------------------------------------------------------------------------ evaluation
def load(name: str) -> dict:
    ctx = TeamContext.load(name)
    cached = []
    for a in ctx.alerts:
        inv = investigate(ctx, a, mode="template")
        cached.append((a, inv.diagnosis))
    truth = pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    return dict(name=name, cached=cached, truth=truth, v2=name.startswith("team_v2"))


def score(ds: dict, breadth_fn) -> dict:
    rows = [dict(customer_id=a.customer_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(), concern=assess_level(a, dx, breadth_fn))
            for a, dx in ds["cached"]]
    cases = pd.DataFrame(rows)
    dec, non = (B2.DECLINE, B2.NON_DECLINE) if ds["v2"] else (V1_DECLINE, V1_NON)
    B.DECLINE, B.NON_DECLINE = dec, non
    out = {}
    for sysname, lv in (("warning", B.WARN), ("any_case", B.RM)):
        fires = cases[cases.concern.isin(lv)][["customer_id", "month"]]
        o = B.customer_outcomes(fires, ds["truth"])
        d, n = o[o.scenario.isin(dec)], o[o.scenario.isin(non)]
        fl = o[o.any_fire]
        out[sysname] = dict(caught_by_onset=(int(d.hit_by_onset.sum()), len(d)), caught_3m=(int(d.hit_by_onset_3m.sum()), len(d)),
                            false_alarms=(int(n.any_fire.sum()), len(n)), flagged=int(len(fl)), flagged_decline=int(fl.scenario.isin(dec).sum()),
                            by_scenario={s: (int(g.hit_by_onset.sum()), len(g)) for s, g in d.groupby("scenario")},
                            fa_by_scenario={s: (int(g.any_fire.sum()), len(g)) for s, g in n.groupby("scenario")})
    out["levels"] = cases.concern.value_counts().to_dict()
    return out


def pool(parts: list[dict], sysname: str) -> dict:
    s = lambda k, i: sum(p[sysname][k][i] for p in parts)
    fl = sum(p[sysname]["flagged"] for p in parts)
    fd = sum(p[sysname]["flagged_decline"] for p in parts)
    return dict(onset=s("caught_by_onset", 0) / max(s("caught_by_onset", 1), 1), plus3=s("caught_3m", 0) / max(s("caught_3m", 1), 1),
                fa=s("false_alarms", 0) / max(s("false_alarms", 1), 1), precision=fd / max(fl, 1), flagged=fl,
                onset_ci=B.wilson(s("caught_by_onset", 0), s("caught_by_onset", 1)), fa_ci=B.wilson(s("false_alarms", 0), s("false_alarms", 1)))


def run(tag: str) -> dict:
    _refuse(TUNE + REGRESSION)
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    data = {n: load(n) for n in TUNE + REGRESSION}
    print(f"loaded and investigated in {time.time() - t0:.0f} s", flush=True)
    res = {}
    for vname, fn in VARIANTS.items():
        sc = {n: score(d, fn) for n, d in data.items()}
        tune = [sc[n] for n in TUNE]
        reg = [sc[n] for n in REGRESSION]
        res[vname] = dict(tune_warning=pool(tune, "warning"), tune_any=pool(tune, "any_case"), regression_warning=pool(reg, "warning"),
                          regression_any=pool(reg, "any_case"),
                          tune_by_scenario_warning={s: sum(p["warning"]["by_scenario"].get(s, (0, 0))[0] for p in tune) / max(
                              sum(p["warning"]["by_scenario"].get(s, (0, 0))[1] for p in tune), 1) for s in B2.DECLINE},
                          tune_fa_by_scenario_warning={s: sum(p["warning"]["fa_by_scenario"].get(s, (0, 0))[0] for p in tune) / max(
                              sum(p["warning"]["fa_by_scenario"].get(s, (0, 0))[1] for p in tune), 1) for s in B2.NON_DECLINE},
                          per_dataset={n: dict(warning=pool([sc[n]], "warning")) for n in TUNE})
        w, wa, rw = res[vname]["tune_warning"], res[vname]["tune_any"], res[vname]["regression_warning"]
        print(f"{vname:42s} dev warn: onset {w['onset']:.3f} +3m {w['plus3']:.3f} FA {w['fa']:.3f} prec {w['precision']:.3f} | any: onset {wa['onset']:.3f} FA {wa['fa']:.3f} "
              f"| v1 regr warn: onset {rw['onset']:.3f} +3m {rw['plus3']:.3f} FA {rw['fa']:.3f}", flush=True)
    (OUT / f"experiments_{tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, default=str), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--tag", default="dev1")
    run(ap.parse_args().tag)

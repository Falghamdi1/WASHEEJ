"""Phase C benchmark: the UNCHANGED WASHEEJ and the same baselines on generator-v2 data. SYNTHETIC DATA ONLY.

  python -m eval.benchmark_v2 run --datasets team_v2_dev team_v2_dev_high --tag dev
  python -m eval.benchmark_v2 run --datasets team_v2_h3001 team_v2_h3002 team_v2_h3003 team_v2_h3004 --tag holdout3

Reuses eval/benchmark.py (Phase A: systems, hit windows, Wilson intervals) with the v2 scenario groups.
No WASHEEJ rule, threshold or weight is changed in Phase C. The holdout run happens once, after the freeze
recorded in deliverables/phase_c/00_Protocol.md.

Groups
  declining      S01-S08, S15, S16   (strengths subtle, medium, strong)
  not declining  S10-S13, L01-L11, S11 (ordinary customers with noise and benign events)
  reported apart S09 financial distress, S14 warning-then-recovery
Prevalence is the dataset's own (8% declining), so precision is MEASURED here, not re-weighted.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from eval import benchmark as B
from washeej import config

DECLINE = ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"]
NON_DECLINE = ["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 12)]
OUT = config.RESULTS / "phase_c"
SYSTEMS = ["WASHEEJ warning", "WASHEEJ any RM case", "RM rule: money in -20%", "RM rule: balance -30%", "RM rule: credit (DPD>=30 or limit>=95%)",
           "RM rule: product closed", "RM rules combined (any of the four)", "Detector only: lag12", "Detector only: level6",
           "Detector only: level6_sector"]


def use_v2_groups() -> None:
    """Point the Phase A harness at the v2 scenario groups (its functions read these module globals at call time)."""
    B.DECLINE, B.NON_DECLINE = list(DECLINE), list(NON_DECLINE)
    B.RELEVANT = list(DECLINE) + ["S09"]


# ============================================================================================ v2 summaries
def _rate(k: int, n: int) -> dict:
    lo, hi = B.wilson(int(k), int(n))
    return dict(k=int(k), n=int(n), rate=round(k / n, 3) if n else None, ci95=[lo, hi])


def recall_by_strength(o: pd.DataFrame, extra: pd.DataFrame) -> dict:
    d = o[o.scenario.isin(DECLINE)].merge(extra[["customer_id", "strength"]], on="customer_id")
    out = {}
    for st, g in d.groupby("strength"):
        out[st] = dict(by_onset=_rate(g.hit_by_onset.sum(), len(g)), by_onset_3m=_rate(g.hit_by_onset_3m.sum(), len(g)))
    return out


def false_alarms_by_scenario(o: pd.DataFrame) -> dict:
    g = o[o.scenario.isin(NON_DECLINE)].groupby("scenario").any_fire.agg(["sum", "size"])
    return {s: dict(k=int(r["sum"]), n=int(r["size"])) | _rate(r["sum"], r["size"]) for s, r in g.iterrows()}


def measured_precision(o: pd.DataFrame) -> dict:
    flagged = o[o.any_fire]
    dec = flagged.scenario.isin(DECLINE)
    lenient = dec | flagged.scenario.isin(["S09", "S14"])
    return dict(flagged=int(len(flagged)), prevalence=round(float(o.scenario.isin(DECLINE).mean()), 3),
                precision_strict=_rate(dec.sum(), len(flagged)), precision_with_distress=_rate(lenient.sum(), len(flagged)))


def summarise(results: list[dict], label: str) -> dict:
    pooled = B.pool(results)
    extra = pd.concat([pd.read_parquet(config.SYNTH / r["name"] / "hidden" / "v2_extra_hidden.parquet").assign(
        customer_id=lambda x, n=r["name"]: n + ":" + x.customer_id) for r in results], ignore_index=True)
    po = {s: pd.concat([r["outcomes"][s].assign(customer_id=r["name"] + ":" + r["outcomes"][s].customer_id) for r in results], ignore_index=True)
          for s in SYSTEMS if s in results[0]["outcomes"]}
    pooled["v2"] = dict(label=label, recall_by_strength={s: recall_by_strength(o, extra) for s, o in po.items() if s.startswith(("WASHEEJ", "RM rule: money", "Detector only: level6"))},
                        false_alarms_by_scenario={s: false_alarms_by_scenario(o) for s, o in po.items() if s.startswith("WASHEEJ") or s == "RM rule: money in -20%"},
                        measured_precision={s: measured_precision(o) for s, o in po.items()},
                        decline_by_mechanism={s: o[o.scenario.isin(DECLINE)].groupby("scenario").agg(
                            n=("customer_id", "size"), by_onset=("hit_by_onset", "mean"), by_onset_3m=("hit_by_onset_3m", "mean")).round(3).to_dict("index")
                            for s, o in po.items() if s in ("WASHEEJ warning", "WASHEEJ any RM case", "RM rule: money in -20%", "Detector only: level6")})
    return pooled


def run(datasets: list[str], tag: str) -> dict:
    use_v2_groups()
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for name in datasets:
        r = B.score_dataset(name)
        print(f"  scored {name}: {len(r['cases'])} cases, {r['seconds']} s", flush=True)
        results.append(r)
    res = summarise(results, tag)
    res["protocol"] = dict(code_commit=B._git_head(), datasets=datasets, window=[B.WINDOW_BEFORE, B.WINDOW_AFTER], relevance=[B.REL_BEFORE, B.REL_AFTER],
                           note="WASHEEJ unchanged from Phase A; v2 groups; prevalence is the dataset's own")
    (OUT / f"benchmark_v2_{tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    pd.concat([r["outcomes"][s].assign(dataset=r["name"], system=s) for r in results for s in r["outcomes"]]).to_csv(
        OUT / f"customer_outcomes_v2_{tag}.csv", index=False)
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    print(json.dumps(B._jsonable(run(a.datasets, a.tag))["systems"], indent=1, ensure_ascii=False, default=str)[:3000])

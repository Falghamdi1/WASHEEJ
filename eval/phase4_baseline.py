"""Phase 4, step 4.1: the ORIGINAL engine and the simple rules on generator-v3 DEVELOPMENT data. SYNTHETIC DATA ONLY.

  python -m eval.phase4_baseline --workers 4

Protocol: deliverables/data_intelligence/06_Phase4_Protocol.md. One regime at a time (the regimes of a seed share their
customers). Validation and test datasets are never read here.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from eval import benchmark as B
from eval import early_eval as E
from washeej import config

REGIMES = ("pessimistic", "central", "optimistic", "favourable")
OUT = config.RESULTS / "data_intelligence"
DOC = config.ROOT / "deliverables" / "data_intelligence" / "07_Baseline_Development.md"
TIERS = ("WASHEEJ warning", "WASHEEJ any RM case", "WASHEEJ high priority")


VERSIONS = {"v3.0": "team_v4", "v3.1": "team_v41"}      # v3.0 has the cash-model flaw; v3.1 is the current generator
CURRENT = "v3.1"


def datasets(regime: str, version: str = CURRENT) -> list[str]:
    return [f"{VERSIONS[version]}_{regime}_dev{i}" for i in (1, 2, 3)]


def _warm(name: str) -> str:
    E.load_scored(name)
    return name


def run(workers: int = 4) -> dict:
    todo = [n for v in VERSIONS for r in REGIMES for n in datasets(r, v) if not E.cache_ready(n)]
    if todo:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for n in ex.map(_warm, todo):
                print("scored", n, flush=True)
    res = {r: {o: E.evaluate(datasets(r), "v4", workers=1, onset=o) for o in E.ONSETS} for r in REGIMES}
    old = {r: E.evaluate(datasets(r, "v3.0"), "v4", workers=1, onset="primary") for r in REGIMES}
    for r in REGIMES:
        res[r]["v30"] = old[r]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "phase4_baseline_dev.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return res


def pct(x) -> str:
    return "n/a" if not x or x["rate"] is None else f"{100 * x['rate']:.1f}%"


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(v) for v in r) + " |" for r in rows])


def report(res: dict) -> str:
    w = {r: {o: res[r][o]["systems"]["WASHEEJ warning"] for o in E.ONSETS} for r in REGIMES}
    head = ["Measure"] + list(REGIMES)

    def rows(onset: str) -> list[list]:
        g = lambda f: [f(w[r][onset]) for r in REGIMES]
        return [
            ["**early60** (9-month window)"] + g(lambda v: "**" + pct(v["primary"]["recall_early60"]) + "**"),
            ["chance60"] + g(lambda v: pct(v["chance"]["early60"])),
            ["early60 minus chance (points)"] + g(lambda v: f"{100 * (v['primary']['recall_early60']['rate'] - v['chance']['early60']['rate']):+.1f}"),
            ["early60, 6-month window / chance"] + g(lambda v: f"{pct(v['window6']['recall_early60'])} / {pct(v['chance_window6']['early60'])}"),
            ["early30 / chance"] + g(lambda v: f"{pct(v['primary']['recall_early30'])} / {pct(v['chance']['early30'])}"),
            ["early90 / chance"] + g(lambda v: f"{pct(v['primary']['recall_early90'])} / {pct(v['chance']['early90'])}"),
            ["recall within ~90 days after onset (not early)"] + g(lambda v: pct(v["primary"]["recall_w90"])),
            ["precision, distress counted"] + g(lambda v: pct(v["primary"]["precision"])),
            ["precision, without distress"] + g(lambda v: pct(v["primary"]["precision_without_S09"])),
            ["precision, distress counted false"] + g(lambda v: pct(v["primary"]["precision_S09_counted_false"])),
            ["F1 (same window)"] + g(lambda v: f"{v['primary']['f1_w90']:.3f}"),
            ["healthy customers warned"] + g(lambda v: pct(v["false_alarm"])),
            ["false alerts per 100 customer-months"] + g(lambda v: v["false_alerts_per_100_customer_months"]["detectable_months"]["per_100"]),
        ]

    md = ["# Phase 4, step 4.1: original engine on generator-v3.1 development data", "",
          f"**{config.SYNTHETIC_LABEL}.** Protocol: `06_Phase4_Protocol.md`. Produced by `python -m eval.phase4_baseline`.",
          "Development data only: 3 datasets per regime, 240 decliners and about 2,600 healthy customers per regime. "
          "Validation and test data were not read. The engine is unchanged.", "",
          "## Reading", "",
          "- **Early warning is not better than luck** in the pessimistic, central and optimistic regimes, and barely above it in the favourable one.",
          "- **Healthy customers warned is a share over 48 months.** Per 100 customer-months it is 0.37, close to the same engine on the older "
          "stress data (0.35 on `team_v2s_c1`-`c3`, 24 months). Do not compare the two percentages directly.",
          "- **The v3.0 flaw explained part of the healthy warnings, not all.** Liquidity evidence fell from 59% to 23% of sampled healthy warnings.",
          "- **Benign patterns the engine still confuses most:** facility renewal (50% warned), treasury policy (31%), restructuring (22%). "
          "The generator is not changed in response to these (`08_v31_Realism_Targets.md`).", "",
          "**Reading the tables.** `chance60` is the early60 that healthy customers would score at pseudo-onsets: what luck alone gives.", ""]
    for onset in E.ONSETS:
        md += [f"## Warning tier, {onset} onset", "", table(head, rows(onset)), ""]
    old = {r: res[r]["v30"]["systems"]["WASHEEJ warning"] for r in REGIMES}
    side = [["early60 / chance60", lambda v: f"{pct(v['primary']['recall_early60'])} / {pct(v['chance']['early60'])}"],
            ["recall within ~90 days after onset", lambda v: pct(v["primary"]["recall_w90"])],
            ["precision, distress counted", lambda v: pct(v["primary"]["precision"])],
            ["healthy customers warned", lambda v: pct(v["false_alarm"])]]
    md += ["## v3.0 (flawed cash model) beside v3.1, warning tier, primary onset", "",
           "Same population of customers (same seeds). Only the cash movements differ; see `08_v31_Realism_Targets.md`.", "",
           table(["Measure"] + [f"{r}: v3.0 → v3.1" for r in REGIMES],
                 [[name] + [f"{f(old[r])} → {f(w[r]['primary'])}" for r in REGIMES] for name, f in side]), "",
           "**Findings that hold in both:** declines that show only in money in (pathways P01 and P02) rarely reach the warning tier, "
           "because the engine caps single-family evidence at Monitor.", ""]
    md += ["## All systems, primary onset", "",
           "Cells: early60 (chance60) / recall within ~90 days / precision with distress counted / healthy warned.", ""]
    systems = list(res[REGIMES[0]]["primary"]["systems"])
    md += [table(["System"] + list(REGIMES), [[s] + [
        f"{pct(v['primary']['recall_early60'])} ({pct(v['chance']['early60'])}) / {pct(v['primary']['recall_w90'])} / "
        f"{pct(v['primary']['precision'])} / {pct(v['false_alarm'])}" for v in (res[r]["primary"]["systems"][s] for r in REGIMES)] for s in systems]), ""]
    md += ["## Why decliners were not warned 60 days early (warning tier, primary onset)", ""]
    keys = ["missed", "no_precursor", "precursor_shorter_than_60_days", "precursor_of_60_days_or_more_but_not_caught"]
    md += [table(["Cause"] + list(REGIMES), [[k.replace("_", " ")] + [w[r]["primary"]["miss_causes"][k] for r in REGIMES] for k in keys]),
           "", "A precursor of 60 days or more is not necessarily visible in the monthly data.", ""]
    md += ["## By decline pathway (warning tier, primary onset)", "", "Cells: early60 / recall within ~90 days (n).", ""]
    paths = sorted({s for r in REGIMES for s, v in w[r]["primary"]["by_scenario"].items() if v["role"] == "decline"})

    def cell(v):
        return "-" if v is None else f"{pct(v['early60'])} / {pct(v['w90'])} ({v['n']})"

    md += [table(["Pathway"] + list(REGIMES), [[p] + [cell(w[r]["primary"]["by_scenario"].get(p)) for r in REGIMES] for p in paths]), ""]
    md += ["## Healthy customers warned, by benign pattern (primary or second pattern)", ""]
    pats = sorted({s for r in REGIMES for s in w[r]["primary"]["by_pattern"]})
    md += [table(["Pattern"] + list(REGIMES), [[p] + [f"{pct(w[r]['primary']['by_pattern'].get(p))} ({w[r]['primary']['by_pattern'].get(p, {}).get('n', 0)})"
                                                      for r in REGIMES] for p in pats]), ""]
    md += ["## Distress, recovery and payroll split (warning tier, primary onset)", ""]
    md += [table(head, [
        ["distress detected within window"] + [pct(w[r]["primary"]["recovery"]["S09_distress_detected_in_window"]) for r in REGIMES],
        ["distress warned 60 days early"] + [pct(w[r]["primary"]["recovery"]["S09_distress_early60"]) for r in REGIMES],
        ["recovery customers warned (false positives)"] + [pct(w[r]["primary"]["recovery"]["S14_warned"]) for r in REGIMES],
        ["payroll-split customers warned"] + [pct(w[r]["primary"]["by_scenario"]["A_split"]["flagged"]) for r in REGIMES]]), ""]
    return "\n".join(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    md = report(run(a.workers))
    DOC.write_text(md + "\n", encoding="utf-8")
    print(md)

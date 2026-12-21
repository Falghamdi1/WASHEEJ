"""Missing source v2 harness. SYNTHETIC DATA ONLY. Protocol: docs/program/27_Missing_Source_V2_Protocol.md (approved 21 Dec 2026).

  python -m eval.msv2 record                      V1 reference: fingerprints at the branch start (washeej/ as at 1e530ea),
                                                  WASHEEJ_AGENT_S4 unset and GE; recorded once, before any washeej/ change
  python -m eval.msv2 bounds --dataset NAME       V2(ii): per alert, the change in each hypothesis's balance between full
                                                  and reduced data against the summed table limits of the marked checks

Reads no hidden label. Run under eval.guarded_run, one job at a time.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter

import pandas as pd

from washeej import config

SWITCH = "WASHEEJ_MISSING_V2"
S4 = "WASHEEJ_AGENT_S4"
START_COMMIT = "1e530ea"                     # main at the branch start; washeej/ there equals post-hackathon bc3fa4e
FIXTURES = config.ROOT / "tests" / "fixtures"
REFERENCE = FIXTURES / "msv2_off_fingerprints.json"
OUT = config.RESULTS / "msv2"
S4_SETTINGS = {"unset": None, "GE": "GE"}
EPS = 1e-9


def _set(name: str, value: str | None) -> None:
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value


def engine_unchanged_since_start() -> bool:
    r = subprocess.run(["git", "diff", "--quiet", START_COMMIT, "--", "washeej"], cwd=config.ROOT)
    return r.returncode == 0


# ===================================================================================== V1 reference
def main_record(args) -> None:
    from eval import s4_agent as S
    assert not REFERENCE.exists(), f"{REFERENCE} exists: the reference is recorded once, before any change"
    assert engine_unchanged_since_start(), "washeej/ differs from the branch start: the reference must come from the start code"
    assert os.environ.get(SWITCH) is None and os.environ.get("WASHEEJ_AGENT_P8") is None
    res = dict(start_commit=START_COMMIT, label=config.SYNTHETIC_LABEL)
    for key, value in S4_SETTINGS.items():
        _set(S4, value)
        res[key] = {n: S.fingerprint(n) for n in S.FINGERPRINTED}
        print(key, json.dumps(res[key]), flush=True)
    _set(S4, None)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    REFERENCE.write_text(json.dumps(res, indent=1), encoding="utf-8")


# ===================================================================================== V2(ii) bounds on development data
def _net(items) -> dict:
    from washeej.schemas import HYPOTHESES
    return {h: sum(e.strength for e in items if e.available and e.hypothesis == h and e.direction == "for")
            - sum(e.strength for e in items if e.available and e.hypothesis == h and e.direction == "against") for h in HYPOTHESES}


def _by_tool(items) -> dict:
    out: dict[str, list] = {}
    for e in items:
        out.setdefault(e.tool, []).append(e)
    return out


def check_alert(full_items, cut_items, source: str, alert) -> dict:
    """One alert, one removal. Per tool: the change in each hypothesis's for-minus-against balance (full minus reduced).
    A tool with a marked item is 'marked'; one that still states a value from the removed source is 'states' (audit
    item (c)); any other tool whose balance changed is 'unmarked'. The C2 property needs, summed over the marked tools,
    full - reduced <= sum FOR_AT_MOST and reduced - full <= sum AGAINST_AT_MOST over the marked checks."""
    from eval import p8b_audit as B
    from washeej import missing_source as MS
    from washeej.schemas import HYPOTHESES
    f, c = _by_tool(full_items), _by_tool(cut_items)
    up = dict.fromkeys(HYPOTHESES, 0.0)
    kinds: set[str] = set()
    other = Counter()
    for tool in sorted(f.keys() | c.keys()):
        fi, ci = f.get(tool, []), c.get(tool, [])
        nf, nc = _net(fi), _net(ci)
        diff = {h: nf[h] - nc[h] for h in HYPOTHESES}
        k = {str(e.values[MS.MARK]) for e in ci if not e.available and MS.MARK in e.values}
        if B.classify(fi, ci, source, alert) == "states":
            if any(abs(v) > EPS for v in diff.values()):
                other["states"] += 1
        elif k:
            kinds |= k
            for h in HYPOTHESES:
                up[h] += diff[h]
        elif any(abs(v) > EPS for v in diff.values()):
            other["unmarked"] += 1
    viol = []
    for h in HYPOTHESES:
        b_for = sum(MS.FOR_AT_MOST.get(k, {}).get(h, 0) for k in kinds)
        b_against = sum(MS.AGAINST_AT_MOST.get(k, {}).get(h, 0) for k in kinds)
        if up[h] > b_for + EPS:
            viol.append(dict(h=h, side="for", change=round(up[h], 4), limit=round(b_for, 4)))
        if -up[h] > b_against + EPS:
            viol.append(dict(h=h, side="against", change=round(-up[h], 4), limit=round(b_against, 4)))
    return dict(kinds=sorted(kinds), violations=viol, other=dict(other))


def main_bounds(args) -> None:
    from eval import p8b_audit as B
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    from eval.msv2_seeds import DEVELOPMENT
    assert args.dataset in DEVELOPMENT, "V2(ii) runs on development data only"
    _set(S4, None)
    _set("WASHEEJ_AGENT_P8", None)
    _set(SWITCH, "on")
    t0 = time.time()
    base = TeamContext.load(args.dataset)
    alerts = sorted(base.alerts, key=lambda a: a.alert_id)
    full = {a.alert_id: run_all(base, a) for a in alerts}
    sample = B.sample_alerts(base.alerts)
    sources = [s for s in B.SOURCES if s != "coverage_table"]          # V-D2: named exception, no mark exists
    runs, violations, other, n = [], [], Counter(), 0
    for source in sources:
        variants = [("never", None, alerts)]
        if source not in B.NO_STOPPED:
            variants += [("stopped", m, sample[m]) for m in sorted(sample)]
        for mode, month, group in variants:
            ctx = B.remove(base, source, month)
            B.predict(ctx)
            v = 0
            for a in group:
                r = check_alert(full[a.alert_id], run_all(ctx, a), source, a)
                n += 1
                other.update(r["other"])
                if r["violations"]:
                    v += 1
                    violations.append(dict(source=source, mode=mode, month=None if month is None else str(month.date()),
                                           alert_id=a.alert_id, **r))
            runs.append(dict(source=source, mode=mode, month=None if month is None else str(month.date()), alerts=len(group),
                             alerts_with_a_violation=v))
            print(source, mode, month, len(group), v, round(time.time() - t0), flush=True)
    _set(SWITCH, None)
    res = dict(label=config.SYNTHETIC_LABEL, dataset=args.dataset, alerts=len(alerts), checks=n, runs=runs,
               violations=violations, tools_changed_without_a_mark=dict(other),
               note="never: every alert; stopped: the doc 29 sample months (seed 20261129); coverage table excluded (V-D2)",
               secs=round(time.time() - t0))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"bounds_{args.dataset}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


def summarise_bounds() -> dict:
    """The committed V2(ii) record (tests read it): per dataset, checks run and violations of the summed limits."""
    from eval.msv2_seeds import DEVELOPMENT
    out = {}
    for ds in DEVELOPMENT:
        p = OUT / f"bounds_{ds}.json"
        if p.exists():
            r = json.loads(p.read_text(encoding="utf-8"))
            out[ds] = dict(alerts=r["alerts"], checks=r["checks"], violations=r["violations"],
                           tools_changed_without_a_mark=r["tools_changed_without_a_mark"],
                           sources=sorted({x["source"] for x in r["runs"]}))
    return out


def main_summary(args) -> None:
    s = summarise_bounds()
    (FIXTURES / "msv2_bounds_dev.json").write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, datasets=s), indent=1),
                                                   encoding="utf-8")
    print(json.dumps({k: dict(checks=v["checks"], violations=len(v["violations"])) for k, v in s.items()}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record")
    b = sub.add_parser("bounds")
    b.add_argument("--dataset", required=True)
    sub.add_parser("bounds-summary")
    args = ap.parse_args()
    {"record": main_record, "bounds": main_bounds, "bounds-summary": main_summary}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

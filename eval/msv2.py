"""Missing source v2 harness. SYNTHETIC DATA ONLY. Protocol: docs/program/27_Missing_Source_V2_Protocol.md (approved 21 Dec 2026).

  python -m eval.msv2 record                      V1 reference: fingerprints at the branch start (washeej/ as at 1e530ea),
                                                  WASHEEJ_AGENT_S4 unset and GE; recorded once, before any washeej/ change
  python -m eval.msv2 bounds --dataset NAME       V2(ii): per alert, the change in each hypothesis's balance between full
                                                  and reduced data against the summed table limits of the marked checks
  python -m eval.msv2 cases --dataset NAME --v2 on|off --s4 unset|GE
                                                  case table (one row per alert) with report hashes and coverage flags
  python -m eval.msv2 complete --dataset NAME     V5: v2 on against off on complete data (reads the two case tables)
  python -m eval.msv2 judge --split dev --s4 unset|GE
                                                  V6: guardrails 1-10, both units, v2 on against off (same S4 setting)
  python -m eval.msv2 audit --dataset NAME        V4 and V8: the Phase 8b audit with the stratum and the customer-only
                                                  mode, v2 on; A, C and C2 on the same rows
  python -m eval.msv2 freeze                      section 8 step 4, once: freeze commit and file hashes
  python -m eval.msv2 idcheck                     generator identity check at the freeze commit (after the freeze)
  python -m eval.msv2 generate --split val|heldout
                                                  validation data after the freeze and an identical check; held-out
                                                  data after a validation go; never regenerates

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
    full - reduced <= sum FOR_AT_MOST and reduced - full <= sum AGAINST_AT_MOST_C2 over the marked checks."""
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
        b_against = sum(MS.AGAINST_AT_MOST_C2.get(k, {}).get(h, 0) for k in kinds)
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


# ===================================================================================== case tables (V5, V6)
def _splits() -> dict:
    from eval.msv2_seeds import DEVELOPMENT, HELD_OUT, VALIDATION
    return {"dev": DEVELOPMENT[:3], "dev6": DEVELOPMENT, "val": VALIDATION, "heldout": HELD_OUT}


def cases_path(name: str, v2: str, s4: str):
    return OUT / "cases" / f"{name}__v2{v2}__s4{s4}.parquet"


def _ar(report):
    from washeej.i18n import tr
    return report.model_copy(update=dict(headline=tr(report.headline), next_investigation=tr(report.next_investigation),
                                         missing_evidence=[tr(m) for m in report.missing_evidence],
                                         statements=[s.model_copy(update={"text": tr(s.text)}) for s in report.statements]))


def _sha(obj) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:16]


def coverage_flags(ctx, alert) -> tuple[bool, bool]:
    """(own months all received, own and every sector peer's months all received) over the months the alert's tools
    read (window, base and the same months last year). No coverage table: both True (V-D2 is a separate exception)."""
    from washeej.team.tools import _months
    if ctx.coverage is None:
        return True, True
    end, w, base, ly = _months(alert)
    months = w.union(base).union(ly)
    bad = ctx.coverage[(ctx.coverage.status != "received") & ctx.coverage.month.isin(months)]
    own = not (bad.customer_id == alert.customer_id).any()
    sector = ctx.customers.set_index("customer_id").sector
    peers = set(sector[sector == sector.get(alert.customer_id)].index)
    return own, own and not bad.customer_id.isin(peers).any()


def case_rows(name: str) -> pd.DataFrame:
    """Agent evaluation's case table (eval/agent_eval_v3.rows_for) plus: C2 withheld, report hashes (English and Arabic),
    gate failures in both languages, coverage flags. Switches as set in the environment."""
    from washeej import missing_source as MS
    from washeej.diagnose import STANDARD_UNKNOWNS, diagnose
    from washeej.gate import apply_gate, check
    from washeej.playbook import actions_for
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(name)
    standard = set(STANDARD_UNKNOWNS) | {"Recent financial statements or management accounts"}
    rows = []
    for a in ctx.alerts:
        ev = run_all(ctx, a)
        dx = diagnose(a, ev)
        en = template_report(a, dx)
        g = apply_gate(en, dx, a)
        s = assess(a, dx, g.final_report)
        ar = _ar(en)
        ex = sorted(s.explanations, key=lambda e: (-e.score, -e.support))
        own, all_ = coverage_flags(ctx, a)
        rows.append(dict(
            customer_id=a.customer_id, alert_id=a.alert_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(), tier=a.tier,
            verdict=dx.verdict.value, concern=s.concern, primary=s.primary_explanation, breadth=s.breadth, scope=dx.scope,
            explanations=json.dumps({e.name: [i + 1, e.status, e.score] for i, e in enumerate(ex)}),
            gate_passed=g.passed, action_in_playbook=g.final_report.recommended_action_id in actions_for(g.final_report.verdict),
            forbidden=sum("forbidden claim" in f for f in g.failures + s.question_failures),
            questions_checked=s.questions_checked,
            has_for=s.questions["evidence_for"] != "None.", has_against=s.questions["evidence_against"] != "None recorded.",
            case_specific_missing=sum(m not in standard for m in dx.missing_evidence),
            tools_with_evidence=len({e.tool for e in ev}),
            withheld=MS.WITHHELD_LINE in dx.missing_evidence, marks=json.dumps(sorted(MS.missing_kinds(ev))),
            report_en=_sha(en.model_dump(mode="json")), report_ar=_sha(ar.model_dump(mode="json")),
            gate_en=json.dumps(check(en, dx, a)), gate_ar=json.dumps(check(ar, dx, a)),
            own_months_received=own, all_sector_months_received=all_))
    return pd.DataFrame(rows)


def main_cases(args) -> None:
    _set("WASHEEJ_AGENT_P8", None)
    _set(SWITCH, "on" if args.v2 == "on" else None)
    _set(S4, S4_SETTINGS[args.s4])
    p = cases_path(args.dataset, args.v2, args.s4)
    p.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    c = case_rows(args.dataset)
    c.to_parquet(p)
    print(args.dataset, args.v2, args.s4, len(c), "alerts", round(time.time() - t0), "s", flush=True)


def main_complete(args) -> None:
    """V5 on one dataset (S4 unset): v2 on against off on complete data."""
    off, on = (pd.read_parquet(cases_path(args.dataset, v, "unset")) for v in ("off", "on"))
    m = off.merge(on, on=["alert_id"], suffixes=("", "_on"), validate="1:1")
    cols = ["verdict", "concern", "scope", "primary", "report_en", "report_ar"]
    full = m[m.all_sector_months_received]
    peer = m[m.own_months_received & ~m.all_sector_months_received]
    flagged = m[~m.own_months_received]
    res = dict(label=config.SYNTHETIC_LABEL, dataset=args.dataset, alerts=len(m),
               withheld_with_own_months_received=int((m.withheld_on & m.own_months_received).sum()),
               withheld_with_own_months_received_ids=m[m.withheld_on & m.own_months_received].alert_id.tolist()[:50],
               marks_with_own_months_received=dict(pd.Series([k for x in m[m.own_months_received].marks_on for k in json.loads(x)])
                                                   .value_counts().astype(int)) if len(m) else {},
               all_received=dict(alerts=len(full), differ={c: int((full[c] != full[c + "_on"]).sum()) for c in cols}),
               peer_flagged=dict(alerts=len(peer), moves={c: dict(Counter(f"{a} -> {b}" for a, b in zip(peer[c], peer[c + "_on"]) if a != b))
                                                         for c in ("verdict", "concern")}),
               own_flagged=dict(alerts=len(flagged), withheld=int(flagged.withheld_on.sum()),
                                verdict_moves=dict(Counter(f"{a} -> {b}" for a, b in zip(flagged.verdict, flagged.verdict_on) if a != b))))
    res["passes"] = res["withheld_with_own_months_received"] == 0 and not any(res["all_received"]["differ"].values())
    (OUT / f"complete_{args.dataset}.json").write_text(json.dumps(res, indent=1, default=int), encoding="utf-8")
    print(json.dumps(res, indent=1, default=int))


def main_judge(args) -> None:
    """V6: guardrails 1-10 of Stage 4's judge, both units, v2 on against off at the same S4 setting. Hidden labels are
    joined here, in eval, after the case tables exist."""
    from eval import p8_agent as P8
    from eval import s4_agent as S
    names = list(_splits()[args.split])
    off = pd.concat([E_prefix(pd.read_parquet(cases_path(n, "off", args.s4)), n) for n in names], ignore_index=True)
    on = pd.concat([E_prefix(pd.read_parquet(cases_path(n, "on", args.s4)), n) for n in names], ignore_index=True)
    res = dict(label=config.SYNTHETIC_LABEL, split=args.split, s4=args.s4, datasets=names, moves=S.verdict_moves(off, on),
               **S.judge_s4(P8.units(off, names), P8.units(on, names), on))
    (OUT / f"judge_{args.split}_s4{args.s4}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))


def E_prefix(c: pd.DataFrame, name: str) -> pd.DataFrame:
    from eval import early_eval as E
    return E.prefix(c, name)


# ===================================================================================== V4 and V8: the audit, extended
STRATUM, STRATUM_SEED = 300, 20261129
NOT_CUSTOMER_ONLY = ("interactions", "product_register", "recorded_headcount", "coverage_table")


def plain_verdict(dx, alert) -> str:
    """The existing rule on the scores diagnose shows (scores are unchanged by any missing-source rule)."""
    from washeej.diagnose import DiagnoseConfig
    tau, delta = DiagnoseConfig().thresholds(alert)
    r = sorted(dx.hypotheses, key=lambda s: s.score, reverse=True)
    return r[0].name if r[0].score >= tau and round(r[0].score - r[1].score, 2) >= delta else "inconclusive"


def three_rules(items, dx, alert) -> dict:
    """A (blunt: any marked source withholds), C (Part M: against the verdict only) and C2 (as diagnosed), same rows."""
    from washeej import missing_source as MS
    from washeej.diagnose import DiagnoseConfig
    plain = plain_verdict(dx, alert)
    kinds = MS.missing_kinds(items)
    a = "inconclusive" if kinds and plain != "inconclusive" else plain
    c = plain
    if plain != "inconclusive" and MS.bound(items, plain) > 0:
        tau, delta = DiagnoseConfig().thresholds(alert)
        net = _net(items)                                  # as diagnose's rule C branch: raw sums, then clip and round
        alt = sorted(((s.name, round(min(max(net[s.name] - (MS.bound(items, plain) if s.name == plain else 0), 0.0), 1.0), 2))
                      for s in dx.hypotheses), key=lambda x: x[1], reverse=True)
        if not (alt[0][0] == plain and alt[0][1] >= tau and round(alt[0][1] - alt[1][1], 2) >= delta):
            c = "inconclusive"
    return dict(plain=plain, A=a, C=c, C2=dx.verdict.value, kinds=sorted(kinds))


def remove_customer(base, source: str | None, cid: str, month):
    """Customer-only stop (V-D6): the last four months of this customer's own feed missing, peers complete, coverage still
    'received'. Baselines are recomputed on the customer's sector only: the sector method is leave-one-out within
    (sector, measure), so for this customer and its peers the result equals a full recomputation (checked by the control)."""
    from eval import p8b_audit as B
    from washeej.context import PRIMARY, SECONDARY
    from washeej.team import monthly as M
    from washeej.team.context import LAG, TeamContext
    cols = B.SOURCES[source][0] if source else ()          # None: nothing removed (the control)
    first = month - pd.DateOffset(months=B.STOPPED_MONTHS - 1)
    monthly = base.monthly.copy()
    if cols:
        monthly.loc[(monthly.customer_id == cid) & (monthly.month >= first), list(cols)] = float("nan")
    ctx = TeamContext.from_frames(base.name, dict(customers=base.customers, products=base.products, monthly=monthly,
                                                  events=base.events, coverage=base.coverage), run_detection=False, ds_dir=base.ds_dir)
    sector = base.customers.set_index("customer_id").sector
    ids = set(sector[sector == sector[cid]].index)
    sub = monthly[monthly.customer_id.isin(ids)]
    panel = M.long_panel(sub, base.products[base.products.customer_id.isin(ids)], base.coverage)
    pm = M.predict_monthly(panel, base.customers[base.customers.customer_id.isin(ids)], ctx.mcfg)
    ctx.preds = {PRIMARY: pm[M.PRIMARY_METHOD], SECONDARY: pm[M.SECONDARY_METHOD], LAG: pm[M.LAG_METHOD]}
    return ctx


def audit_sample(base) -> tuple[dict, dict]:
    """Doc 29 sample plus the stratum: other alerts whose full-data verdict (v2 off, S4 unset) is not inconclusive, up to
    300 drawn with seed 20261129, seasonal first. Returns ({month: alerts}, {alert_id: 'sample'|'stratum'})."""
    import numpy as np
    from eval import p8b_audit as B
    from washeej.diagnose import diagnose
    from washeej.tools import run_all
    sample = B.sample_alerts(base.alerts)
    origin = {a.alert_id: "sample" for v in sample.values() for a in v}
    saved = {k: os.environ.get(k) for k in (SWITCH, S4)}
    _set(SWITCH, None)
    _set(S4, None)
    others = [a for a in sorted(base.alerts, key=lambda a: a.alert_id) if a.alert_id not in origin]
    vd = {a.alert_id: diagnose(a, run_all(base, a)).verdict.value for a in others}
    for k, v in saved.items():
        _set(k, v)
    rng = np.random.default_rng(STRATUM_SEED)
    pool = []
    for want in ("seasonal", "contraction", "deterioration"):
        group = [a for a in others if vd[a.alert_id] == want]
        pool += [group[i] for i in rng.permutation(len(group))]
    picked = pool[:STRATUM]
    for a in picked:
        origin[a.alert_id] = "stratum"
        sample.setdefault(pd.Timestamp(a.as_of).to_period("M").to_timestamp(), []).append(a)
    return {m: sorted(v, key=lambda a: a.alert_id) for m, v in sorted(sample.items())}, origin


def _investigate(ctx, alert) -> dict:
    from eval import p8b_audit as B
    from washeej.diagnose import diagnose
    from washeej.tools import run_all
    r = B.investigate(ctx, alert)
    items = [e for v in r["tools"].values() for e in v]
    r["rules"] = three_rules(items, diagnose(alert, items), alert)
    return r


def main_audit(args) -> None:
    from eval import p8b_audit as B
    from washeej.team.context import TeamContext
    _set("WASHEEJ_AGENT_P8", None)
    _set(S4, None)
    _set(SWITCH, "on")
    t0 = time.time()
    base = TeamContext.load(args.dataset)
    sample, origin = audit_sample(base)
    alerts = [a for v in sample.values() for a in v]
    full = {a.alert_id: _investigate(base, a) for a in alerts}
    # control: a copy with nothing removed reproduces the full run (whole-bank and sector-only baselines)
    copy = TeamContext.from_frames(base.name, dict(customers=base.customers, products=base.products, monthly=base.monthly.copy(),
                                                   events=base.events, coverage=base.coverage), run_detection=False, ds_dir=base.ds_dir)
    B.predict(copy)
    for a in alerts:
        r, f = B.investigate(copy, a), full[a.alert_id]
        assert (r["verdict"], r["scope"], r["concern"]) == (f["verdict"], f["scope"], f["concern"]), a.alert_id
        assert {t: B._key(v) for t, v in r["tools"].items()} == {t: B._key(v) for t, v in f["tools"].items()}, a.alert_id
    step = max(1, len(alerts) // 60)              # sector-only baselines with nothing removed reproduce the full run
    for a in alerts[::step]:
        sec = remove_customer(base, None, a.customer_id, pd.Timestamp(a.as_of).to_period("M").to_timestamp())
        r, f = B.investigate(sec, a), full[a.alert_id]
        assert (r["verdict"], r["scope"], r["concern"]) == (f["verdict"], f["scope"], f["concern"]), ("sector", a.alert_id)
        assert {t: B._key(v) for t, v in r["tools"].items()} == {t: B._key(v) for t, v in f["tools"].items()}, ("sector", a.alert_id)
    del copy
    print("control identical on", len(full), "cases", round(time.time() - t0), flush=True)
    out = OUT / f"audit_{args.dataset}.json"
    head = dict(label=config.SYNTHETIC_LABEL, dataset=args.dataset, switch="WASHEEJ_MISSING_V2=on, WASHEEJ_AGENT_S4 unset",
                months=[str(m.date()) for m in sample], cases=len(full), origin=dict(Counter(origin.values())),
                verdicts=dict(Counter(r["verdict"] for r in full.values())), control="identical")
    variants = [(s, m) for s in B.SOURCES for m in ("never", "stopped", "customer")
                if not (m == "stopped" and s in B.NO_STOPPED) and not (m == "customer" and s in NOT_CUSTOMER_ONLY)]
    if args.sources:
        variants = [v for v in variants if v[0] in args.sources]
        out = out.with_stem(out.stem + "_part")
    results = []
    for source, mode in variants:
        results.append(audit_variant(base, sample, origin, full, source, mode))
        out.write_text(json.dumps(dict(**head, results=results, secs=round(time.time() - t0)), indent=1, ensure_ascii=False),
                       encoding="utf-8")
        r = results[-1]
        print(source, mode, "created", r["created"], "to_seasonal", r["to_seasonal"], "silent", r["silent"], "states", r["states"],
              "failures", sum(r["failures"].values()), "gate", r["gate_failed"], round(time.time() - t0), flush=True)
    _set(SWITCH, None)


def audit_variant(base, sample, origin, full, source: str, mode: str) -> dict:
    from eval import p8b_audit as B
    classes: dict[str, Counter] = {}
    examples: dict[str, str] = {}
    moves, failures = Counter(), Counter()
    cases = gate_failed = 0
    created, to_seasonal, rules, withheld_by = [], [], Counter(), Counter()
    ctx = None
    for month, alerts in sample.items():
        if mode == "stopped" or (mode == "never" and ctx is None):
            ctx = B.remove(base, source, None if mode == "never" else month)
            try:
                B.predict(ctx)
            except Exception as e:                      # recorded, never hidden
                failures[f"baselines: {type(e).__name__}: {e}"[:160]] += 1
                ctx.preds = base.preds
        for a in alerts:
            if mode == "customer":
                ctx = remove_customer(base, source, a.customer_id, month)
            f, c = full[a.alert_id], _investigate(ctx, a)
            cases += 1
            gate_failed += not c["gate"]
            for k in ("verdict", "scope", "concern"):
                if f[k] != c[k]:
                    moves[f"{k}: {f[k]} -> {c[k]}"] += 1
            if c["verdict"] not in (f["verdict"], "inconclusive"):
                created.append(dict(alert_id=a.alert_id, origin=origin[a.alert_id], full=f["verdict"], cut=c["verdict"],
                                    kinds=c["rules"]["kinds"]))
            if c["verdict"] == "seasonal" and f["verdict"] != "seasonal":
                to_seasonal.append(a.alert_id)
            for rule in ("plain", "A", "C", "C2"):
                v = c["rules"][rule]
                rules[f"{rule}: created"] += v not in (f["rules"][rule], "inconclusive")
                rules[f"{rule}: withheld"] += v == "inconclusive" and c["rules"]["plain"] != "inconclusive"
            if c["rules"]["C2"] == "inconclusive" and c["rules"]["plain"] != "inconclusive":
                withheld_by[f"{origin[a.alert_id]}|{c['rules']['plain']}"] += 1
            for tool in sorted(f["tools"].keys() | c["tools"].keys()):
                fi, ci = f["tools"].get(tool, []), c["tools"].get(tool, [])
                for e in ci:
                    if "error" in e.values:
                        failures[f"{tool}: {e.values['error']}"] += 1
                kind = B.classify(fi, ci, source, a)
                if kind is None:
                    continue
                classes.setdefault(tool, Counter())[kind] += 1
                if kind != "unavailable":
                    texts = [e.text for e in ci if e.available and (kind == "silent" or B.depends(e, source, a))]
                    examples.setdefault(f"{tool}|{kind}", texts[0] if texts else "(no item at all)")
    tot = Counter()
    for c_ in classes.values():
        tot.update(c_)
    return dict(source=source, mode=mode, cases=cases, created=len(created), created_cases=created, to_seasonal=len(to_seasonal),
                to_seasonal_cases=to_seasonal, silent=tot["silent"], states=tot["states"], unavailable=tot["unavailable"],
                tools={t: dict(c_) for t, c_ in sorted(classes.items())}, examples=examples, moves=dict(moves.most_common()),
                rules=dict(rules), c2_withheld_by_origin_and_plain_verdict=dict(withheld_by), gate_failed=int(gate_failed),
                failures=dict(failures))


# ===================================================================================== data (section 6, section 8 steps 4-6)
# Validation data (72027-72029) are generated only after the freeze and an identical generator check made at the freeze
# commit; held-out data (72030-72036) only after a validation go. The freeze and the go / no-go write their records in
# separate steps (each a separate approval); these commands only read them. Nothing here scores or reads the new data.
FREEZE = FIXTURES / "msv2_freeze.json"            # section 8 step 4: {"commit": ..., "files": {path: sha256}, ...}, once
FIXED_DOCUMENTS = ("docs/program/27_Missing_Source_V2_Protocol.md", "tests/test_msv2.py",
                   "tests/fixtures/msv2_off_fingerprints.json", "tests/fixtures/msv2_bounds_dev.json")
IDCHECK = OUT / "msv2_idcheck.json"               # section 6: val1 regenerated under ID_NAME, compared table by table
VALIDATION_GO = OUT / "msv2_validation_go.json"   # section 7: {"go": true | false, ...}, written by the go / no-go
ID_SOURCE, ID_NAME = "team_v41_central_val1", "team_v41_central_val1_msv2id"
GENERATOR = "washeej.sim.team_generator_v3"


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()


def _read(path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def code_since_freeze(freeze: dict | None) -> tuple[bool, bool]:
    """(washeej/ or eval/ differs from the freeze commit, uncommitted changes under washeej/ or eval/)."""
    if freeze is None:
        return False, False
    changed = bool(_git("diff", "--name-only", freeze["commit"], "HEAD", "--", "washeej", "eval"))
    return changed, bool(_git("status", "--porcelain", "--", "washeej", "eval"))


def frozen_files() -> list[str]:
    """Every tracked file under washeej/ and eval/ (the code the validation and held-out commands require unchanged)."""
    return sorted(f for f in _git("ls-files", "--", "washeej", "eval").splitlines() if f)


def file_sha(path: str) -> str:
    import hashlib
    return hashlib.sha256((config.ROOT / path).read_bytes()).hexdigest()


def main_freeze(args) -> None:
    """Section 8 step 4, once: the freeze commit, the SHA-256 of every file under washeej/ and eval/, the protocol and
    acceptance-test files (recorded, not guarded), seeds and library versions. No data are generated here."""
    import platform
    from importlib.metadata import version
    from eval.msv2_seeds import HELD_OUT, SEED_OF, VALIDATION
    assert not FREEZE.exists(), "the freeze is recorded once"
    assert not _git("status", "--porcelain", "--", "washeej", "eval", "tests", "docs"), "commit everything before the freeze"
    assert not any((config.SYNTH / n).exists() for n in VALIDATION + HELD_OUT), "validation or held-out data exist at the freeze"
    libs = {}
    for p in ("numpy", "pandas", "pyarrow", "scipy", "statsmodels", "scikit-learn", "hijridate", "pydantic", "openpyxl"):
        try:
            libs[p] = version(p)
        except Exception:
            libs[p] = None
    res = dict(label=config.SYNTHETIC_LABEL, commit=_git("rev-parse", "HEAD"), branch=_git("rev-parse", "--abbrev-ref", "HEAD"),
               protocol="docs/program/27_Missing_Source_V2_Protocol.md (approved 21 Dec 2026, amended A1-A3 22 Dec 2026)",
               approval="user, 22 Dec 2026: \"Approve freeze\" (relayed from the main session)", switch=SWITCH,
               files={f: file_sha(f) for f in frozen_files()},
               fixed_documents={f: file_sha(f) for f in FIXED_DOCUMENTS},
               seeds=dict(SEED_OF), python=platform.python_version(), libraries=libs,
               recorded=time.strftime("%Y-%m-%d %H:%M:%S"))
    FREEZE.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(res["commit"], len(res["files"]), "files", libs)


def generation_plan(split: str, freeze: dict | None, code_changed: bool, dirty: bool, idcheck: dict | None,
                    go: dict | None, exists) -> list[tuple[str, int]]:
    """The (name, seed) pairs still to generate for a split, after every precondition of section 8 steps 4-6."""
    from eval.msv2_seeds import HELD_OUT, SEED_OF, VALIDATION
    assert split in ("val", "heldout"), split
    assert freeze is not None, "no freeze record: validation and held-out data are generated only after the freeze"
    assert not code_changed, "code under washeej/ or eval/ differs from the freeze commit"
    assert not dirty, "there are uncommitted changes under washeej/ or eval/"
    assert idcheck is not None and idcheck.get("identical") is True and idcheck.get("frozen_commit") == freeze["commit"], \
        "no identical generator identity check at the freeze commit"
    if split == "heldout":
        assert go is not None and go.get("go") is True, "held-out data are generated only after a validation go"
    names = VALIDATION if split == "val" else HELD_OUT
    return [(n, SEED_OF[n]) for n in names if not exists(n)]


def generator_command(name: str, seed: int) -> list[str]:
    """The frozen v3.1 generator with its defaults (val2's settings, checked by a test); only name and seed are given."""
    return [sys.executable, "-m", GENERATOR, name, "--seed", str(seed)]


def main_idcheck(args) -> None:
    """Generator identity check at the freeze commit: val1 regenerated under ID_NAME with its own seed, every table and
    meta file compared with val1's (each folder's name masked). Recorded once."""
    from eval import s4_agent as S
    freeze = _read(FREEZE)
    assert freeze is not None, "the identity check runs only after the freeze"
    changed, dirty = code_since_freeze(freeze)
    assert not changed and not dirty, "code under washeej/ or eval/ differs from the freeze commit"
    assert not IDCHECK.exists(), "the identity check is recorded once"
    root = config.SYNTH
    assert not (root / ID_NAME).exists(), f"{ID_NAME} exists: the check regenerates it now"
    seed = json.loads((root / ID_SOURCE / "meta" / "v3_config.json").read_text(encoding="utf-8"))["seed"]
    subprocess.run(generator_command(ID_NAME, seed), cwd=config.ROOT, check=True)
    res = dict(label=config.SYNTHETIC_LABEL, frozen_commit=freeze["commit"], source=ID_SOURCE, regenerated=ID_NAME, seed=seed,
               **S.compare_tables(root / ID_SOURCE, root / ID_NAME, ID_SOURCE, ID_NAME))
    meta = {}
    for p in sorted((root / ID_SOURCE / "meta").glob("*.json")):
        x = json.loads(p.read_text(encoding="utf-8").replace(ID_SOURCE, "<NAME>"))
        y = json.loads((root / ID_NAME / "meta" / p.name).read_text(encoding="utf-8").replace(ID_NAME, "<NAME>"))
        meta[p.name] = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k)) if isinstance(x, dict) else (x != y)
    res["meta_fields_that_differ"] = meta
    res["identical"] = not res["differ"] and not res["only_in_one"]
    IDCHECK.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "label"}, indent=1))


def main_generate(args) -> None:
    """Generate one split's datasets (an existing one is never regenerated), then record each one's seed, settings check
    against val2 and file hashes. Prints names and counts only; no content of the new data is read or shown."""
    import hashlib
    freeze = _read(FREEZE)
    changed, dirty = code_since_freeze(freeze)
    plan = generation_plan(args.split, freeze, changed, dirty, _read(IDCHECK), _read(VALIDATION_GO),
                           lambda n: (config.SYNTH / n).exists())
    for name, seed in plan:
        subprocess.run(generator_command(name, seed), cwd=config.ROOT, check=True)
        print("generated", name, seed, flush=True)
    from eval.msv2_seeds import HELD_OUT, SEED_OF, VALIDATION
    names = VALIDATION if args.split == "val" else HELD_OUT
    ref = json.loads((config.SYNTH / "team_v41_central_val2" / "meta" / "v3_config.json").read_text(encoding="utf-8"))
    res = dict(label=config.SYNTHETIC_LABEL, split=args.split, frozen_commit=freeze["commit"], generated_now=[n for n, _ in plan],
               datasets={})
    for name in names:
        d = config.SYNTH / name
        cfg = json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        assert cfg.get("seed") == SEED_OF[name], (name, cfg.get("seed"))
        files = {str(f.relative_to(d)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                 for f in sorted(d.rglob("*")) if f.is_file()}
        res["datasets"][name] = dict(seed=SEED_OF[name], settings_differ_from_val2=sorted(
            k for k in set(cfg) | set(ref) if cfg.get(k) != ref.get(k)), files=files)
        print(name, SEED_OF[name], "differs from val2 in:", res["datasets"][name]["settings_differ_from_val2"], len(files), "files")
    (OUT / f"msv2_data_{args.split}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record")
    b = sub.add_parser("bounds")
    b.add_argument("--dataset", required=True)
    sub.add_parser("bounds-summary")
    c = sub.add_parser("cases")
    c.add_argument("--dataset", required=True)
    c.add_argument("--v2", choices=("on", "off"), required=True)
    c.add_argument("--s4", choices=tuple(S4_SETTINGS), required=True)
    k = sub.add_parser("complete")
    k.add_argument("--dataset", required=True)
    j = sub.add_parser("judge")
    j.add_argument("--split", default="dev")
    j.add_argument("--s4", choices=tuple(S4_SETTINGS), required=True)
    u = sub.add_parser("audit")
    u.add_argument("--dataset", required=True)
    u.add_argument("--sources", nargs="+")
    sub.add_parser("freeze")
    sub.add_parser("idcheck")
    g = sub.add_parser("generate")
    g.add_argument("--split", choices=("val", "heldout"), required=True)
    args = ap.parse_args()
    {"record": main_record, "bounds": main_bounds, "bounds-summary": main_summary, "cases": main_cases,
     "complete": main_complete, "judge": main_judge, "audit": main_audit,
     "freeze": main_freeze, "idcheck": main_idcheck, "generate": main_generate}[args.cmd](args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

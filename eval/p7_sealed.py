"""Program Phase 7: SEALED TEST of the frozen E2 candidate (C4 after-onset). SYNTHETIC DATA ONLY. Scored ONCE.

  python -m eval.p7_sealed fingerprint   hashes every test dataset (before any score); writes 24_Phase7_sealed_fingerprint.json
  python -m eval.p7_sealed score         ONCE; refuses to rerun; writes data_intelligence/p7_sealed.json
  python -m eval.p7_sealed report        writes deliverables/data_intelligence/24_Phase7_Sealed_Test_Results.md

Fixed before any test data were read (committed with this file):
- Banks A-D: the frozen per-bank C4 (22_Phase7_frozen_C4.json), unchanged, added to today's engine (S0). Decision rules as
  protocol 20 section 8 (central, banks A-D pooled): gain >= 3 points with the interval above 0; stress-set false positives
  within S0 + 0.5 points in every bank; at least half the gain kept without whole-payer indicators.
- Bank E (unseen schema, a fifth population, protocol section 6): detection scored on its public/ tables and event tables,
  which do not depend on mapping. No bank-E model exists, so bank E uses BANK A's frozen C4 (bank A delivers the same set
  of sources). Reported separately; NOT part of the pooled decision.
- Bank E mapping: canon.mapping.propose on its central delivery files (seeds 1-4): share auto-mapped correctly, sent to a
  person, silent wrong mappings (auto but wrong), critical fields auto-mapped; then, with a person's answers (the delivery
  key), money in reconciled against the monthly table.
- Test-only decliner variants (unseen shapes, severity, combined pathways) reported by group.
"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np
import pandas as pd

from canon import mapping as M
from canon.catalogue import FIELDS
from eval import p6_dq_v4 as DQ
from eval import p7_dev as D
from eval import p7_harness as H
from eval import p7_report as R
from eval import p7_validate as V
from washeej import config

DOC = config.ROOT / "deliverables" / "data_intelligence"
FP_PATH = DOC / "24_Phase7_sealed_fingerprint.json"
RESULT = config.RESULTS / "data_intelligence" / "p7_sealed.json"
PARTIAL = config.RESULTS / "data_intelligence" / "p7_sealed_partial.json"
BASE = config.RESULTS / "data_intelligence" / "p7_sealed_baselines.json"
TEST_SEEDS = (1, 2, 3, 4)
ALL_BANKS = ("a", "b", "c", "d", "e")
FP_SLACK_N = 0.005   # protocol 20: S0 + 0.5 points


def names() -> list[str]:
    return [f"p6v4_{b}_{r}_test{i}" for b in ALL_BANKS for r in D.REGIMES for i in TEST_SEEDS]


def fingerprint() -> None:
    if FP_PATH.exists():
        raise SystemExit("fingerprint exists")
    out = {}
    for n in names():
        d = config.SYNTH / n
        h = hashlib.sha256()
        for p in ("hidden/v3_truth_hidden.parquet", "public/monthly.parquet", "events/coverage.parquet"):
            h.update((d / p).read_bytes())
        out[n] = h.hexdigest()
    FP_PATH.write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, note="sha256 of hidden truth + public monthly + coverage, "
                                       "taken before any score", datasets=out), indent=1), encoding="utf-8")
    print("fingerprinted", len(out))


def build_and_engine(workers: int = 3) -> None:
    from concurrent.futures import ProcessPoolExecutor

    from eval import early_eval as E
    from eval import p7_release as PR
    for n in names():
        if not (config.SYNTH / PR.fr(n) / "meta" / "first_release.json").exists():
            H.first_release(config.SYNTH / n, config.SYNTH / PR.fr(n))
    todo = [PR.fr(n) for n in names() if not E.cache_ready(PR.fr(n))]
    with ProcessPoolExecutor(workers) as ex:
        for n in ex.map(PR._score, todo):
            print("scored", n, flush=True)


def variants(b: str, r: str, s0: pd.DataFrame, added: pd.DataFrame) -> dict:
    """Detected within 60 days by decliner variant group (test-only variants)."""
    truth = D.pool(b, r, "truth")
    out = {}
    for label, fl in (("S0", s0), ("added", added)):
        o = D.E.customer_outcomes(fl.drop_duplicates(), truth, D.E.GROUPS["v4"], None, snapshot_day=H.ASSESS_DAY[b], window_before=D.WINDOW)
        d = o[o.role == "decline"].merge(truth[["customer_id", "variant"]], on="customer_id", how="left")
        v = d.variant.fillna("")
        groups = {"unseen shape": v.str.contains("two_phase|logistic_late"), "combined pathways": v.str.contains("P01+P07", regex=False),
                  "standard": ~v.str.contains(r"two_phase|logistic_late|P01\+P07")}
        out[label] = {g: [int((d.lead_days[m] >= -60).sum()), int(m.sum())] for g, m in groups.items()}
    return out


def mapping_e() -> dict:
    res = {}
    for i in TEST_SEEDS:
        n = f"p6v4_e_central_test{i}"
        d = config.SYNTH / n
        key = json.loads((d / "hidden" / "delivery_mapping_hidden.json").read_text(encoding="utf-8"))["key"]
        r = dict(fields=0, auto=0, auto_correct=0, confirm=0, unmapped=0, truth=0, wrong_auto=[], critical_auto=[])
        canon = {}
        for tbl, answers in key.items():
            df = pd.read_parquet(d / "delivery" / f"{tbl}.parquet")
            props = M.propose(df, bank="e")                     # unseen schema: no table hint
            for p in props:
                exp = answers.get(p.source_field, [None])[0]
                r["fields"] += 1
                r[p.status] = r.get(p.status, 0) + 1
                if p.status == "auto":
                    if p.canonical == exp:
                        r["auto_correct"] += 1
                    else:
                        r["wrong_auto"].append([p.source_field, p.canonical, exp])
                    if p.canonical and FIELDS[p.canonical].criticality == "critical":
                        r["critical_auto"].append(p.source_field)
            mp = M.confirm(props, {f: (v[0], v[1]) for f, v in answers.items() if v[0]}, bank="e", version="sealed-1")
            canon[tbl] = M.dedupe(M.apply(mp, df))[0]
        got = DQ._money_in(M.attach_customer(canon["mouvements"], canon["accounts"]) if "accounts" in canon else canon["mouvements"])
        mo = pd.read_parquet(d / "public" / "monthly.parquet").merge(pd.read_parquet(d / "public" / "data_coverage.parquet"), on=["customer_id", "month"])
        mo = mo[mo.status == "received"].set_index(["customer_id", "month"]).inflow_amount
        got.index.names = mo.index.names
        diff = (got.reindex(mo.index).fillna(0) - mo).abs()
        r |= dict(customer_months=int(len(mo)), months_off_by_more_than_1_sar=int((diff > 1).sum()), max_abs_diff_sar=round(float(diff.max()), 2))
        res[n] = r
    return res


def score() -> None:
    if RESULT.exists():
        raise SystemExit("sealed test already scored; never rerun")
    spec = json.loads(V.SPEC_PATH.read_text(encoding="utf-8"))
    D.SPLIT, D.SEEDS = "test", TEST_SEEDS
    res = dict(label=config.SYNTHETIC_LABEL, spec_sha256=V.sha(V.SPEC_PATH.relative_to(config.ROOT)),
               fingerprint_sha256=V.sha(FP_PATH.relative_to(config.ROOT)), datasets="p7fr_p6v4_<bank>_<regime>_test1-4 (seeds 83001-83004)",
               banks={})
    for b in ALL_BANKS:
        sb = "a" if b == "e" else b
        rb = {"S0": {}, "spec_bank": sb}
        s0 = {r: D.load_flags(b, r, "WASHEEJ warning") for r in D.REGIMES}
        for r in D.REGIMES:
            rb["S0"][r] = D.evaluate(s0[r], b, r, detail=(r == "central"))
        for name in V.FORMS:
            s = spec["banks"][sb][name]
            rb[name] = dict(question="E2", horizon=None, threshold=s["threshold"])
            for r in D.REGIMES:
                own = pd.concat([V.spec_fires(s, D.load(b, r, i)["f"]) for i in D.SEEDS], ignore_index=True)
                added = pd.concat([s0[r], own], ignore_index=True)
                rb[name][r] = dict(added=D.evaluate(added, b, r, detail=(r == "central")), standalone=D.evaluate(own, b, r))
                if r == "central" and name == V.FORMS[0]:
                    rb[name][r]["variants"] = variants(b, r, s0[r], added)
                    rb[name][r]["false_alerts_added"] = D.false_alerts_per_100(added, b, r)
            print(b, name, "det60", rb[name]["central"]["added"]["det60"]["k"], "vs S0", rb["S0"]["central"]["det60"]["k"],
                  "| stress FP", rb[name]["central"]["added"]["stress_fp"]["k"], "vs", rb["S0"]["central"]["stress_fp"]["k"], flush=True)
        rb["S0"]["central"]["false_alerts"] = D.false_alerts_per_100(s0["central"], b, "central")
        res["banks"][b] = rb
        PARTIAL.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res["decision_A_to_D"] = {k: (bool(v) if isinstance(v, np.bool_) else v) for k, v in R.decide(res, V.FORMS[0]).items()}
    res["mapping_bank_e"] = mapping_e()
    RESULT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("decision", json.dumps(res["decision_A_to_D"], default=str))


def baselines() -> None:
    """Fixed-rule baselines on the test copies (protocol 20: reported beside every figure). No fitting, no thresholds.
    Computed AFTER the sealed decision and not part of it; never touches p7_sealed.json."""
    if not RESULT.exists():
        raise SystemExit("score first")
    D.SPLIT, D.SEEDS = "test", TEST_SEEDS
    out = dict(label=config.SYNTHETIC_LABEL, note="computed after the sealed decision; not part of it", banks={})
    for b in ALL_BANKS:
        rb = {s: D.evaluate(D.load_flags(b, "central", s), b, "central") for s in D.BASELINES}
        g = pd.concat([D.gregorian_fires(b, "central", i) for i in D.SEEDS], ignore_index=True)
        rb["B2 Gregorian-only"] = D.evaluate(g, b, "central")
        out["banks"][b] = rb
        print(b, {k: (x["det60"]["k"], x["stress_fp"]["k"]) for k, x in rb.items()}, flush=True)
    BASE.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def report() -> None:
    v = json.loads(RESULT.read_text(encoding="utf-8"))
    d = R.decide(v, V.FORMS[0])
    out = [f"""# Program Phase 7: sealed test of the frozen E2 candidate (C4 after-onset)

**SYNTHETIC DATA ONLY.** Generator-only result: no domain review and no pilot data (D-6, D-7). Nothing here is a real-world
performance claim. Scored **once** by `python -m eval.p7_sealed score`. Datasets: {v['datasets']}, first-release copies,
fingerprinted before scoring (`24_Phase7_sealed_fingerprint.json`). Frozen file sha256 `{v['spec_sha256'][:16]}...`.
The test split has its own calendar and test-only decliner variants (unseen shapes, severity, combined pathways).
Question E2: **detection within 60 days after onset. This is not early warning.**

## 1. Decision rules (central, banks A-D pooled)
"""]
    out.append(R.table(["Rule", "Result"], [
        ["Detected within 60 days: S0 -> S0 + C4", f"{R.kn(d['base'])} -> {R.kn(d['cand'])}"],
        ["Gain (95% interval)", f"{100 * d['gain']['rate']:.1f} pts [{100 * d['gain']['ci95'][0]:.1f}, {100 * d['gain']['ci95'][1]:.1f}]"],
        ["1. Gain at least 3 points, interval above 0", "met" if d["gain_rule"] else "**not met**"],
        ["2. Stress-set false positives within S0 + 0.5 points in every bank", "met" if d["fp_rule"] else "**not met**"],
        ["3. At least half the gain kept without whole-payer indicators", "met" if d["ablation_rule"] else "**not met**"],
        ["**Sealed-test reading**", "**passes**" if d["passes"] else "**fails**"]]))
    out.append("\n## 2. By bank (central; bank E reported apart, scored with bank A's frozen C4)\n")
    rows = []
    for b in ALL_BANKS:
        s0, c = v["banks"][b]["S0"]["central"], v["banks"][b][V.FORMS[0]]["central"]["added"]
        ab = v["banks"][b][V.FORMS[1]]["central"]["added"]
        dk, dn = c["stress_fp"]["k"] - s0["stress_fp"]["k"], c["stress_fp"]["n"]
        rows.append([b.upper(), R.kn(s0["det60"]), R.kn(c["det60"]), R.kn(ab["det60"]), R.pct(s0["stress_fp"]), R.pct(c["stress_fp"]),
                     f"+{dk} of {dn} ({100 * (c['stress_fp']['k'] / dn - s0['stress_fp']['k'] / s0['stress_fp']['n']):+.3f} pts)",
                     f"{R.pct(s0['early60'])} -> {R.pct(c['early60'])}"])
    out.append(R.table(["Bank", "S0 detected within 60 d", "S0 + C4", "S0 + C4 without whole-payer", "stress-set FP S0", "S0 + C4",
                        "FP change (exact)", "early 60 d"], rows))
    if BASE.exists():
        bs = json.loads(BASE.read_text(encoding="utf-8"))
        out.append("\n### Baselines on the same test copies (central; computed after the sealed decision, not part of it)\n")
        rows = []
        for b in ALL_BANKS:
            for s, x in bs["banks"][b].items():
                rows.append([b.upper(), s, R.kn(x["det60"]), R.pct(x["stress_fp"]), R.pct(x["early60"]), R.pct(x["chance"]["early60"])])
        out.append(R.table(["Bank", "Baseline", "detected within 60 d", "stress-set FP", "early 60 d", "chance early 60"], rows))
        out.append("\nThe baselines detect more decliners than S0 + C4, but only by warning 76% to 99.6% of stress-set customers "
                   "(healthy and recovering), against 19% to 59% for S0 + C4. Lag-12 is the monthly analogue of lag-52.\n")
    out.append("\n## 3. Regimes (pooled A-D, detected within 60 days)\n")
    out.append(R.table(["Form", "pessimistic", "central", "favourable"], [
        [n] + [f"{R.kn(R.pooled(v, 'S0', 'det60', None, r))} -> {R.kn(R.pooled(v, n, 'det60', 'added', r))}" for r in D.REGIMES] for n in V.FORMS]))
    out.append("\n## 4. Test-only decliner variants (central, banks A-D pooled, detected within 60 days)\n")
    rows = []
    for g in ("standard", "unseen shape", "combined pathways"):
        s = [sum(v["banks"][b][V.FORMS[0]]["central"]["variants"]["S0"][g][j] for b in R.BANKS) for j in (0, 1)]
        a = [sum(v["banks"][b][V.FORMS[0]]["central"]["variants"]["added"][g][j] for b in R.BANKS) for j in (0, 1)]
        rows.append([g, f"{s[0]}/{s[1]}", f"{a[0]}/{a[1]}"])
    out.append(R.table(["Variant group", "S0", "S0 + C4"], rows))
    out.append("\nGroups can overlap (a combined pathway may also have an unseen shape).\n")
    out.append("\n## 5. Bank E mapping (unseen schema, central delivery files)\n")
    rows = [[n, m["fields"], m["auto"], m["auto_correct"], m.get("confirm", 0), m.get("unmapped", 0), len(m["wrong_auto"]), len(m["critical_auto"]),
             f"{m['months_off_by_more_than_1_sar']} of {m['customer_months']}"] for n, m in v["mapping_bank_e"].items()]
    out.append(R.table(["Dataset", "Source fields", "Auto-mapped", "Auto and correct", "Sent to a person", "Unmapped",
                        "Silent wrong (auto, wrong)", "Critical auto-mapped", "Money-in months off > 1 SAR after a person's answers"], rows))
    out.append("\n## 6. What this does and does not mean\n")
    over = []
    for b in ALL_BANKS:
        s0, c = v["banks"][b]["S0"]["central"]["stress_fp"], v["banks"][b][V.FORMS[0]]["central"]["added"]["stress_fp"]
        lim = int(s0["k"] + FP_SLACK_N * s0["n"])
        if c["k"] > lim:
            over.append(f"bank {b.upper()} {c['k'] - s0['k']} more stress-set customers warned, limit {lim - s0['k']} "
                        f"({c['k'] - lim} over)")
    if d["passes"]:
        out.append("- A pass recommends only an integration **proposal**: it needs your approval, keeps the evidence gate and human "
                   "review, shows no probability (D-2), and needs event-level data from the bank and an event-level evidence tool.\n")
    else:
        out.append("- **The frozen C4 fails the sealed test under the pre-registered rules.** It is not recommended for integration. "
                   "The rules are not changed after the fact, and the threshold is not retuned on test data.\n")
    if over:
        out.append("- False-positive limit exceeded (exact counts, central): " + "; ".join(over) + ". Bank E is reported apart "
                   "and is not part of the decision.\n")
    out.append("- The detection gain itself held: rules 1 and 3 are met. The failure is the false-positive cost. Every threshold "
               "was set at S0 + 0.5 points on development data, so each bank's false-positive rule was close to a coin flip on new "
               "seeds (flagged as a risk in documents 21 and 23).\n"
               "- Data quality: the loader reported 'warn' for all 60 test datasets. The warnings match validation (payroll employees "
               "at most the employee count; workbook sentiment), plus one new to the test split: event dates inside the data "
               "window. No dataset failed.\n"
               "- Bank E mapping: **the automatic mapper recognised 0 of 8 fields on the unseen schema.** It proposed 2 for a "
               "person to confirm and left 6 unmapped, so a person had to supply every field. The reconciliation (money in matched "
               "the monthly table in every customer-month, within 1 SAR) only shows the data were right after those answers.\n"
               "- Generator-only: the same generator made development, validation and test data, so its assumptions (how decliners "
               "lose payers, how events appear) are not tested by this pass.\n"
               "- Early warning (E1): no candidate passed development; today's engine is kept.\n"
               "- The sealed seeds are now used up. Never rerun `p7_sealed score`.\n")
    (DOC / "24_Phase7_Sealed_Test_Results.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("written 24_Phase7_Sealed_Test_Results.md")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"fingerprint": fingerprint, "engine": build_and_engine, "score": score, "baselines": baselines, "report": report}[sys.argv[1]]()

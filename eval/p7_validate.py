"""Program Phase 7: freeze the development-passing candidate (C4 after-onset) and score it ONCE on validation.
SYNTHETIC DATA ONLY. Protocol 20 section 6: validation takes frozen candidates only, at most 3 scored versions.

  python -m eval.p7_validate freeze      writes deliverables/data_intelligence/22_Phase7_frozen_C4.json (development data only)
  python -m eval.p7_validate validate    version 1 of 3; refuses to run twice; writes data_intelligence/p7_validation.json
  python -m eval.p7_validate report      writes deliverables/data_intelligence/23_Phase7_Validation_Results.md

Freeze (Phase 5 precedent, eval/phase4_after_onset.build_spec): the model and the evidence (98th percentile) thresholds are
fitted on all three CENTRAL development seeds; the warning threshold is the out-of-fold development threshold already in
p7_dev.json. Nothing is fitted or tuned on validation.
"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np
import pandas as pd

from eval import p7_dev as D
from eval import p7_report as R
from eval import phase4_candidates as P4
from washeej import config

DOC = config.ROOT / "deliverables" / "data_intelligence"
SPEC_PATH = DOC / "22_Phase7_frozen_C4.json"
RESULT = config.RESULTS / "data_intelligence" / "p7_validation.json"
FORMS = ("C4 after-onset", "C4 after-onset without whole-payer and renewals")
CODE = ("eval/p7_dev.py", "eval/p7_harness.py", "eval/p7_validate.py", "eval/event_features.py", "eval/phase4_candidates.py",
        "eval/early_eval.py")
VERSION = 1


def sha(path) -> str:
    return hashlib.sha256((config.ROOT / path).read_bytes()).hexdigest()


def freeze() -> None:
    if SPEC_PATH.exists():
        raise SystemExit(f"{SPEC_PATH.name} exists: the candidate is frozen; do not refit")
    assert D.SPLIT == "dev"
    dev = json.loads((config.RESULTS / "data_intelligence" / "p7_dev.json").read_text(encoding="utf-8"))
    spec = dict(label=config.SYNTHETIC_LABEL, protocol="20_Phase7_Protocol.md", question="E2 (detection within 60 days after onset; "
                "NOT early warning)", trained_on="central development seeds 81001-81003 (p6v4_<bank>_central_dev1-3, first-release)",
                labels="recorded (Phase 5 form)", suppression_months=3, code_sha256={p: sha(p) for p in CODE}, banks={})
    for b in D.BANKS:
        plan = D.systems_for_bank(b)
        spec["banks"][b] = {}
        for name in FORMS:
            _, cols, tgt, _, _ = plan[name]
            tr = pd.concat([tgt(D.load(b, "central", i)["f"]) for i in D.SEEDS], ignore_index=True)
            m = P4.make("lr").fit(P4.matrix(tr, cols), tr.y)
            sc, lr = m.steps[0][1], m.steps[1][1]
            cit = P4.thresholds(tr, [c for c in cols if c not in P4.EXPLAINS], 0.98)
            d = dev["banks"][b][name]
            spec["banks"][b][name] = dict(columns=cols, mean=sc.mean_.tolist(), scale=sc.scale_.tolist(), coef=lr.coef_[0].tolist(),
                                          intercept=float(lr.intercept_[0]), threshold=d["threshold"],
                                          citable={k: float(v) for k, v in cit.items()},
                                          development_expectation=dict(note="out-of-fold development, central; not a validation result",
                                                                       S0_det60=dev["banks"][b]["S0"]["central"]["det60"],
                                                                       added_det60=d["central"]["added"]["det60"],
                                                                       S0_stress_fp=dev["banks"][b]["S0"]["central"]["stress_fp"],
                                                                       added_stress_fp=d["central"]["added"]["stress_fp"]))
    SPEC_PATH.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    print("frozen", SPEC_PATH, sha(SPEC_PATH.relative_to(config.ROOT)))


def spec_fires(s: dict, f: pd.DataFrame) -> pd.DataFrame:
    """Apply the frozen numbers. No fitting here."""
    X = P4.matrix(f, s["columns"]).to_numpy(dtype=float)
    p = 1 / (1 + np.exp(-(((X - np.array(s["mean"])) / np.array(s["scale"])) @ np.array(s["coef"]) + s["intercept"])))
    ok = f.received.to_numpy(dtype=bool) & (p >= s["threshold"]) & P4.citable_mask(f, s["citable"])
    return P4.suppress3(f.loc[ok, ["customer_id", "month"]])


def validate() -> None:
    if RESULT.exists():
        raise SystemExit("validation already scored (version 1 of 3 used); never rerun")
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    D.SPLIT = "val"
    res = dict(label=config.SYNTHETIC_LABEL, version=f"{VERSION} of 3", spec_sha256=sha(SPEC_PATH.relative_to(config.ROOT)),
               datasets="p7fr_p6v4_<bank>_<regime>_val1-3 (seeds 82001-82003)", banks={})
    for b in D.BANKS:
        rb = {"S0": {}}
        s0 = {r: D.load_flags(b, r, "WASHEEJ warning") for r in D.REGIMES}
        for r in D.REGIMES:
            rb["S0"][r] = D.evaluate(s0[r], b, r, detail=(r == "central"))
        for name in FORMS:
            s = spec["banks"][b][name]
            rb[name] = dict(question="E2", horizon=None, threshold=s["threshold"])
            for r in D.REGIMES:
                own = pd.concat([spec_fires(s, D.load(b, r, i)["f"]) for i in D.SEEDS], ignore_index=True)
                rb[name][r] = dict(added=D.evaluate(pd.concat([s0[r], own], ignore_index=True), b, r, detail=(r == "central")),
                                   standalone=D.evaluate(own, b, r))
            rb[name]["central"]["false_alerts_added"] = D.false_alerts_per_100(pd.concat([s0["central"], pd.concat(
                [spec_fires(s, D.load(b, "central", i)["f"]) for i in D.SEEDS])], ignore_index=True), b, "central")
            print(b, name, "det60", rb[name]["central"]["added"]["det60"]["k"], "vs S0", rb["S0"]["central"]["det60"]["k"],
                  "| stress FP", rb[name]["central"]["added"]["stress_fp"]["k"], "vs", rb["S0"]["central"]["stress_fp"]["k"], flush=True)
        rb["S0"]["central"]["false_alerts"] = D.false_alerts_per_100(s0["central"], b, "central")
        res["banks"][b] = rb
    res["decision"] = {k: (v if not isinstance(v, (np.bool_,)) else bool(v)) for k, v in R.decide(res, FORMS[0]).items()}
    RESULT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("decision", json.dumps(res["decision"], default=str))


BASE = config.RESULTS / "data_intelligence" / "p7_validation_baselines.json"


def baselines() -> None:
    """Fixed-rule baselines on the validation copies (protocol 20: reported beside every figure). No fitting, no thresholds,
    no candidate scored. Computed AFTER the validation decision and not part of it; never touches p7_validation.json."""
    if not RESULT.exists():
        raise SystemExit("validate first")
    D.SPLIT = "val"
    out = dict(label=config.SYNTHETIC_LABEL, note="computed after the validation decision; not part of it", banks={})
    for b in D.BANKS:
        rb = {s: D.evaluate(D.load_flags(b, "central", s), b, "central") for s in D.BASELINES}
        g = pd.concat([D.gregorian_fires(b, "central", i) for i in D.SEEDS], ignore_index=True)
        rb["B2 Gregorian-only"] = D.evaluate(g, b, "central")
        out["banks"][b] = rb
        print(b, {k: (x["det60"]["k"], x["stress_fp"]["k"]) for k, x in rb.items()}, flush=True)
    BASE.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def baseline_section(v: dict, base_path, banks) -> list[str]:
    if not base_path.exists():
        return []
    bs = json.loads(base_path.read_text(encoding="utf-8"))
    rows, fp = [], []
    for b in banks:
        rows.append([b.upper(), "S0 + C4", R.kn(v["banks"][b][FORMS[0]]["central"]["added"]["det60"]),
                     R.pct(v["banks"][b][FORMS[0]]["central"]["added"]["stress_fp"]), "", ""])
        for s, x in bs["banks"][b].items():
            rows.append([b.upper(), s, R.kn(x["det60"]), R.pct(x["stress_fp"]), R.pct(x["early60"]), R.pct(x["chance"]["early60"])])
            fp.append(x["stress_fp"]["rate"])
    return ["\n### Baselines on the same copies (central; computed after the decision, not part of it)\n",
            R.table(["Bank", "System", "detected within 60 d", "stress-set FP", "early 60 d", "chance early 60"], rows),
            f"\nThe baselines warn {100 * min(fp):.0f}% to {100 * max(fp):.1f}% of stress-set customers (healthy and recovering). "
            "Lag-12 is the monthly analogue of lag-52.\n"]


def report() -> None:
    v = json.loads(RESULT.read_text(encoding="utf-8"))
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    d = R.decide(v, FORMS[0])
    out = [f"""# Program Phase 7: validation result for the frozen E2 candidate (C4 after-onset)

**SYNTHETIC DATA ONLY.** Generator-only result: no domain review and no pilot data (D-6, D-7), so nothing here is a
real-world performance claim. Validation version **{v['version']}**, scored once by `python -m eval.p7_validate validate` with the
frozen file `22_Phase7_frozen_C4.json` (sha256 `{v['spec_sha256'][:16]}...`). Datasets: {v['datasets']}, first-release copies.
Question E2: **detection within 60 days after onset. This is not early warning.** Early warning (E1) had no candidate
pass on development, so today's engine is kept for it (`21` section 10).

## 1. Decision rules (protocol 20 section 8; central, banks A-D pooled)
"""]
    out.append(R.table(["Rule", "Result"], [
        ["Detected within 60 days: S0 -> S0 + C4", f"{R.kn(d['base'])} -> {R.kn(d['cand'])}"],
        ["Gain (95% interval)", f"{100 * d['gain']['rate']:.1f} pts [{100 * d['gain']['ci95'][0]:.1f}, {100 * d['gain']['ci95'][1]:.1f}]"],
        ["1. Gain at least 3 points, interval above 0", "met" if d["gain_rule"] else "**not met**"],
        ["2. Stress-set false positives within S0 + 0.5 points in every bank", "met" if d["fp_rule"] else "**not met**"],
        ["3. At least half the gain kept without whole-payer indicators", "met" if d["ablation_rule"] else "**not met**"],
        ["**Validation reading**", "**passes**" if d["passes"] else "**fails**"]]))
    out.append("\n## 2. By bank (central)\n")
    rows = []
    for b in D.BANKS:
        s0, c = v["banks"][b]["S0"]["central"], v["banks"][b][FORMS[0]]["central"]["added"]
        ab = v["banks"][b][FORMS[1]]["central"]["added"]
        e = spec["banks"][b][FORMS[0]]["development_expectation"]
        rows.append([b.upper(), R.kn(s0["det60"]), R.kn(c["det60"]), R.kn(ab["det60"]), f"{R.kn(e['S0_det60'])} -> {R.kn(e['added_det60'])}",
                     R.pct(s0["stress_fp"]), R.pct(c["stress_fp"]),
                     f"{100 * (c['stress_fp']['rate'] - s0['stress_fp']['rate']):+.2f} pts"])
    out.append(R.table(["Bank", "S0 detected within 60 d", "S0 + C4", "S0 + C4 without whole-payer", "Development (S0 -> S0 + C4)",
                        "stress-set FP S0", "stress-set FP S0 + C4", "FP change"], rows))
    out += baseline_section(v, BASE, D.BANKS)
    out.append("\n## 3. Regimes (pooled A-D, detected within 60 days)\n")
    out.append(R.table(["Form", "pessimistic", "central", "favourable"], [
        [n] + [f"{R.kn(R.pooled(v, 'S0', 'det60', None, r))} -> {R.kn(R.pooled(v, n, 'det60', 'added', r))}" for r in D.REGIMES] for n in FORMS]))
    out.append("\n## 4. Early warning unchanged and other figures (central)\n")
    rows = []
    for b in D.BANKS:
        s0, c = v["banks"][b]["S0"]["central"], v["banks"][b][FORMS[0]]["central"]["added"]
        fa_s, fa_c = v["banks"][b]["S0"]["central"]["false_alerts"], v["banks"][b][FORMS[0]]["central"]["false_alerts_added"]
        rows.append([b.upper(), f"{R.pct(s0['early60'])} -> {R.pct(c['early60'])}", R.pct(s0["chance"]["early60"]),
                     f"{R.pct(s0['precision'])} -> {R.pct(c['precision'])}", f"{fa_s['per_100']} -> {fa_c['per_100']}"])
    out.append(R.table(["Bank", "early 60 d S0 -> S0 + C4", "chance early 60 (S0)", "precision", "false alerts per 100 stress-set customer-months"], rows))
    out.append("\n## 5. What this does and does not mean\n")
    for b in D.BANKS:
        s, c = v["banks"][b]["S0"]["central"]["stress_fp"], v["banks"][b][FORMS[0]]["central"]["added"]["stress_fp"]
        room = int(np.floor(0.005 * c["n"] + 1e-9)) - (c["k"] - s["k"])
        if room <= 1:
            out.append(f"- **Narrow margin, bank {b.upper()}:** {c['k'] - s['k']} more stress-set customers warned of {c['n']} "
                       f"({100 * (c['k'] / c['n'] - s['k'] / s['n']):.3f} points, exact counts); {room + 1} more would have broken rule 2.\n")
    out.append("- A pass recommends only an integration **proposal**, which needs your approval, keeps the evidence gate and human "
               "review, and shows no probability (D-2). It needs event-level data from the bank and an event-level evidence tool.\n"
               "- The result is generator-only. The generator decides how decliners lose payers and how events appear; a real bank's "
               "data may differ.\n"
               "- C4 mostly adds later catches, not earlier ones; it is detection after onset.\n"
               "- The sealed test (seeds 83001-83004, with bank E) is generated only if you approve it, and is scored once.\n")
    (DOC / "23_Phase7_Validation_Results.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("written 23_Phase7_Validation_Results.md")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"freeze": freeze, "validate": validate, "baselines": baselines, "report": report}[sys.argv[1]]()

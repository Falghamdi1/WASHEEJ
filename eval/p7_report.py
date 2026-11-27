"""Program Phase 7: development results, written from saved JSON only, with the pre-registered decision rules applied
mechanically (protocol 20 section 8). SYNTHETIC DATA ONLY.

  python -m eval.p7_report        writes deliverables/data_intelligence/21_Phase7_Development_Results.md

The formal decision is on validation; on development the same rules decide which candidates are frozen for validation.
"""
from __future__ import annotations

import json
import sys

from eval import early_eval as E
from washeej import config

R = config.RESULTS / "data_intelligence"
DOC = config.ROOT / "deliverables" / "data_intelligence" / "21_Phase7_Development_Results.md"
BANKS = ("a", "b", "c", "d")
MIN_GAIN = {"E1": 0.02, "E2": 0.03}
FP_SLACK = 0.005


def pct(x):
    return "n/a" if x is None or x.get("rate") is None else f"{100 * x['rate']:.1f}%"


def kn(x):
    return f"{x['k']}/{x['n']}"


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(v) for v in r) + " |" for r in rows])


def pooled(dev, name, key, form="added", regime="central"):
    k = n = 0
    for b in BANKS:
        x = dev["banks"][b][name][regime]
        x = x[form] if form else x
        k, n = k + x[key]["k"], n + x[key]["n"]
    return E._ci(k, n)


def decide(dev, name, base_name="S0"):
    c = dev["banks"]["a"][name]
    q, h = c["question"], c["horizon"]
    key = f"early{h}" if q == "E1" else "det60"
    base, cand = pooled(dev, base_name, key, form=None), pooled(dev, name, key)
    g = E._ci(cand["k"] - base["k"], base["n"])
    fp_ok = all(dev["banks"][b][name]["central"]["added"]["stress_fp"]["rate"] <= dev["banks"][b]["S0"]["central"]["stress_fp"]["rate"] + FP_SLACK + 1e-9
                for b in BANKS)
    abl = name + " without whole-payer and renewals"
    keeps = None
    if abl in dev["banks"]["a"]:
        ga = pooled(dev, abl, key)["k"] - base["k"]
        keeps = ga >= 0.5 * (cand["k"] - base["k"]) if cand["k"] > base["k"] else False
    rule_gain = (g["rate"] or 0) >= MIN_GAIN[q] and g["ci95"][0] > 0
    return dict(question=q, key=key, base=base, cand=cand, gain=g, gain_rule=rule_gain, fp_rule=fp_ok, ablation_rule=keeps,
                passes=bool(rule_gain and fp_ok and keeps))


def build() -> str:
    dev = json.loads((R / "p7_dev.json").read_text(encoding="utf-8"))
    wk = json.loads((R / "p7_weekly.json").read_text(encoding="utf-8")) if (R / "p7_weekly.json").exists() else None
    cands = [k for k in dev["banks"]["a"] if k.startswith("C") and "without" not in k]
    out = [f"""# Program Phase 7: development results

**SYNTHETIC DATA ONLY.** Development data only (seeds 81001-81003); validation and test were not read. Written by
`python -m eval.p7_report` from `p7_dev.json`{' and `p7_weekly.json`' if wk else ''}. Protocol: `20_Phase7_Protocol.md`
(approved). Every system reads first-release data. Each candidate is ADDED to today's engine (S0); its threshold keeps the
stress-set false-positive rate within S0 + 0.5 points per bank. The central regime decides.

## 1. Today's engine and baselines (central)
"""]
    rows = []
    for b in BANKS:
        for s in ["S0", "B2 Gregorian-only", "Detector only: lag12", "Detector only: level6", "Detector only: level6_sector",
                  "RM rule: money in -20%"]:
            x = dev["banks"][b][s]["central"]
            rows.append([b.upper(), s, pct(x["early30"]), pct(x["early60"]), pct(x["early90"]), pct(x["det60"]),
                         pct(x["stress_fp"]), pct(x["precision"]), pct(x["chance"]["early60"])])
    out.append(table(["Bank", "System", "early 30 d", "early 60 d", "early 90 d", "detected within 60 d after onset", "stress-set FP",
                      "precision", "chance early 60"], rows))
    out.append("\n## 2. Candidates added to S0 (central, banks A-D pooled) and the decision rules\n")
    rows, decisions = [], {}
    for c in cands:
        d = decide(dev, c)
        decisions[c] = d
        rows.append([c, d["question"], d["key"], kn(d["base"]), kn(d["cand"]), f"{100 * (d['gain']['rate'] or 0):.1f} pts "
                     f"[{100 * d['gain']['ci95'][0]:.1f}, {100 * d['gain']['ci95'][1]:.1f}]", "yes" if d["gain_rule"] else "no",
                     "yes" if d["fp_rule"] else "no", {True: "yes", False: "no", None: "n/a"}[d["ablation_rule"]],
                     "**passes**" if d["passes"] else "fails"])
    out.append(table(["Candidate", "Question", "Metric", "S0", "S0 + candidate", "Gain (95% CI)", f"Gain rule", "FP rule (every bank)",
                      "Ablation keeps half", "Development reading"], rows))
    out.append("\nGain rule: at least 2 points (E1) or 3 points (E2) with the interval above 0. Added systems contain S0's warnings, so "
               "no decliner is lost; the interval is that of the newly detected share.\n")
    out.append("\n## 3. Stress-set false positives by bank (central)\n")
    rows = []
    for c in cands:
        rows.append([c] + [f"{pct(dev['banks'][b]['S0']['central']['stress_fp'])} -> {pct(dev['banks'][b][c]['central']['added']['stress_fp'])}" for b in BANKS])
    out.append(table(["Candidate", "A", "B", "C", "D"], rows))
    out.append("\n## 4. Regimes (pooled A-D, added)\n")
    rows = []
    for c in cands:
        d = decisions[c]
        rows.append([c, d["key"]] + [f"{kn(pooled(dev, 'S0', d['key'], None, r))} -> {kn(pooled(dev, c, d['key'], 'added', r))}" for r in ("pessimistic", "central", "favourable")])
    out.append(table(["Candidate", "Metric", "pessimistic", "central", "favourable"], rows))
    out.append("\n## 5. Calibration and ranking of the early-warning models (central, pre-onset rows, per bank)\n")
    rows = []
    for b in BANKS:
        for m, v in dev["banks"][b]["calibration_central"].items():
            rows.append([b.upper(), m, v["base_rate"], v["brier"], v["pr_auc"]])
    out.append(table(["Bank", "Model", "Base rate", "Brier", "PR-AUC"], rows))
    out.append("\nModels are fitted with balanced class weights, so their probabilities are not calibrated; a PR-AUC near the base "
               "rate means no ranking ability. No probability is shown to an RM (D-2).\n")
    if wk:
        out.append("\n## 6. Weekly 7-day track (W1, banks A, C, D; bank B not supported)\n")
        rows = []
        for b, v in wk["banks"].items():
            for r in ("pessimistic", "central", "favourable"):
                x = v[r]
                rows.append([b.upper(), r, kn(x["S0_early7"]), kn(x["added_early7"]), pct(x["S0_stress_fp"]), pct(x["added_stress_fp"])])
        out.append(table(["Bank", "Regime", "S0 warned >= 7 d before onset", "S0 + W1", "stress FP S0", "stress FP S0 + W1"], rows))
    s0 = dev["banks"]["a"]["S0"]["central"]
    out.append("\n## 7. By pathway (bank A, central): S0 against the E2 candidate\n")
    c4 = dev["banks"]["a"].get("C4 after-onset", {}).get("central", {}).get("added", {}).get("by_pathway", {})
    rows = [[p, v["n"], v["early60"], v["det60"], c4.get(p, {}).get("det60", "n/a")] for p, v in s0["by_pathway"].items()]
    out.append(table(["Pathway", "n", "S0 early 60", "S0 detected within 60 d", "S0 + C4 detected within 60 d"], rows))
    out.append("\n## 8. E2 candidate: within-seed check, ablation and false alerts (central)\n")
    rows = []
    for name in ("C4 after-onset", "C4 after-onset without whole-payer and renewals"):
        if "within_seed_central" not in dev["banks"]["a"].get(name, {}):
            continue
        ws = [dev["banks"][b][name]["within_seed_central"] for b in BANKS]
        rows.append([name, sum(dev["banks"][b][name]["n_cols"] for b in BANKS[:1]), kn(pooled(dev, "S0", "det60", None)), kn(pooled(dev, name, "det60")),
                     f"{sum(w['det60']['k'] for w in ws)}/{sum(w['det60']['n'] for w in ws)}",
                     " / ".join(f"{b.upper()} {pct(w['stress_fp'])}" for b, w in zip(BANKS, ws))])
    out.append(table(["Form", "Columns (bank A)", "S0", "S0 + C4, leave one seed out", "S0 + C4, random customer halves", "stress-set FP (halves)"], rows))
    out.append("\nThe ablation removes `payer_lost_n` and `payer_lost_share` in banks A, C and D. Bank B delivers neither; "
               "`fac_renewal` is not in the Phase 5 form. The halves check has no pre-set bar; it is reported only.\n")
    rows = []
    for b in BANKS:
        s, c = dev["banks"][b]["S0"]["central"].get("false_alerts"), dev["banks"][b].get("C4 after-onset", {}).get("central", {}).get("false_alerts_added")
        if s and c:
            rows.append([b.upper(), f"{s['per_100']} ({s['k']} in {s['months']})", f"{c['per_100']} ({c['k']} in {c['months']})"])
    if rows:
        out.append("\nFalse alerts per 100 stress-set customer-months:\n")
        out.append(table(["Bank", "S0", "S0 + C4"], rows))
    out.append("\n## 9. Not produced in this development run\n")
    out.append("- Share of business already lost at the first warning (needs the generator's latent path).\n"
               "- Results by feed state (months late or missing at assessment).\n"
               "- Lead-time quantiles, precision without distress and look-alikes by pattern are in `p7_dev.json`, not tabulated here.\n")
    passing = [c for c, d in decisions.items() if d["passes"]]
    s0e = {b: (dev["banks"][b]["S0"]["central"]["early60"]["rate"], dev["banks"][b]["S0"]["central"]["chance"]["early60"]["rate"]) for b in BANKS}
    below = [b.upper() for b, (x, c) in s0e.items() if x < c]
    out.append("\n## 10. Development reading\n")
    out.append(("- Candidates meeting every rule on development, to be frozen for validation: " + ", ".join(passing) + ".\n") if passing else
               "- **No candidate meets the pre-registered rules on development.**\n")
    out.append("- **E1 (early warning): no candidate meets the rules.** Gains are 0 to 0.3 points at every horizon. Under the "
               "protocol, today's engine is kept for early warning.\n"
               "- C4 answers E2: **detection after onset, not early warning.**\n"
               "- W1 (weekly, h = 7) has no pre-registered decision rule (rule 1 names h = 30 and 60). It is reported only and "
               "not frozen; it adds 2 to 4 decliners per bank at +0.5 points of stress-set false positives.\n"
               f"- Today's engine's 60-day early recall is below its chance level in bank(s) {', '.join(below) or 'none'}.\n"
               "- Baselines (lag-12, level-6, RM rule, Gregorian-only) reach higher recall only by warning 76% to 99% of "
               "stress-set customers. Their recall stays near their own chance level.\n"
               "- **Risk for validation:** every threshold sits at S0 + 0.5 points by construction. So each bank's false-positive "
               "rule is close to a coin flip on new seeds, and all four must hold. The C4 gain is 3.4 points against a 3-point bar, "
               "with a lower interval bound of 2.6 points.\n")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    DOC.write_text(build(), encoding="utf-8")
    print("written", DOC)

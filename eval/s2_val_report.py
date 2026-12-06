"""Program Stage 2: assemble the E2 validation report from the saved validation results. Reads results; decides nothing.
SYNTHETIC DATA ONLY. Not part of the frozen set (the decision is made in eval/s2_validate.py).
  python -m eval.s2_val_report      writes docs/program/04_Stage2_Validation_Results.md
"""
from __future__ import annotations

import collections
import json
import pickle
import sys

import numpy as np
import pandas as pd

from eval import s2_select as SEL
from washeej import config

DIR = config.RESULTS / "stage2" / "validation"
BANKS = ("a", "b", "c", "d")
NOTE = "*E2 detects deterioration after it has begun. It is not evidence of early prediction.*"


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def main() -> None:
    res = json.loads((DIR / "validation_v1.json").read_text(encoding="utf-8"))
    base = json.loads((DIR / "validation_baselines.json").read_text(encoding="utf-8"))
    spec = json.loads((config.ROOT / "deliverables" / "program_stage2" / "frozen_candidates.json").read_text(encoding="utf-8"))
    cal = json.loads((config.ROOT / "deliverables" / "program_stage2" / "development_calibration.json").read_text(encoding="utf-8"))
    with open(DIR / "validation_v1_vectors.pkl", "rb") as fh:
        vec = pickle.load(fh)
    d = res["decision"]
    g, a = d["pooled"], d["ablation_pooled"]
    rng = np.random.default_rng(20261206)
    out = [f"""# Program Stage 2: validation of the frozen E2 candidate

**SYNTHETIC DATA ONLY.** 6 Dec 2026. Generator-only result: no domain review and no pilot data, so nothing here is a real-world performance claim.
Validation version **1 of 3**, scored once by `python -m eval.s2_validate validate` with the frozen file
`deliverables/program_stage2/frozen_candidates.json` (sha256 `{res['spec_sha256'][:16]}...`, parent commit `{spec['parent_commit'][:7]}`, engine code hash `{res['engine_code_hash']}`).
Datasets: 36 new ones, `p6v4_<bank>_<regime>_val4-6` (seeds 82004-82006), first-release copies. Nothing was fitted or tuned on them.

**{NOTE[1:-1]}** Every figure below is detection within 60 days after a decline starts (`det60`); early warning (E1) was not validated.

## 1. Result against the frozen criteria

Central regime, banks A-D pooled. Today's engine (S0) against S0 plus the frozen LightGBM candidate (E2:K1_G).

""", table(["Frozen rule", "Result", "Met?"], [
        ["1. Pooled gain at least 3 points, 95% interval above 0", f"{g['k_s0']} -> {g['k_system']} of {g['n']} decliners: **{pct(g['gain'], 2)} points** [{pct(g['ci95'][0], 2)}, {pct(g['ci95'][1], 2)}]", "yes"],
        ["2. Stress-set share warned rises by at most 0.5 points in EACH bank (point estimate)", "; ".join(f"{b.upper()} {d['by_bank'][b]['stress_set']['diff_points']:+.3f}" for b in BANKS), "**no** (banks B and C)"],
        ["3. At least half the gain kept without whole-payer indicators and renewals", f"{pct(a['gain'], 2)} points ({pct(a['gain'] / g['gain'], 0)}% of the gain)", "yes"],
        ["**Reading**", "**E2 does not meet the frozen criteria: rule 2 not met**", "**fails**"]]),
        f"""

{NOTE}

- Rule 1 is met by a wide margin (+{pct(g['gain'], 1)} points, against +9.2 on development), and rule 3 holds. The candidate fails on the false-positive allowance in two of the four banks.
- By the frozen criteria, today's engine is kept for E2, the model is not integrated, and nothing is re-tuned on these data. **The sealed test (seeds 83005-83008) is not generated.**
- Seeds 82004-82006 are consumed: they are recorded as used and must not be used for any later candidate.

## 2. By bank (central): improvement and false positives, with exact counts

""", table(["Bank", "Decliners detected, S0", "S0 + E2", "Gain (95% interval)", "Stress-set warned, S0", "S0 + E2", "Change (95% interval)", "Within +0.5?"], [
        [b.upper(), f"{v['decliners']['s0']}/{v['decliners']['n']} ({pct(v['decliners']['s0'] / v['decliners']['n'])}%)",
         f"{v['decliners']['candidate']}/{v['decliners']['n']} ({pct(v['decliners']['candidate'] / v['decliners']['n'])}%)",
         f"{pct(v['decliners']['gain'])} pts [{pct(v['decliners']['ci95'][0])}, {pct(v['decliners']['ci95'][1])}]",
         f"{v['stress_set']['s0_warned']}/{v['stress_set']['n']} ({pct(v['stress_set']['s0_rate'])}%)", f"{v['stress_set']['candidate_warned']}/{v['stress_set']['n']} ({pct(v['stress_set']['candidate_rate'])}%)",
         f"{v['stress_set']['diff_points']:+.3f} pts [{v['stress_set']['ci95_points'][0]:+.3f}, {v['stress_set']['ci95_points'][1]:+.3f}]",
         "yes" if v["stress_set"]["within_allowance"] else "**no**"] for b, v in d["by_bank"].items()]),
        f"""

The stress set is healthy and recovering customers, warned at any time in the data window. Development (out-of-fold, optimistic) had +0.48 to +0.49 points in every bank; the frozen thresholds were matched to that.
- **Bank B:** +0.682 points, interval [+0.429, +0.934]. The point estimate is over the allowance and the interval straddles it.
- **Bank C:** +0.801 points, interval [+0.543, +1.085]. The whole interval is above the allowance.
- Banks A (+0.296) and D (+0.450) are within it. The criteria were fixed on the point estimate, as Phase 7 decided its rule 2.
- Every added warning is on a customer S0 had not warned, and S0's own warnings were all kept (superset check: {d['superset_check']}).

## 3. Precision, recall and false alerts (central, per bank)

Recall is the share of decliners detected within 60 days after onset. Precision is the primary-metric precision of `eval/early_eval` (distress counted as a correct warning). False alerts are warned stress-set customer-months per 100 assessed.

""", table(["Bank", "System", "Recall (det60)", "Precision (95% interval)", "F1", "False alerts per 100 customer-months"], sum([[
        [b.upper(), name, pct(m["det60"]["rate"]) + "%", f"{pct(m['precision']['rate'])}% [{pct(m['precision']['ci95'][0])}, {pct(m['precision']['ci95'][1])}]", m.get("f1_det60"), m["false_alerts"]["per_100"]]
        for name, m in (("S0", res["banks"][b]["S0"]["central"]), ("S0 + E2", res["banks"][b]["K1_G"]["central"]))] for b in BANKS], [])), "\n"]
    # regimes
    rows = []
    for r in ("pessimistic", "central", "favourable"):
        k0 = sum(res["banks"][b]["S0"][r]["det60"]["k"] for b in BANKS); k1 = sum(res["banks"][b]["K1_G"][r]["det60"]["k"] for b in BANKS)
        n = sum(res["banks"][b]["S0"][r]["det60"]["n"] for b in BANKS)
        f0 = sum(res["banks"][b]["S0"][r]["stress_fp"]["k"] for b in BANKS); f1 = sum(res["banks"][b]["K1_G"][r]["stress_fp"]["k"] for b in BANKS)
        nf = sum(res["banks"][b]["S0"][r]["stress_fp"]["n"] for b in BANKS)
        per = ", ".join(f"{b.upper()} {100 * (res['banks'][b]['K1_G'][r]['stress_fp']['rate'] - res['banks'][b]['S0'][r]['stress_fp']['rate']):+.2f}" for b in BANKS)
        rows.append([r + (" (decides)" if r == "central" else ""), f"{k0} -> {k1} of {n} ({pct((k1 - k0) / n)} pts)", f"{f0} -> {f1} of {nf} ({pct((f1 - f0) / nf, 2)} pts)", per])
    out += ["\n## 4. Other regimes (reported, not deciding)\n", table(["Regime", "Detected within 60 days, S0 -> S0 + E2", "Stress-set warned, pooled", "Stress-set change by bank (points)"], rows), "\n"]
    # segments
    s0, c = SEL.pooled_vec(vec_for(vec, "S0"), "S0"), SEL.pooled_vec(vec_for(vec, "K1_G"), "K1_G")
    seg = segments(s0, c)
    out += [f"\n## 5. By segment (central, decliners detected within 60 days after onset)\n\n{NOTE}\n"]
    for title, key in (("Sector", "sector"), ("Size band", "size_band"), ("Pathway (decline pattern)", "scenario_id")):
        out += [f"\n**{title}**\n\n", table([title, "Decliners", "S0 detected", "S0 + E2 detected", "Gain (points)"], seg[key]), "\n"]
    # lead times
    lead = {n: {b: res["banks"][b][n]["central"]["lead_days_detected"] for b in BANKS} for n in ("S0", "K1_G")}
    out += ["\n## 6. Lead time\n\nDays from the first warning to onset (negative = after onset), decliners detected, 25th / median / 75th percentile. These are after-onset detections: nothing here is early warning.\n\n",
            table(["Bank", "S0", "S0 + E2"], [[b.upper()] + [f"{lead[n][b]['q25']:.0f} / {lead[n][b]['median']:.0f} / {lead[n][b]['q75']:.0f}" for n in ("S0", "K1_G")] for b in BANKS]), "\n"]
    # baselines
    rows = []
    for b in BANKS:
        s = res["banks"][b]["S0"]["central"]; e = res["banks"][b]["K1_G"]["central"]
        rows.append([b.upper(), "S0", f"{s['det60']['k']}/{s['det60']['n']}", f"{s['stress_fp']['k']}/{s['stress_fp']['n']} ({pct(s['stress_fp']['rate'])}%)"])
        rows.append([b.upper(), "S0 + E2", f"{e['det60']['k']}/{e['det60']['n']}", f"{e['stress_fp']['k']}/{e['stress_fp']['n']} ({pct(e['stress_fp']['rate'])}%)"])
        for n, m in base["banks"][b].items():
            rows.append([b.upper(), n, f"{m['det60']['k']}/{m['det60']['n']}", f"{m['stress_fp']['k']}/{m['stress_fp']['n']} ({pct(m['stress_fp']['rate'])}%)"])
    out += ["\n## 7. Baselines on the same copies (computed after the decision; not part of it)\n\nThe simple detectors and RM rules detect more decliners than S0 or S0 + E2, and warn most healthy customers. Baselines win on raw detection here, as on development.\n\n",
            table(["Bank", "System", "Detected within 60 days", "Stress-set warned"], rows), "\n"]
    # drift
    rows = []
    for b in BANKS:
        dv = spec["banks"][b]["full"]
        rows.append([b.upper(), f"+{pct(dv['development_expectation']['K1_G_stress_fp']['rate'] - dv['development_expectation']['S0_stress_fp']['rate'], 3)}",
                     f"{dv['in_sample_drift_diagnostic']['stress_fp']['k']} vs {dv['development_expectation']['K1_G_stress_fp']['k']}",
                     f"{d['by_bank'][b]['stress_set']['diff_points']:+.3f}"])
    out += ["\n## 8. Threshold behaviour: development against validation\n\nThe frozen thresholds are the out-of-fold development thresholds (matched to +0.5 points). Columns: out-of-fold development change in the stress-set share warned (points), the final model's in-sample count against the out-of-fold count (a drift diagnostic, threshold not adjusted), and the validation change (points).\n\n",
            table(["Bank", "Development (out-of-fold)", "Final model in-sample vs out-of-fold (stress warned)", "Validation"], rows),
            "\n\nThe thresholds were matched on development data, and the matching did not transfer to new customers: two banks ended above the allowance and one at +0.296. Other stress-set behaviour also moved between splits (S0's own stress-set rates differ between development and validation), so the allowance depends on the split. This is the rule C4 failed on its sealed test in Phase 7, now seen again for a different model.\n"]
    # calibration
    out += ["\n## 9. Scores and calibration (development data, before the freeze)\n\nThe frozen candidate warns on the **raw** LightGBM score reaching a threshold. **The raw score is not a probability, no probability is shown on the RM screen, and calibration plays no part in the decision.** Brier score on development out-of-fold E2 rows (the population is a sample: all eligible months of healthy and recovering customers plus a decliner's months in the 60 days after onset, so the positive share is a property of that sampling, not of any bank):\n\n",
            table(["Bank", "Positive share", "Brier, constant base rate", "Brier, raw score", "Brier, isotonic (fold-wise)", "Brier skill of raw score"],
                  [[b.upper(), cal["banks"][b]["base_rate"], cal["banks"][b]["brier_constant_base_rate"], cal["banks"][b]["raw"]["brier"], cal["banks"][b]["isotonic"]["brier"], f"{pct(cal['banks'][b]['raw']['brier_skill_vs_constant'])}%"] for b in BANKS]),
            "\n\nThe raw score is roughly calibrated to the training population (reliability deciles in `deliverables/program_stage2/development_calibration.json`) and underestimates in the lower deciles and overestimates in the top one. Calibration was not repeated on validation: calibrated and uncalibrated scores are kept apart, and neither is a real-world probability.\n"]
    # facts
    out += ["\n## 10. Other facts about the run\n\n",
            "- **Model fits:** all eight LightGBM fits ran to the 1,000-tree cap (best iteration 995 to 1,000), so early stopping never triggered before the cap. Bank B's ablation model is identical to its full model (bank B has no whole-payer or renewal columns), so rule 3 is met there by construction.\n",
            "- **Loader warnings:** no failures in the 36 validation datasets. The warnings are the same three as on the 36 development datasets, in the same counts: `payroll_employees <= employees_count` (36 of 36), `workbook sentiment varies with context` (36 of 36) and `event dates inside the data window` (27 of 36). Every dataset has 1,500 customers, and decliner counts per bank match development (270, 360, 450 and 540 over three seeds).\n",
            "- **Incident, generation:** the first generation attempt (3 workers) ran the disk out of space at 23 of 36 datasets. The 8 incomplete datasets (no `v3_config.json`) were deleted and regenerated with 2 workers; the 23 complete ones were kept. Generation happened after the freeze and before any scoring, and no candidate was scored on a partial dataset.\n",
            "- **Engine and tests:** engine code hash `c16d776a4916d3e2`, unchanged since Phase 7's re-score; full test suite after the validation run: 734 tests, 0 failed, 0 errors, 4 skipped (the four need data not in this folder); the three Phase 8 switch-off fingerprints match; `washeej/` has no change since the P5 merge; the demo folder and its decision log are untouched.\n",
            "- **No file frozen or edited after the result:** the criteria, models, thresholds, features and evaluation code are as committed at the freeze.\n"]
    (config.ROOT / "docs" / "program" / "04_Stage2_Validation_Results.md").write_text("".join(map(str, out)), encoding="utf-8", newline="\n")
    print("written")


def vec_for(vec, key):
    return {b: {key: {"central": vec[b][key]["central"]}} for b in BANKS}


def segments(s0: pd.DataFrame, c: pd.DataFrame) -> dict:
    meta = []
    for b in BANKS:
        for i in (4, 5, 6):
            fr = f"p7fr_p6v4_{b}_central_val{i}"
            cu = pd.read_parquet(config.SYNTH / fr / "public" / "customers.parquet")[["customer_id", "sector", "size_band"]]
            tr = pd.read_parquet(config.SYNTH / fr / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id"]]
            meta.append(cu.merge(tr, on="customer_id").assign(customer_id=lambda x, fr=fr: fr + ":" + x.customer_id))
    meta = pd.concat(meta)
    d0 = s0[s0.role == "decline"].merge(meta, on="customer_id")
    d1 = c[c.role == "decline"].set_index("customer_id").det60.reindex(d0.customer_id).to_numpy()
    d0 = d0.assign(e2=d1)
    out = {}
    for key in ("sector", "size_band", "scenario_id"):
        rows = []
        for k, g in d0.groupby(key):
            rows.append([k, len(g), int(g.det60.sum()), int(g.e2.sum()), f"{100 * (g.e2.sum() - g.det60.sum()) / len(g):+.1f}"])
        out[key] = rows
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

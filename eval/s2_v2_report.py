"""Program Stage 2: assemble the E2 V2 reports (docs/program/07-12) from the saved development, V2 and post-mortem results. Reads results; decides nothing."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from washeej import config

R = config.RESULTS / "stage2"
D = config.ROOT / "docs" / "program"
NOTE = "*E2 detects deterioration after it has begun. It is not evidence of early prediction.*"


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def f2(x, d=2):
    return f"{x:.{d}f}"


def load():
    j = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
    return dict(tr=j("v2/transfer_results.json"), diag=j("v2/diagnostics.json")["banks"], sel=j("v2/selected_evaluation.json"), pm=j("v1_postmortem.json")["banks"],
                v1val=j("validation/validation_v1.json"), dev=j("dev_selection.json"), rows=pd.read_parquet(R / "v2/transfer_rows.parquet"),
                spec2=json.loads((config.ROOT / "deliverables/program_stage2/frozen_candidates_v2.json").read_text(encoding="utf-8")))


def w(name, text):
    (D / name).write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    d = load()
    tr, rows = d["tr"], d["rows"]
    summ = {(x["cand"], x["variant"], x["beta"]): x for x in tr["summary"]}
    selp = tr["selection"]["per_candidate"]
    g = rows[(rows.cand == "V2-G") & (rows.variant == "full")]
    v05 = g[g.beta == 0.5].incr_pts.to_numpy()
    val12 = np.array([d["pm"][b][k]["increase_pts"] for b in "abcd" for k in d["pm"][b] if k != "frozen_threshold"])
    sg = summ[("V2-G", "full", 0.10)]

    # ------------------------------------------------------------------ 07 failure analysis
    d2 = d["diag"]
    tail_rows = []
    for b in "abcd":
        dv = d2[b]["d2_stress_score_distribution"]
        ks = [k for k in d["pm"][b] if k != "frozen_threshold"]
        tail_rows.append([b.upper(), " / ".join(f"{100 * dv[i]['share_scored_over_0_3']:.2f}" for i in dv), " / ".join(str(d["pm"][b][k]["share_over_0_3_pct"]) for k in ks),
                          " / ".join(f"{100 * dv[i]['s0_stress_rate']:.1f}" for i in dv), " / ".join(f"{100 * d['pm'][b][k]['s0_rate']:.1f}" for k in ks)])
    r07 = f"""# Program Stage 2: E2 V1 post-validation failure analysis

**SYNTHETIC DATA ONLY.** 7 Dec 2026. {NOTE} The V1 validation report (`04_Stage2_Validation_Results.md`, commit `76a2d23`) is unchanged and V1 is **not** characterised as successful: rule 1 passed (+10.99 points
[9.51, 12.59]), rule 3 passed (65% of the gain kept), **rule 2 failed** (stress-set share warned +0.296 A, **+0.682 B, +0.801 C**, +0.450 D points against the frozen +0.5 allowance).

## 1. Method and firewall

- **Part A (sections 2 to 4) uses development data only** (seeds 81001-81003). It was run before V2 was designed, and V2 was selected from it under a protocol written first (`05_Stage2_E2_V2_Development_Protocol.md`).
- **Part B (section 5) reads the V1 validation datasets and was written after V2 was frozen.** It applies V1's frozen models and thresholds only, never scores V2 on those seeds (that would be a repeated evaluation of the same
  validation seeds), and feeds nothing into any candidate. The only validation facts V2 development used were the four per-bank false-positive changes already in the committed V1 report.

## 2. The operating point is unstable on unseen customers (development)

V1 matched each bank's threshold to exactly +0.5 points on out-of-fold scores. The development question was how far a threshold matched on two seeds moves on the third (the held-out transfer experiment of the V2 protocol).
Twelve bank x seed values at V1's rule (`beta` 0.50): realized increase **mean +{f2(v05.mean(), 3)}, SD {f2(v05.std(ddof=1), 3)}, worst +{f2(v05.max(), 3)} points; {int((v05 > 0.5).sum())} of 12 above 0.5**.

{table(["Bank", "Held-out seed 1", "Held-out seed 2", "Held-out seed 3"], [[b.upper()] + [f2(g[(g.beta == 0.5) & (g.bank == b) & (g.seed == s)].incr_pts.iloc[0], 3) for s in (1, 2, 3)] for b in "abcd"])}

Matching to the exact budget therefore leaves about half of the bank-seeds above it **by design**. The threshold itself also moves with the seed it is matched on: bank B {', '.join(str(round(d['sel']['banks']['b']['thresholds'][s], 3)) for s in ('1', '2', '3'))} and bank D {', '.join(str(round(d['sel']['banks']['d']['thresholds'][s], 3)) for s in ('1', '2', '3'))} (V2-G at its operating point, one value per held-out seed).

## 3. Where the added false positives are (development)

At V1's rule (one threshold per bank at +0.5 on pooled out-of-fold scores) about 18 to 20 stress-set customers per bank are newly warned. They are concentrated in **look-alike patterns** (healthy customers that resemble deterioration):

{table(["Bank", "Newly warned", "Plain healthy (H00)", "Treasury look-alike (T_treasury)", "Churn (T_churn)", "Restructure / contraction"], [[b.upper(), d2[b]['d3_added_false_positives']['added_total'],
        *[f"{d2[b]['d3_added_false_positives']['by_scenario_id'].get(k, {}).get('added', 0)} of {d2[b]['d3_added_false_positives']['by_scenario_id'].get(k, {}).get('n', 0)} ({d2[b]['d3_added_false_positives']['by_scenario_id'].get(k, {}).get('rate_pct', 0)}%)" for k in ('H00', 'T_treasury', 'T_churn')],
        " / ".join(f"{d2[b]['d3_added_false_positives']['by_scenario_id'].get(k, {}).get('added', 0)}" for k in ('T_restructure', 'T_contraction'))] for b in "abcd"])}

Plain healthy customers are warned at 0.2 to 0.4%, treasury look-alikes at 1.7 to 3.4%. The model is flagging what looks like the decline patterns it learned. Larger customers show higher rates in banks A and C (1.6% and 1.1%, small counts).

## 4. Discrimination, threshold, calibration, stability and artifacts (development)

{table(["Question", "Evidence", "Reading"], [
    ["Discrimination", "ROC-AUC 0.72 to 0.83 and PR-AUC 0.11 to 0.27 for LightGBM on E2 rows (logistic regression PR-AUC 0.06 to 0.15)", "adequate and not the cause; V1 gains were large (+9.2 points on development, +10.99 on validation)"],
    ["Threshold selection", "held-out realized increase mean +0.59, SD 0.39, worst +1.52 at V1's rule; thresholds differ by seed", "**the cause**: an exact-budget threshold has no margin"],
    ["Probability calibration", "raw LightGBM score roughly calibrated to the training population (mean 0.0035 to 0.0084 against base rates 0.0037 to 0.0079); logistic scores are not (mean 0.31 to 0.40)", "not involved: the rule compares a raw score with a threshold; no probability is used or shown"],
    ["Operating-point stability", "SD of the realized increase 0.39 at `beta` 0.50, 0.14 at 0.10; the upper tail of healthy scores varies by seed (bank B share of stress customers at or above 0.3: 0.98 / 0.53 / 0.38%)", "poor at V1's operating point; improves with a margin"],
    ["Data distribution shift", "S0's stress rate varies 1 to 3 points between seeds; the healthy-score tail varies by seed (section 2 table in the bank report). Three seeds cannot separate shift from sampling noise", "present, size unknown; not isolated"],
    ["Generator artifacts", "dropping whole-payer indicators lowers the gain (A 8.5 to 6.3, D 11.8 to 6.5) and the operating-point spread (C SD 0.24 to 0.00, D 0.30 to 0.08); dropping own-account transfers collapses bank B (SD 2.65, worst +4.77); the known residual of v4 (payers leave whole more often in decliners) is among these",
     "the model leans on the generator's decline-pathway signals; whole-payer indicators add instability. Not proof of artifact reliance, not proof of its absence"]])}

## 5. Part B: V1 on the validation seeds (written after the V2 freeze; not used for V2)

V1's realized increases on the 12 validation bank x seed cells: **mean +{f2(val12.mean(), 3)}, SD {f2(val12.std(ddof=1), 3)}, maximum +{f2(val12.max(), 3)}; {int((val12 > 0.5).sum())} of 12 above 0.5.** The development transfer experiment had predicted mean +0.59, SD 0.39, worst +1.52: **the validation outcome is inside what development predicted**, and the
bank-level failures (B, C over; A, D under) are the expected scatter of an exact-budget threshold.

{table(["Bank", "Validation increase by seed (points)", "Mean (reported in the V1 report)"], [[b.upper(), " / ".join(f2(d['pm'][b][k]['increase_pts'], 3) for k in d['pm'][b] if k != 'frozen_threshold'), f"{d['v1val']['decision']['by_bank'][b]['stress_set']['diff_points']:+.3f}"] for b in "abcd"])}

Tail shares and S0 rates, development against validation (three seeds each, percent):

{table(["Bank", "Stress share with max score >= 0.3, development", "validation", "S0 stress rate, development", "validation"], tail_rows)}

Bank B's healthy-score tail is heavier on validation (1.29 / 1.36 / 0.68% against 0.98 / 0.53 / 0.38%), which fits its larger overshoot; the other banks stay inside the development spread. The newly warned customers on validation are again look-alike patterns
(bank B: treasury 2.1%, management change 1.8%, churn 1.1%, restructure 1.6%; bank C: treasury 2.6%, contraction 1.5%) and plain healthy customers at 0.4% (B) and 0.8% (C).

## 6. Conclusion

V1 failed rule 2 because its threshold was set exactly at the allowance, so unseen customers put roughly half of the banks above it. That was **measurable on development data alone**, and the size of the scatter (SD about 0.4 points) sets the margin any
V2 needs. V1's detection result is not in doubt, and the model's score is not the problem. What remains uncertain: how much of the seed-to-seed scatter is a real shift between splits, and how much the generator's decline signals inflate the gain.
"""
    w("07_Stage2_E2_V1_Failure_Analysis.md", r07)

    # ------------------------------------------------------------------ 09 threshold sensitivity
    def curve(cand):
        out = []
        for beta in (0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.05):
            x = summ[(cand, "full", beta)]
            out.append([f"{beta:.2f}", f"{x['realized_mean']:+.3f}", f"{x['realized_sd']:.3f}", f"{x['realized_max']:+.3f}", f"{x['bound_mean_plus_2sd']:+.3f}", f"{x['gain_pts']:+.2f} [{x['ci95_pts'][0]:+.2f}, {x['ci95_pts'][1]:+.2f}]",
                        f"{x['s0_detected']} -> {x['detected']}", f"{summ[(cand, 'noWR', beta)]['gain_pts']:+.2f}"])
        return table(["beta (points)", "Realized increase, mean", "SD", "Worst of 12", "mean + 2 SD", "Transfer gain (points) [95% interval]", "Detected, S0 -> S0 + model", "Gain without whole-payer and renewals"], out)

    rr = rows[(rows.cand == "V2-G") & (rows.variant == "full")]
    boot = []
    rng = np.random.default_rng(20261206)
    for cand in ("V2-G", "V2-K2"):
        for beta in (0.2, 0.15, 0.1, 0.05):
            v = rows[(rows.cand == cand) & (rows.variant == "full") & (rows.beta == beta)].incr_pts.to_numpy()
            bb = np.array([(lambda x: x.mean() + 2 * x.std(ddof=1))(rng.choice(v, len(v))) for _ in range(2000)])
            boot.append([cand, f"{beta:.2f}", f"{v.mean() + 2 * v.std(ddof=1):.3f}", f"[{np.percentile(bb, 5):.3f}, {np.percentile(bb, 95):.3f}]", f"{100 * np.mean(bb > 0.5):.0f}%"])
    loso = []
    for drop in (1, 2, 3):
        ok = [b for b in (0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.05) if (lambda v: v.mean() + 2 * v.std(ddof=1) <= 0.5)(rr[(rr.beta == b) & (rr.seed != drop)].incr_pts.to_numpy())]
        loso.append([f"without held-out seed {drop}", f"{max(ok):.2f}" if ok else "none"])
    r09 = f"""# Program Stage 2: E2 V2 threshold sensitivity report

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Development seeds 81001-81003 only; nothing here reads validation data. {NOTE}
Method (fixed in `05_Stage2_E2_V2_Development_Protocol.md` before any curve): for each bank and held-out seed, the threshold is matched to `beta` points on the other two seeds' out-of-fold stress customers and applied to the held-out seed.
Twelve realized increases per cell. `beta*` = the largest `beta` with mean + 2 SD <= 0.5. Seeds: model 20261206, bootstrap 20261206 (2,000 resamples).

## 1. V2-G (LightGBM, V1 settings): realized false-positive increase and detection gain against `beta`

{curve('V2-G')}

- Detection gain falls slowly while the realized increase falls fast: from `beta` 0.50 to 0.10 the held-out gain goes from +9.69 to +7.10 points (**27% of the gain given up**) while the mean realized increase goes from +0.59 to +0.10 and the worst case from +1.52 to +0.46.
- **The user's starting target, +0.25, does not satisfy the pre-registered margin:** mean + 2 SD = 0.747 and the worst of 12 is +0.833 (bank B, seed 1). `beta*` is 0.10.

## 2. The other candidates

**V2-L (logistic regression)**: no `beta` gives a transfer gain of 3 points with the worst case within the allowance (`beta*` 0.15, gain +1.54, worst +0.52).

{curve('V2-L')}

**V2-GR (more regularised LightGBM)**: the spread is larger (SD 0.72 at 0.50) and **no `beta` in the grid meets the margin rule** (mean + 2 SD is 0.58 at 0.05).

{curve('V2-GR')}

**V2-K2 (corroborated LightGBM)**: `beta*` 0.15, gain +4.94, worst +0.38.

{curve('V2-K2')}

## 3. How reliable is the margin rule itself (12 values)

Resampling the twelve realized values 2,000 times:

{table(["Candidate", "beta", "mean + 2 SD", "90% range of the bound", "Resamples above 0.5"], boot)}

Leave-one-seed-out for V2-G (the largest `beta` meeting the rule using two held-out seeds only):

{table(["Held-out seeds used", "beta*"], loso)}

At `beta` 0.10 about 7% of resamples put the bound above 0.5; at 0.15 about 47%; leave-one-seed-out gives 0.10, 0.15 and 0.20. **`beta` 0.10 is the most defensible point on this evidence, and it is estimated from only twelve values.**

## 4. The operating point by bank and held-out seed (V2-G, `beta` 0.10, points)

{table(["Bank", "Seed 1", "Seed 2", "Seed 3"], [[b.upper()] + [f2(rr[(rr.beta == 0.1) & (rr.bank == b) & (rr.seed == s)].incr_pts.iloc[0], 3) for s in (1, 2, 3)] for b in "abcd"])}

One bank-seed (B, held-out seed 1) reaches +0.455, close to the allowance; the rest are 0 to +0.23. A change of 0.1 point is four customers in a bank of about 4,000 stress-set customers.
"""
    w("09_Stage2_E2_V2_Threshold_Sensitivity.md", r09)

    # ------------------------------------------------------------------ 10 bank-level distribution
    d3 = d2
    dist_rows = []
    for b in "abcd":
        dv = d2[b]["d2_stress_score_distribution"]
        for i in dv:
            q = dv[i]["score_quantiles"]
            dist_rows.append([b.upper(), i, dv[i]["calendar_start"][:7], f"{100 * dv[i]['s0_stress_rate']:.1f}", q["0.5"], q["0.9"], q["0.99"], q["0.999"], f"{100 * dv[i]['share_scored_over_0_3']:.2f}"])
    r10 = f"""# Program Stage 2: E2 bank-level distribution analysis

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Section 1 to 3 use development data only; section 4 (validation aggregates for V1) was written after the V2 freeze and is not used for V2. {NOTE}

## 1. Healthy-customer score distributions (development, LightGBM out-of-fold, maximum score per stress-set customer)

{table(["Bank", "Seed", "Calendar start", "S0 stress rate %", "Median", "90th", "99th", "99.9th", "Share >= 0.3 (%)"], dist_rows)}

The median and 90th percentile are stable; the **99th and 99.9th percentiles, which set the operating point, move between seeds** (bank B 99.9th 0.57 / 0.49 / 0.45; bank D 0.86 / 0.70 / 0.75). Bank B and bank D sit at opposite ends of the score scale (B's medians 0.012 to 0.020, D's 0.032 to 0.035).
Seed 1 (calendar start Feb 2023) has the heaviest tail in banks A, B and D; with three seeds this is an observation, not a finding about calendars.

## 2. Realized operating-point error by bank (development, held-out transfer)

{table(["Bank", "beta 0.50: mean / worst", "beta 0.25: mean / worst", "beta 0.10: mean / worst"], [[b.upper()] + [f"{summ[('V2-G', 'full', beta)]['by_bank'][b]['mean']:+.2f} / {summ[('V2-G', 'full', beta)]['by_bank'][b]['max']:+.2f}" for beta in (0.5, 0.25, 0.1)] for b in "abcd"])}

Bank B has the largest scatter (held-out seed 1 +1.52 at `beta` 0.50). Between-bank differences are small next to the seed-to-seed scatter inside a bank (three values per bank), so **a bank-specific margin cannot be estimated reliably and is not introduced**.

## 3. Segments (development, V2-G at `beta` 0.10, held-out)

Decliners detected within 60 days after onset, S0 against S0 + V2-G (central, A-D pooled):

{table(["Segment", "Decliners", "S0", "S0 + V2-G", "Gain (points)"], [[f"size: {k}", v['n'], v['s0'], v['candidate'], v['gain_pts']] for k, v in d['sel']['segments_det60']['size_band'].items()] + [[f"sector: {k}", v['n'], v['s0'], v['candidate'], v['gain_pts']] for k, v in d['sel']['segments_det60']['sector'].items()] + [[f"pathway {k}", v['n'], v['s0'], v['candidate'], v['gain_pts']] for k, v in d['sel']['segments_det60']['scenario_id'].items()])}

Pathways P04, P05 and P06 gain nothing and P08 almost nothing (+1.7 points); P12 (+31.8), P10 (+16.9), P09 (+14.8) and P11 (+12.8) gain most. Gains by bank: A +7.0, B +4.2, C +7.3, D +8.9 points.

## 4. Validation aggregates for V1 (not used for V2)

Share of stress customers with a V1 score at or above 0.3, development against validation (three seeds each): A 1.26-1.63 against 0.89-1.11; **B 0.38-0.98 against 0.68-1.36**; C 1.94-2.71 against 2.02-2.48; D 2.38-3.02 against 1.90-2.54.
Bank B's tail is heavier on validation; A is lighter; C and D stay inside the development range. This is consistent with a bank-specific shift in B, and with ordinary sampling for the others.
"""
    w("10_Stage2_E2_Bank_Level_Distribution_Analysis.md", r10)

    # ------------------------------------------------------------------ 11 model comparison
    dev = d["dev"]
    base = {"S0": (525, 5959), "Lag-12": (992, 13630), "Level-6": (1092, 14885), "Level-6 sector": (1103, 14907), "RM rules combined": (1389, 15492), "Gregorian-only": (437, 12044)}
    comp = [[n, f"{k} ({100 * k / 1620:.1f}%)", f"{f} ({100 * f / 15660:.1f}%)"] for n, (k, f) in base.items()]
    d5 = d["diag"]
    auc = [[b.upper()] + [f"{d5[b]['d5_discrimination_calibration'][f'{m}|full']['pr_auc']:.3f} / {d5[b]['d5_discrimination_calibration'][f'{m}|full']['roc_auc']:.3f}" for m in ("L", "G", "GR")] +
           [f"{d5[b]['d5_discrimination_calibration']['G|full']['mean_score']:.4f} vs {d5[b]['d5_discrimination_calibration']['G|full']['base_rate']:.4f}"] for b in "abcd"]
    gd = [[g_, " ".join(f"{b.upper()}:{v['gain_pts']:+.1f}" if (v := d['diag'][b]['d4_feature_group_drop'].get(g_)) else f"{b.upper()}:-" for b in "abcd"),
           " ".join(f"{b.upper()}:{v['realized_sd']:.2f}" if (v := d['diag'][b]['d4_feature_group_drop'].get(g_)) else f"{b.upper()}:-" for b in "abcd")] for g_ in d['diag']['a']['d4_feature_group_drop']]
    r11 = f"""# Program Stage 2: E2 model comparison (development only)

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Development seeds 81001-81003, central regime, banks A-D pooled (1,620 decliners, 15,660 stress-set customers). {NOTE} LightGBM was not selected by default: logistic regression, a more regularised LightGBM and a corroborated form competed on the same rule.

## 1. Held-out transfer comparison (candidate at its own `beta*`)

{table(["Candidate", "beta*", "Worst realized increase (12)", "Transfer gain (points) [95% interval]", "Gain without whole-payer and renewals", "Eligible?"], [
        [c, selp[c]['beta_star'] if selp[c]['beta_star'] else "none", f"{selp[c]['worst_realized']:+.3f}" if selp[c]['beta_star'] else "-", f"{selp[c]['gain_pts']:+.2f} [{selp[c]['ci95_pts'][0]:+.2f}, {selp[c]['ci95_pts'][1]:+.2f}]" if selp[c]['beta_star'] else "-",
         f"{selp[c]['gain_noWR_pts']:+.2f}" if selp[c]['beta_star'] else "-", "yes" if selp[c]['eligible'] else "no"] for c in selp])}

**Selected: V2-G** (largest gain among the eligible, V2-K2 being 2.2 points lower). **Logistic regression does not generalise as well under the same constraint:** at its largest margin-compliant point its gain is +1.5 points, below the 3-point bar, and its worst case still exceeds the allowance.
The more regularised LightGBM has similar discrimination (ROC-AUC) but a much less stable operating point, so it has no admissible `beta`.

## 2. Discrimination, calibration and stability are different things

{table(["Bank", "Logistic PR-AUC / ROC-AUC", "LightGBM", "Regularised LightGBM", "LightGBM mean score vs base rate (calibration)"], auc)}

Discrimination: regularised LightGBM is as good or better on ROC-AUC and similar on PR-AUC. Calibration: logistic scores are far from a probability (mean 0.31 to 0.40 against base rates under 0.01); LightGBM is roughly calibrated to the training population.
Stability of the operating point (SD of the realized increase at `beta` 0.50): LightGBM 0.39, logistic 0.30, regularised LightGBM 0.72. **Stability, not AUC, decided the comparison.**

## 3. Baselines and V1 for reference (development, central, in sample)

{table(["System", "Decliners detected within 60 days", "Stress-set customers warned at some point"], comp + [["V1 (K1_G at +0.50, in sample)", "674 (41.6%)", "6035 (38.5%)"], ["V2-G (held-out transfer at beta 0.10)", f"{sg['detected']} (+{sg['gain_pts']:.1f} points over S0 on the held-out seeds)", "S0 + about 16 customers (+0.10 point)"]])}

The simple detectors and RM rules detect far more decliners than any model-added system and warn 77% to 99% of healthy customers: they win on raw detection and lose entirely on false alerts. Gregorian-only detects fewer than S0.

## 4. Feature-group drop (LightGBM, `beta` 0.50 held-out): gain (points) and spread of the realized increase (SD)

{table(["Group dropped", "Gain by bank", "SD of realized increase by bank"], gd)}

Whole-payer indicators and own-account transfers carry the gain; dropping whole-payer indicators also shrinks the spread (C 0.24 to 0.00). Bank B has no whole-payer, renewals or notes columns (monthly-only data).

## 5. Selected V2-G, held-out (S0 against S0 + V2-G, central, pooled over three held-out seeds per bank)

{table(["Bank", "Decliners detected", "Stress-set warned", "Precision", "F1", "False alerts per 100 customer-months", "Median lead (days, negative = after onset)"], [[b.upper(),
        f"{d['sel']['banks'][b]['s0']['det60']['k']} -> {d['sel']['banks'][b]['candidate']['det60']['k']} of {d['sel']['banks'][b]['candidate']['det60']['n']}",
        f"{d['sel']['banks'][b]['s0']['stress_fp']['k']} -> {d['sel']['banks'][b]['candidate']['stress_fp']['k']} of {d['sel']['banks'][b]['candidate']['stress_fp']['n']}",
        f"{100 * d['sel']['banks'][b]['s0']['precision']['rate']:.1f}% -> {100 * d['sel']['banks'][b]['candidate']['precision']['rate']:.1f}%", f"{d['sel']['banks'][b]['s0']['f1_det60']} -> {d['sel']['banks'][b]['candidate']['f1_det60']}",
        f"{d['sel']['banks'][b]['s0']['false_alerts']['per_100']} -> {d['sel']['banks'][b]['candidate']['false_alerts']['per_100']}",
        f"{d['sel']['banks'][b]['s0']['lead_days_detected']['median']:.0f} -> {d['sel']['banks'][b]['candidate']['lead_days_detected']['median']:.0f}"] for b in "abcd"])}

At this operating point V2-G adds almost no false alerts (false alerts per 100 customer-months move by about 0.01) and raises precision in every bank. All figures are after onset: nothing here is early warning.
"""
    w("11_Stage2_E2_Model_Comparison.md", r11)
    print("written 07, 09, 10, 11")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

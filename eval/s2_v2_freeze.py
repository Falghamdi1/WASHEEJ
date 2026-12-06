"""Program Stage 2 E2 V2: the frozen candidate specification. SYNTHETIC DATA ONLY. Written BEFORE any V2 validation data exist.

  python -m eval.s2_v2_freeze [--spec PATH]

The selected V2 candidate (V2-G, protocol docs/program/05_Stage2_E2_V2_Development_Protocol.md) uses V1's frozen LightGBM model files UNCHANGED (same bytes, same SHA-256;
no refit, nothing touches validation) with a more conservative operating point: per bank, the threshold matched at beta* = 0.10 points (the largest beta whose held-out transfer
bound mean + 2 SD stayed within 0.5) on the pooled out-of-fold scores of all three development seeds. The rule-3 ablation is frozen the same way.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from eval import early_eval as E
from eval import p7_harness as H
from eval import s2_dev as S
from eval import s2_freeze as FZ
from eval import s2_models as M
from eval import s2_v2_dev as V
from eval import s2_v2_seeds as SD
from washeej import config

SPEC2 = FZ.DOC / "frozen_candidates_v2.json"
CODE2 = FZ.CODE + ("eval/s2_v2_dev.py", "eval/s2_v2_freeze.py", "eval/s2_v2_validate.py", "eval/s2_v2_seeds.py", "eval/s2_v2_data.py", "eval/resource_guard.py", "eval/guarded_run.py")
DOCS2 = FZ.DOCS + ("docs/program/05_Stage2_E2_V2_Development_Protocol.md",)


def pooled_threshold(b: str, col: str, beta_pts: float) -> float:
    sc, ctx = V.oof_scores(b), V.Ctx(b)
    ser = {i: V.customer_series(sc, col, i, False) for i in V.SEEDS}
    return float(H.matched_threshold(pd.concat([ctx.stress_max(i, ser[i]) for i in V.SEEDS]), pd.concat([ctx.s0_flag(i) for i in V.SEEDS]), beta_pts / 100.0))


def run(spec_path: Path = SPEC2) -> None:
    if spec_path.exists():
        raise SystemExit(f"{spec_path} exists: the V2 candidate is frozen; do not refit")
    spec_path = spec_path.resolve()
    v1 = json.loads(FZ.SPEC.read_text(encoding="utf-8"))
    tr = json.loads((V.OUT / "transfer_results.json").read_text(encoding="utf-8"))
    sel = tr["selection"]
    assert sel["selected"] == "V2-G", sel["selected"]
    beta = sel["per_candidate"]["V2-G"]["beta_star"]
    rows = {(x["cand"], x["variant"], x["beta"]): x for x in tr["summary"]}
    banks = {}
    for b in S.BANKS:
        banks[b] = {}
        for v in ("full", "noWR"):
            m = v1["banks"][b][v]
            thr = pooled_threshold(b, f"G|{v}", beta)
            banks[b][v] = dict(model_file=m["model_file"], model_sha256=m["model_sha256"], columns=m["columns"], lightgbm_leaves=m["lightgbm_leaves"],
                               best_iteration=m["best_iteration"], threshold=thr, v1_threshold=m["threshold"], threshold_rule=f"matched at beta {beta} points on the pooled out-of-fold scores of seeds 81001-81003 (eval.p7_harness.matched_threshold)")
            print(b, v, "V2 threshold", round(thr, 4), "V1 threshold", round(m["threshold"], 4), flush=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=config.ROOT).stdout.strip()
    f = rows[("V2-G", "full", beta)]
    spec = dict(
        label=config.SYNTHETIC_LABEL, frozen_on="2026-12-07", candidate_id="E2-V2:V2-G", predecessor="E2:K1_G (V1), which failed validation rule 2 (commit 76a2d23); V1's files and results are unchanged",
        candidate=f"today's engine S0 warnings OR the frozen LightGBM E2 score at or above the V2 threshold (beta {beta} points), repeat warnings suppressed for 3 months",
        status="FROZEN, NOT VALIDATED. Validation V2 needs the user's explicit approval, a protocol amendment for the seed list, and fresh seeds 82007-82009 (82004-82006 are consumed).",
        parent_commit=commit, engine_code_hash=E.code_hash(),
        protocol=dict(v1=dict(file="docs/program/02_Stage2_Protocol.md", sha256=FZ.sha("docs/program/02_Stage2_Protocol.md")),
                      v2_development=dict(file="docs/program/05_Stage2_E2_V2_Development_Protocol.md", sha256=FZ.sha("docs/program/05_Stage2_E2_V2_Development_Protocol.md"))),
        data=dict(trained_on="V1's models, fitted on central development seeds 81001-81003 (first-release copies); thresholds from the same seeds' out-of-fold scores",
                  validation="seeds 82007-82009, p6v4_<bank>_{pessimistic,central,favourable}_val{7,8,9}, banks A-D, 36 datasets, first-release copies; NOT generated; delivery files are not generated",
                  consumed_validation_seeds=list(SD.S1.FRESH["val"]), sealed_test="seeds 83005-83008; not generated; only after a recorded validation pass and the user's approval"),
        model=dict(implementation=v1["model"]["implementation"], note="the V1 model files, unchanged and re-hashed here; no refit for V2", hyperparameters=v1["model"],
                   scoring="raw score >= threshold; NOT a probability; no calibration is applied (calibrators were evaluated on development only and play no part)"),
        calibration_method="none (the raw LightGBM score is compared with a threshold; reported Brier and reliability are internal and for the raw score)",
        features=dict(definition=v1["features"]["definition"], per_bank_columns={b: banks[b]["full"]["columns"] for b in banks}, never_features=v1["features"]["never_features"]),
        warning_rules=v1["warning_rules"], baselines=v1["baselines"],
        seeds=dict(model=M.SEED, bootstrap=20261206, bootstrap_resamples=2000, validation_proposed=list(SD.FRESH_V2), development=[81001, 81002, 81003]),
        pass_fail=dict(FZ.criteria(), population="central regime, banks A-D pooled (validation seeds 82007-82009)", version_note="version 2 of 3; the three acceptance rules are unchanged from V1"),
        selection=dict(rule="docs/program/05_Stage2_E2_V2_Development_Protocol.md sections 4 and 5", beta_star=beta, candidates_evaluated=list(sel["per_candidate"]), eligible=sel["eligible"]),
        expected_development=dict(
            note="HELD-OUT development figures (threshold matched on two seeds, applied to the third); development remains optimistic; NOT predictions of validation results",
            realized_stress_increase_points=dict(mean=f["realized_mean"], sd=f["realized_sd"], worst=f["realized_max"], bound_mean_plus_2sd=f["bound_mean_plus_2sd"], n_values=f["n_values"], by_bank=f["by_bank"]),
            transfer_gain_points=dict(gain=f["gain_pts"], ci95=f["ci95_pts"], detected=f["detected"], s0_detected=f["s0_detected"], n=f["n"]),
            without_whole_payer_and_renewals_gain_points=rows[("V2-G", "noWR", beta)]["gain_pts"],
            v1_for_reference=dict(note="the same held-out procedure at V1's beta 0.50", realized_mean=rows[("V2-G", "full", 0.5)]["realized_mean"], realized_sd=rows[("V2-G", "full", 0.5)]["realized_sd"],
                                  worst=rows[("V2-G", "full", 0.5)]["realized_max"], gain_pts=rows[("V2-G", "full", 0.5)]["gain_pts"]),
            known_limitations=["only 12 held-out values (4 banks x 3 seeds): the margin rule's own uncertainty is large (resampling puts the bound above 0.5 in about 7% of resamples at beta 0.10)",
                               "the scores of the two other seeds came from models that had seen the held-out seed, and the frozen scorer is a refit on all three seeds, a different model from the two-seed models",
                               "bank B at beta 0.10 reached +0.455 on one held-out seed, close to the 0.5 allowance"]),
        banks=banks,
        development_results=dict(transfer="stage2/v2/transfer_results.json (not in git; summarised in docs/program/08_Stage2_E2_V2_Development_Report.md)"),
        code_sha256={p: FZ.sha(p) for p in CODE2}, documents_sha256={p: FZ.sha(p) for p in DOCS2})
    spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    print("V2 frozen", spec_path, FZ.sha_abs(spec_path))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default=str(SPEC2))
    run(Path(ap.parse_args().spec))

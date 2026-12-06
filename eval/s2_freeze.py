"""Program Stage 2: freeze the E2 candidate (K1_G: LightGBM added to today's engine) BEFORE any validation data exist.
SYNTHETIC DATA ONLY. Protocol docs/program/02_Stage2_Protocol.md section 4.5; the user's freeze requirements of 6 Dec 2026.

  python -m eval.s2_freeze freeze [--spec PATH --models DIR]   fits the final models on development data only and writes the frozen file

Freeze (Phase 7 precedent, eval/p7_validate.freeze): each bank's LightGBM is fitted on ALL THREE central development seeds (the E2 target
rows, protocol settings, early stopping on the last 6 months of each dataset), and the warning threshold is the OUT-OF-FOLD development
threshold already in stage2/dev/<bank>.json. That model sees one more seed than the fold models that produced the threshold, so its scores can
sit slightly differently; the in-sample development numbers below are a drift DIAGNOSTIC only and the threshold is not adjusted.
The rule-3 ablation (without whole-payer indicators and facility renewals) is frozen the same way. Nothing is fitted or tuned on validation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

import pandas as pd

from eval import early_eval as E
from eval import p7_harness as H
from eval import s2_dev as S
from eval import s2_models as M
from eval import s2_seeds as SD
from washeej import config

DOC = config.ROOT / "deliverables" / "program_stage2"
SPEC = DOC / "frozen_candidates.json"
MODELS = DOC / "frozen"
VARIANTS = {"full": "full", "noWR": "noWR"}
CODE = ("eval/s2_dev.py", "eval/s2_validate.py", "eval/s2_select.py", "eval/s2_features.py", "eval/s2_labels.py", "eval/s2_models.py",
        "eval/s2_freeze.py", "eval/s2_seeds.py", "eval/s2_rank.py", "eval/p7_dev.py", "eval/p7_harness.py", "eval/event_features.py",
        "eval/phase4_candidates.py", "eval/early_eval.py", "eval/benchmark.py", "eval/team_eval.py",
        "simgen/generator_v4.py", "simgen/delivery.py", "simgen/run_v4.py")
DOCS = ("docs/program/02_Stage2_Protocol.md", "docs/program/03_Stage2_Development_Results.md")      # recorded, not enforced (documents get notes)


def _lf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")                  # line endings normalised, so a Windows checkout does not change a hash


def sha(path) -> str:
    return hashlib.sha256(_lf((config.ROOT / path).read_bytes())).hexdigest()


def sha_abs(path) -> str:
    return hashlib.sha256(_lf(path.read_bytes())).hexdigest()


def criteria() -> dict:
    return dict(
        question="E2: detection within 60 days AFTER onset. This is NOT early prediction, and a pass is not evidence of early warning.",
        metric="share of decliners with a first warning at or before 60 days after onset (`det60`, as Phase 7 and the development run)",
        population="central regime, banks A-D pooled (validation seeds 82004-82006); other regimes and bank-level results are reported",
        rule_1="pooled gain in det60 of S0 + candidate over S0 is at least 3 points and the 95% paired bootstrap interval (2,000 resamples over decliners, "
               "seed 20261206) has a lower bound above 0",
        rule_2="in EACH of banks A, B, C and D the stress-set (healthy and recovery) share warned at any time rises by no more than 0.5 points over S0 "
               "(point estimate, as Phase 7 decided it); every bank is reported with exact counts and a paired interval, and one bank over the allowance fails the rule",
        rule_3="the ablation without whole-payer indicators and facility renewals keeps at least half of the pooled gain",
        passes="all three rules met", fails="any rule not met: today's engine is kept for E2, the model is not integrated, nothing is re-tuned on validation",
        no_change_after_validation="model, features, thresholds, criteria and evaluation code are not modified after any validation score is read; "
                                   "a refit would be a new, separately approved version (at most 3 versions in total; this is version 1)",
        reading="a pass shows the gain generalised to new synthetic customers from the same generator; it does not show real-world performance and "
                "not early prediction. Intervals that include 0 are reported as 'not shown'")


def run(spec_path=SPEC, models_dir=MODELS) -> None:
    if spec_path.exists():
        raise SystemExit(f"{spec_path} exists: the candidate is frozen; do not refit")
    spec_path, models_dir = spec_path.resolve(), models_dir.resolve()
    models_dir.mkdir(parents=True, exist_ok=True)
    banks = {}
    for b in S.BANKS:
        D = S.load_bank(b)
        dev = json.loads((S.OUT / f"{b}.json").read_text(encoding="utf-8"))
        q = dev["questions"]["e2"]
        leaves = q["info"]["G_hyper"]["value"]
        tr_all = pd.concat([D[("central", i)] for i in S.SEEDS], ignore_index=True)
        tr, y = S._y(tr_all, "y_e2")
        banks[b] = {}
        for v in VARIANTS:
            cols = S.cols_for(b, D[("central", 1)], v)
            m = M.fit_lgbm(tr.reset_index(drop=True), y, cols, leaves, M.time_split(tr.month, tr.dataset))
            f = models_dir / f"e2_k1g_bank_{b}_{v}.txt"
            m.booster_.save_model(str(f))
            thr = q["info"][f"threshold_{v}"]["G"]
            s0f = {r: S.P7.load_flags(b, r, "WASHEEJ warning") for r in S.REGIMES}
            sc = {(r, i): D[(r, i)][["customer_id", "month"]].assign(p=m.booster_.predict(D[(r, i)][cols])) for r in S.REGIMES for i in S.SEEDS}
            fires = S.fires_from(sc, "central", float(thr))
            ev, _ = S.evaluate2(S.added(s0f["central"], fires), b, "central")
            banks[b][v] = dict(model_file=str(f.relative_to(config.ROOT)).replace("\\", "/"), model_sha256=sha_abs(f), best_iteration=int(m.best_iteration_),
                               columns=cols, threshold=float(thr), lightgbm_leaves=leaves,
                               development_expectation=dict(
                                   note="out-of-fold development, central; OPTIMISTIC; not a prediction of validation results",
                                   S0_det60=dev["S0"]["central"]["det60"], K1_G_det60=q["systems"][v_name(v)]["central"]["det60"],
                                   S0_stress_fp=dev["S0"]["central"]["stress_fp"], K1_G_stress_fp=q["systems"][v_name(v)]["central"]["stress_fp"]),
                               in_sample_drift_diagnostic=dict(note="final model scored on its own development rows at the frozen threshold; diagnostic only, threshold NOT adjusted",
                                                               det60=ev["det60"], stress_fp=ev["stress_fp"]))
            print(b, v, "iters", m.best_iteration_, "thr", round(float(thr), 4), "in-sample stress FP", ev["stress_fp"]["k"], "vs OOF", q["systems"][v_name(v)]["central"]["stress_fp"]["k"], flush=True)
    dev_files = {p.name: sha_abs(p) for p in sorted(S.OUT.glob("*.json"))} | {p.name: sha_abs(p) for p in sorted(S.OUT.glob("*.pkl"))}
    import subprocess
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=config.ROOT).stdout.strip()
    spec = dict(
        label=config.SYNTHETIC_LABEL, frozen_on="2026-12-06", approved_by_user="6 Dec 2026: send only E2 (LightGBM added) to validation; E1 and R are not validated",
        candidate_id="E2:K1_G", candidate="today's engine S0 warnings OR the LightGBM E2 score at or above the frozen threshold, repeat warnings suppressed for 3 months",
        parent_commit=commit, engine_code_hash=E.code_hash(), protocol=dict(file="docs/program/02_Stage2_Protocol.md", sha256=sha("docs/program/02_Stage2_Protocol.md"),
                                                                     amendments="A1 (definitions) and A2 (ranking; not used by E2) approved 6 Dec 2026"),
        generator="simgen/generator_v4.py frozen at 17_Generator_v4_Freeze.md (hashes in code_sha256)",
        data=dict(trained_on="central development seeds 81001-81003, p7fr_p6v4_<bank>_central_dev1-3 (first-release copies)",
                  validation="seeds 82004-82006, p6v4_<bank>_{pessimistic,central,favourable}_val{4,5,6}, banks A-D, 36 datasets, first-release copies; NOT generated at freeze time",
                  sealed_test="seeds 83005-83008; not generated; used only if this candidate passes validation"),
        model=dict(implementation="lightgbm 4.7.0 LGBMClassifier, binary objective, unweighted", learning_rate=0.05, num_leaves="per bank (banks[b][variant].lightgbm_leaves)",
                   min_child_samples=200, colsample_bytree=0.8, reg_lambda=1.0, n_estimators=1000, early_stopping_rounds=50,
                   early_stopping_set="last 6 calendar months of each development dataset (time split)", deterministic=True, force_row_wise=True, n_jobs=1,
                   random_state=M.SEED, monotone_constraints=M.MONOTONE, target="y_e2: a decliner's assessment months with onset <= A <= onset + 60 days; every eligible month of healthy and recovery customers",
                   scoring="raw score >= threshold; NOT a probability; no calibration is applied"),
        features=dict(definition="eval/s2_features.py (Phase 7 indicators of eval/event_features.py per bank, plus the new columns of Amendment A1), first-release data, 12+ months of history",
                      per_bank_columns={b: banks[b]["full"]["columns"] for b in banks}, never_features=sorted(H.HIDDEN_FIELDS | {"scenario_id", "variant", "role"})),
        warning_rules=dict(suppression_months=3, window_before_onset_months=S.P7.WINDOW, min_history_months=S.MIN_HISTORY, assessment_day=H.ASSESS_DAY),
        baselines=dict(S0="WASHEEJ warning (early_warning and high_priority) of today's engine, re-scored on the validation copies",
                       others=list(S.P7.BASELINES) + ["B2 Gregorian-only"], note="baselines are reported beside every figure, including where they win; computed after the decision"),
        seeds=dict(model=M.SEED, bootstrap=20261206, bootstrap_resamples=2000, validation=list(SD.FRESH["val"]), development=[81001, 81002, 81003]),
        pass_fail=criteria(),
        banks=banks,
        development_results=dict(note="preserved unedited under stage2/dev (not in git); sha256 below; the report is docs/program/03_Stage2_Development_Results.md",
                                 sha256=dev_files, selection="deliverables/program_stage2/development_selection.json"),
        code_sha256={p: sha(p) for p in CODE},
        documents_sha256={p: sha(p) for p in DOCS},
    )
    spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    print("frozen", spec_path, sha_abs(spec_path))


def v_name(v: str) -> str:
    return "K1_G" if v == "full" else "K1_G|noWR"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("freeze",))
    ap.add_argument("--spec", default=str(SPEC))
    ap.add_argument("--models", default=str(MODELS))
    a = ap.parse_args()
    from pathlib import Path
    run(Path(a.spec), Path(a.models))

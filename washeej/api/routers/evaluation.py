"""Evaluation results and the scenario lab (evaluation only; the answer key never reaches the engine) (Stage 3 slice e: moved unchanged from server.py). SYNTHETIC DATA."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from washeej.api.refusal import refuse

from washeej import config
from washeej.api.core import ok
from washeej.ops.access import Viewer, viewer
from washeej.team.context import TEAM_DATASETS

router = APIRouter()


@router.get("/api/evaluation")
def evaluation(request: Request, view: Viewer = Depends(viewer)):
    view.require(request, "evaluation")
    out = {}
    for n in TEAM_DATASETS:
        for kind, folder, prefix in (("phase3", "phase3", "phase3_eval_"), ("stage2", "team", "team_eval_")):
            f = config.RESULTS / folder / f"{prefix}{n}.json"
            if f.exists():
                out.setdefault(n, {})[kind] = json.loads(f.read_text(encoding="utf-8"))
    ar = config.RESULTS / "team" / "arabic_eval.json"
    return ok(dict(label=config.SYNTHETIC_LABEL, results=out, arabic=json.loads(ar.read_text(encoding="utf-8")) if ar.exists() else None,
                   design={"development": ["team_v1", "team_gen_dev"], "independent_holdout": ["team_gen_holdout (Stage 2)",
                                                                                         "team_gen_holdout2 (Phase 3, scored once)"]}))


@router.get("/api/lab")
def lab(request: Request, dataset: str = "team_gen_dev", scenario: str | None = None, view: Viewer = Depends(viewer)):
    """Expected scenario vs what WASHEEJ concluded, per customer. EVALUATION ONLY: computed in eval/lab.py
    after a full engine run; the answer key never reaches the engine."""
    view.require(request, "scenario_lab")
    if dataset not in TEAM_DATASETS:          # the name becomes part of a file path
        raise refuse(404, "unknown_dataset")
    from eval.lab import lab_report
    return ok(lab_report(dataset, scenario))

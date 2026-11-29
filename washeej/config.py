"""Paths and global settings. Every tunable that changes results lives here or in a module-level
constant with a comment saying whether it is a decision, a calibration, or an assumption."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ORIGINAL = DATA / "original"                       # read-only real data
EXTERNAL = DATA / "external"                       # read-only foreign real data
DERIVED = DATA / "processed" / "derived_from_real"
SYNTH = DATA / "processed" / "synthetic"           # generated synthetic ledgers (one folder per dataset)
RESULTS = DATA / "processed" / "analysis_results"

POS_SECTORS_CSV = ORIGINAL / "pos_selected_sectors_weekly.csv"
POS_TOTAL_CSV = ORIGINAL / "pos_total_value_weekly.csv"

# Synthetic datasets. "dev" is used for development and tuning; "holdout" is generated with a
# different seed and parameter draws and is only scored by eval/ after all tuning is frozen.
DATASETS = {"dev": 101, "holdout": 202}

# Files a detector, diagnosis or agent module must never open. Enforced by tests/test_separation.py.
HIDDEN_FILES = ("scenarios_hidden.parquet", "dq_injections_hidden.parquet", "sim_params_hidden.json",
                # team-schema datasets (washeej/team/load.py writes them to <dataset>/hidden/)
                "labels_hidden.parquet", "truth_hidden.parquet", "alerts_sim_hidden.parquet",
                "product_close_reasons_hidden.parquet", "scenario_catalogue_hidden.parquet", "sim_trace_hidden",
                "v2_extra_hidden.parquet")

LLM_MODE = os.environ.get("LLM_MODE", "template")  # "template" (deterministic) or "local" (open-weight model on a local inference server)

SYNTHETIC_LABEL = "SYNTHETIC DATA — fictional customers, not STC Bank data"


def answer_key_present(folder: Path) -> bool:
    """Whether a dataset folder carries ground truth. Only the existence is checked; nothing is read."""
    return (folder / "hidden").exists() or any(folder.glob("*_hidden.*"))


def dataset_dir(name: str) -> Path:
    if name not in DATASETS:
        raise ValueError(f"unknown dataset {name!r}; expected one of {sorted(DATASETS)}")
    return SYNTH / name

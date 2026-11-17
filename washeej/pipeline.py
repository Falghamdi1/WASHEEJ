"""Build the analytical layer for a dataset: validate raw transactions, write the clean ledger,
quarantine and validation report, and the weekly panel. Reads PUBLIC files only.

Usage: python -m washeej.pipeline dev|holdout
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.ingest.validate import validate_transactions
from washeej.metrics.panel import weekly_panel

PUBLIC = ("customers", "accounts", "product_holdings", "facilities", "balances", "transactions_raw")


def load_public(ds_dir: Path) -> dict[str, pd.DataFrame]:
    return {k: pd.read_parquet(ds_dir / f"{k}.parquet") for k in PUBLIC}


def build(name: str, ds_dir: Path | None = None) -> dict:
    ds_dir = ds_dir or config.dataset_dir(name)
    d = load_public(ds_dir)
    as_of = pd.to_datetime(d["balances"]["date"]).max().date()   # data cut-off = last balance date
    clean, quarantine, rep = validate_transactions(d["transactions_raw"], d["accounts"], as_of=as_of)
    if not rep.reconciles():
        raise RuntimeError(f"validation does not reconcile: {asdict(rep)}")
    out = ds_dir / "clean"
    out.mkdir(exist_ok=True)
    clean.to_parquet(out / "transactions.parquet", index=False)
    quarantine.astype({"value_date": "string"}).to_parquet(out / "quarantine.parquet", index=False)
    panel = weekly_panel(clean, d["customers"], d["product_holdings"], end=str(as_of))
    panel.to_parquet(out / "weekly_panel.parquet", index=False)
    summary = dict(dataset=name, as_of=str(as_of), label=config.SYNTHETIC_LABEL, validation=asdict(rep),
                   panel_rows=len(panel), customers=int(d["customers"].shape[0]))
    (out / "validation_report.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(config.DATASETS))
    print(json.dumps(build(ap.parse_args().dataset), indent=1))

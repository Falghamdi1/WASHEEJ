"""Simulator determinism, end-to-end defect capture, and simulator/detector separation."""
import ast
from pathlib import Path

import pandas as pd
import pytest

from washeej import config

ROOT = config.ROOT
# Code that must never touch ground truth: everything in washeej/ except the simulator and config,
# plus the UI. Only eval/ may read hidden files.
# The team-workbook loader and its validator are ingestion code that must SPLIT the workbook into public
# and hidden parts (and prove the labels are temporally sound), so they are the only other writers.
TRUTH_WRITERS = {ROOT / "washeej" / "team" / "load.py", ROOT / "washeej" / "team" / "validate.py"}
GUARDED = [p for p in (ROOT / "washeej").rglob("*.py") if "sim" not in p.relative_to(ROOT / "washeej").parts
           and p.name != "config.py" and p not in TRUTH_WRITERS] + list((ROOT / "app").rglob("*.py"))


@pytest.mark.parametrize("path", GUARDED, ids=lambda p: str(p.relative_to(ROOT)))
def test_guarded_code_never_reads_hidden_truth(path):
    src = path.read_text(encoding="utf-8")
    for name in config.HIDDEN_FILES + ("scenarios_hidden", "dq_injections_hidden", "sim_params_hidden", "HIDDEN_FILES",
                                       '"hidden"', "'hidden'", "/hidden", "\\hidden", "_hidden.parquet"):
        assert name not in src, f"{path} references hidden ground truth ({name})"
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("washeej.sim"):
            pytest.fail(f"{path} imports simulator module {node.module}")
        if isinstance(node, ast.Import) and any(a.name.startswith("washeej.sim") for a in node.names):
            pytest.fail(f"{path} imports the simulator")


@pytest.fixture(scope="module")
def small_ledger(tmp_path_factory):
    from washeej.sim.generator import generate
    d = tmp_path_factory.mktemp("ledger")
    out = generate("dev", 24, d)
    return d, out


def test_simulator_deterministic(small_ledger, tmp_path):
    from washeej.sim.generator import generate
    d, out = small_ledger
    again = generate("dev", 24, tmp_path)
    pd.testing.assert_frame_equal(out["transactions_raw"], again["transactions_raw"])
    pd.testing.assert_frame_equal(out["scenarios_hidden"], again["scenarios_hidden"])


def test_simulator_customers_only_on_own_accounts(small_ledger):
    _, out = small_ledger
    tx = out["transactions_raw"]
    owner = tx["account_id"].map(out["accounts"].set_index("account_id")["customer_id"])
    ok = owner.isna() | (owner == tx["customer_id"])
    # the only violations allowed are the deliberately injected mismatches
    bad = set(tx.loc[~ok, "txn_id"])
    injected = set(out["dq_injections_hidden"].query("defect == 'customer_mismatch'")["txn_id"])
    assert bad <= injected


def test_pipeline_catches_every_injected_defect(small_ledger):
    from washeej.pipeline import build
    d, out = small_ledger
    summary = build("dev", d)
    assert summary["validation"]["n_input"] == len(out["transactions_raw"])
    q = pd.read_parquet(d / "clean" / "quarantine.parquet")
    clean = pd.read_parquet(d / "clean" / "transactions.parquet")
    dq = out["dq_injections_hidden"]
    must_quarantine = dq[dq.defect.isin(["missing_account", "customer_mismatch", "invalid_date",
                                         "non_sar_currency", "negative_amount"])]
    assert set(must_quarantine.txn_id) <= set(q.txn_id)
    rev = dq[dq.defect == "reversal_pair"].txn_id
    assert not clean.txn_id.isin(rev).any() and not clean.txn_id.isin(rev + "R").any()
    assert not clean.txn_id.duplicated().any()
    # the clean ledger equals the generator's ledger minus the defective rows
    # (exact duplicates keep their original row; every other injected defect leaves the clean set)
    removed = set(dq[dq.defect != "exact_duplicate"].txn_id) | set(rev + "R")
    base_ids = set(out["transactions_raw"].txn_id) - removed
    assert set(clean.txn_id) == base_ids

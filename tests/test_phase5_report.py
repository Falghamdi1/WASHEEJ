"""Phase 5 report: compiled from saved results only, with the 17 sections asked for. SYNTHETIC DATA ONLY."""
import ast
import inspect

import pytest

from eval import phase5_report as R

NEEDED = [R.DI / f"{n}.json" for n in ("phase4_baseline_dev", "phase4_after_onset_sealed_test", "agent_eval_val", "dq_v3")]
SECTIONS = 18                                        # the 17 asked for, then how to reproduce


def test_it_only_reads_saved_results():
    tree = ast.parse(inspect.getsource(R))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert imported <= {"annotations", "json", "sys", "config"}
    attributes = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not attributes & {"SYNTH", "read_parquet", "main_validate", "main_sealed_test"}


@pytest.mark.skipif(not all(p.exists() for p in NEEDED), reason="saved result files are not in git")
def test_report_matches_the_saved_results():
    text = R.build()
    assert text == R.OUT.read_text(encoding="utf-8"), "rerun: python -m eval.phase5_report"
    assert [int(x.split(".")[0][3:]) for x in text.splitlines() if x.startswith("## ") and x[3].isdigit()] == list(range(1, SECTIONS + 1))
    assert "All data are SYNTHETIC" in text and "NOT early warning" in text

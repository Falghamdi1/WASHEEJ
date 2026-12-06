"""Resource guard and lean loader (docs/program/06_Resource_Optimization_Report.md)."""
import json
import time

import pandas as pd
import pytest

from eval import resource_guard as RG
from washeej import config


def test_snapshot_reports_ram_commit_pagefile_disk_and_is_cheap():
    t = time.time()
    for _ in range(20):
        s = RG.snapshot(".")
    assert (time.time() - t) / 20 < 0.25
    for k in ("ram_avail_mb", "pagefile_used_mb", "pagefile_total_mb", "tree_ws_mb", "tree_commit_mb", "proc_peak_ws_mb", "disk_free_gb"):
        assert k in s and s[k] >= 0
    if "commit_limit_mb" in s:
        assert s["commit_mb"] > 0 and s["commit_free_mb"] == s["commit_limit_mb"] - s["commit_mb"]


def test_guard_stops_before_work_when_a_limit_is_not_met_and_keeps_the_log(tmp_path):
    log = tmp_path / "log.jsonl"
    done = []
    with RG.ResourceGuard("t", log=log, interval=0.2, path=tmp_path, min_disk_gb=1e9, gpu=False) as g:
        with pytest.raises(RG.ResourceLow):
            g.check()
        done.append("nothing ran after the check")
    recs = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert recs[0]["event"] == "stop" and "disk free" in recs[0]["reasons"][0] and recs[-1]["event"] == "end"
    assert done


def test_guard_records_a_unit_with_before_after_and_peaks(tmp_path):
    log = tmp_path / "log.jsonl"
    with RG.ResourceGuard("t", log=log, interval=0.1, path=tmp_path, min_disk_gb=0, min_commit_free_mb=0, min_ram_avail_mb=0, gpu=False) as g:
        g.check()
        with g.unit("alloc"):
            x = bytearray(80 * 1024 * 1024)
            x[::4096] = b"1" * len(x[::4096])                  # touch the pages
            time.sleep(0.4)
            del x
        assert g.peaks["tree_ws_mb"] > 0 and g.samples >= 2
    u = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if '"event": "unit"' in l][0]
    assert u["unit"] == "alloc" and u["seconds"] >= 0.3 and u["peaks_during_unit"]["tree_ws_mb"] >= u["before"]["tree_ws_mb"]


bank = "b"
have = (config.SYNTH / f"p7fr_p6v4_{bank}_central_dev1" / "public").exists() and (config.RESULTS / "stage2" / "features" / f"p7fr_p6v4_{bank}_central_dev1.parquet").exists()


@pytest.mark.skipif(not have, reason="development data or cached features not here")
def test_lean_loader_returns_the_same_rows_and_columns_as_the_original():
    from eval import s2_dev as S
    from eval import s2_v2_data as DATA
    lean, full = DATA.load_central(bank), S.load_bank(bank)
    for i in S.SEEDS:
        pd.testing.assert_frame_equal(lean[("central", i)], full[("central", i)], check_exact=True)


def test_supervisor_stops_the_child_tree_when_a_limit_is_not_met_and_logs_it(tmp_path):
    import subprocess
    import sys
    log = tmp_path / "sup.jsonl"
    r = subprocess.run([sys.executable, "-m", "eval.guarded_run", "--label", "t", "--interval", "0.5", "--min-disk-gb", "1000000", "--log", str(log), "--", sys.executable, "-c",
                        "import time; time.sleep(60)"], capture_output=True, text=True, cwd=config.ROOT, timeout=90)
    assert r.returncode == 3 and "STOPPING" in r.stderr
    recs = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert [x["event"] for x in recs] == ["start", "stop", "end"] and recs[-1]["stopped_by_supervisor"]


def test_supervisor_passes_through_the_childs_exit_code_and_reports_peaks(tmp_path):
    import subprocess
    import sys
    log = tmp_path / "sup.jsonl"
    r = subprocess.run([sys.executable, "-m", "eval.guarded_run", "--label", "ok", "--interval", "0.3", "--min-disk-gb", "0", "--min-commit-free-mb", "0", "--min-ram-avail-mb", "0",
                        "--log", str(log), "--", sys.executable, "-c", "import time; x=bytearray(60*1024*1024); x[::4096]=b'1'*len(x[::4096]); time.sleep(1.2); raise SystemExit(0)"],
                       capture_output=True, text=True, cwd=config.ROOT, timeout=90)
    assert r.returncode == 0 and "peak tree working set" in r.stdout
    end = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert end["exit_code"] == 0 and end["peaks"]["tree_ws_mb"] >= 40

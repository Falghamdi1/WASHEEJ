"""Run any WASHEEJ command under a resource supervisor. It samples the child process TREE (RAM, commit, pagefile, disk, GPU VRAM), writes a JSONL log, and
STOPS the tree if disk, system commit or RAM drop under the limits. Nothing is deleted: long jobs here persist each dataset or bank as they go, so a stop is resumable.

  python -m eval.guarded_run --label s0-scoring -- python -m eval.s2_validate score --workers 2
  python -m eval.guarded_run --min-disk-gb 1.0 --min-commit-free-mb 1536 -- python -m eval.s2_v2_run scores

Exit code: the child's, or 3 if the supervisor stopped it (reason in the log and on stderr). Peaks are printed at the end.
Works with the V1-hashed entry points (s2_seeds, s2_validate, s2_s0) without editing them.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import psutil

from eval import resource_guard as RG
from washeej import config

LOG = config.RESULTS / "stage2" / "resource_log.jsonl"


def tree_stats(proc: psutil.Process) -> tuple[int, int]:
    ws = commit = 0
    for q in [proc] + proc.children(recursive=True):
        try:
            mi = q.memory_info()
            ws += mi.rss
            commit += getattr(mi, "pagefile", mi.vms)
        except psutil.Error:
            pass
    return ws // RG.MB, commit // RG.MB


def stop_tree(proc: psutil.Process) -> None:
    kids = proc.children(recursive=True)
    for q in kids + [proc]:
        try:
            q.terminate()
        except psutil.Error:
            pass
    _, alive = psutil.wait_procs(kids + [proc], timeout=15)
    for q in alive:
        try:
            q.kill()
        except psutil.Error:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="run")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--min-disk-gb", type=float, default=1.5)
    ap.add_argument("--min-commit-free-mb", type=int, default=2048)
    ap.add_argument("--min-ram-avail-mb", type=int, default=768)
    ap.add_argument("--log", default=str(LOG))
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        ap.error("give the command after --")
    log = Path(a.log)
    log.parent.mkdir(parents=True, exist_ok=True)
    peaks = dict(tree_ws_mb=0, tree_commit_mb=0)
    low_min = dict(ram_avail_mb=10 ** 9, disk_free_gb=10 ** 9, commit_free_mb=10 ** 9)
    # the start snapshot is taken before the child starts (17 Dec 2026, approved by the user): a cold GPU query took 1.56 s,
    # long enough for a short child to end before the first sample and go unmeasured
    start = RG.snapshot(config.RESULTS, children=False, gpu=True)
    gpu_t = time.time()
    for k in low_min:                                  # minima include the start, so a child shorter than one interval
        if start.get(k) is not None:                   # still reports real values instead of the placeholder
            low_min[k] = min(low_min[k], start[k])
    t0 = time.time()
    p = subprocess.Popen(cmd)
    ps = psutil.Process(p.pid)
    stopped = None
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(event="start", label=a.label, cmd=cmd, snapshot=start)) + "\n")
        fh.flush()
        while p.poll() is None:
            time.sleep(a.interval)
            try:
                ws, cm = tree_stats(ps)
            except psutil.Error:
                break
            s = RG.snapshot(config.RESULTS, children=False, gpu=time.time() - gpu_t >= 30)
            if "gpu_vram_mb" in s:
                gpu_t = time.time()
                peaks["gpu_vram_mb"] = max(peaks.get("gpu_vram_mb") or 0, s["gpu_vram_mb"] or 0)
            peaks["tree_ws_mb"], peaks["tree_commit_mb"] = max(peaks["tree_ws_mb"], ws), max(peaks["tree_commit_mb"], cm)
            for k in low_min:
                if s.get(k) is not None:
                    low_min[k] = min(low_min[k], s[k])
            peaks["system_commit_mb"] = max(peaks.get("system_commit_mb", 0), s.get("commit_mb", 0))
            peaks["pagefile_used_mb"] = max(peaks.get("pagefile_used_mb", 0), s["pagefile_used_mb"])
            low = []
            if s["disk_free_gb"] < a.min_disk_gb:
                low.append(f"disk free {s['disk_free_gb']} GB < {a.min_disk_gb} GB")
            if s.get("commit_free_mb", 10 ** 9) < a.min_commit_free_mb:
                low.append(f"commit free {s['commit_free_mb']} MB < {a.min_commit_free_mb} MB")
            if s["ram_avail_mb"] < a.min_ram_avail_mb:
                low.append(f"RAM available {s['ram_avail_mb']} MB < {a.min_ram_avail_mb} MB")
            if low:
                stopped = "; ".join(low)
                fh.write(json.dumps(dict(event="stop", label=a.label, reasons=low, snapshot=s, tree_ws_mb=ws, tree_commit_mb=cm)) + "\n")
                fh.flush()
                print("STOPPING:", stopped, "(completed units are persisted; rerun to resume)", file=sys.stderr, flush=True)
                stop_tree(ps)
                break
        rc = p.wait() if stopped is None else 3
        end = RG.snapshot(config.RESULTS, children=False, gpu=True)
        fh.write(json.dumps(dict(event="end", label=a.label, seconds=round(time.time() - t0, 1), exit_code=rc, stopped_by_supervisor=stopped, peaks=peaks, minima=low_min, snapshot=end)) + "\n")
    print(f"[{a.label}] exit {rc} in {time.time() - t0:.0f}s | peak tree working set {peaks['tree_ws_mb']} MB, peak tree commit {peaks['tree_commit_mb']} MB, "
          f"max system commit {peaks.get('system_commit_mb')} MB, max pagefile used {peaks.get('pagefile_used_mb')} MB, min disk free {low_min['disk_free_gb']} GB, "
          f"min RAM available {low_min['ram_avail_mb']} MB, GPU VRAM peak {peaks.get('gpu_vram_mb')} MB", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())

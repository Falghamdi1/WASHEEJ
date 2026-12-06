"""Lightweight resource monitor and safeguards for long WASHEEJ runs (Windows-aware). No dependency beyond psutil (already installed).

  with ResourceGuard("v2-scoring", log=OUT/"resource_log.jsonl") as g:
      for bank in banks:
          g.check()                                  # raises ResourceLow BEFORE a unit starts if disk, commit or RAM is critically low
          with g.unit(f"bank {bank}"):               # snapshot before/after, duration, peaks during the unit -> one JSONL line, flushed
              ...

What it records (a sample every `interval` seconds on one daemon thread, a few milliseconds each, no arrays kept):
  RAM available, system commit charge / limit / peak (GetPerformanceInfo), pagefile usage (psutil.swap_memory = Windows pagefile),
  this process tree's working set and commit, peak working set / peak commit of this process, disk free, GPU VRAM (nvidia-smi, every 30 s).
Safeguards: `ResourceLow` is raised by check() when free disk, free commit or available RAM falls under the limits. Nothing is deleted
or discarded: callers persist each unit's result before the next check, so a stop leaves a resumable state.
"""
from __future__ import annotations

import ctypes
import json
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import psutil

GB = 1024 ** 3
MB = 1024 ** 2


class ResourceLow(RuntimeError):
    """Raised before a unit of work when the machine is too close to a hard limit; completed units are already persisted."""


class _PerfInfo(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("CommitTotal", ctypes.c_size_t), ("CommitLimit", ctypes.c_size_t), ("CommitPeak", ctypes.c_size_t),
                ("PhysicalTotal", ctypes.c_size_t), ("PhysicalAvailable", ctypes.c_size_t), ("SystemCache", ctypes.c_size_t), ("KernelTotal", ctypes.c_size_t),
                ("KernelPaged", ctypes.c_size_t), ("KernelNonpaged", ctypes.c_size_t), ("PageSize", ctypes.c_size_t), ("HandleCount", ctypes.c_ulong),
                ("ProcessCount", ctypes.c_ulong), ("ThreadCount", ctypes.c_ulong)]


def commit_info() -> dict:
    """System commit charge in MB (Windows). Returns {} elsewhere."""
    try:
        pi = _PerfInfo()
        pi.cb = ctypes.sizeof(pi)
        if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(pi), pi.cb):
            return {}
        pg = pi.PageSize
        return dict(commit_mb=pi.CommitTotal * pg // MB, commit_limit_mb=pi.CommitLimit * pg // MB, commit_peak_mb=pi.CommitPeak * pg // MB)
    except Exception:
        return {}


def gpu_vram_mb() -> int | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
        return int(out.stdout.strip().splitlines()[0]) if out.returncode == 0 and out.stdout.strip() else None
    except Exception:
        return None


def snapshot(path: str | Path = ".", children: bool = True, gpu: bool = False) -> dict:
    p = psutil.Process()
    vm, sw = psutil.virtual_memory(), psutil.swap_memory()
    procs = [p] + (p.children(recursive=True) if children else [])
    ws = commit = 0
    for q in procs:
        try:
            mi = q.memory_info()
            ws += mi.rss
            commit += getattr(mi, "pagefile", mi.vms)
        except psutil.Error:
            pass
    mi = p.memory_info()
    s = dict(t=round(time.time(), 1), ram_avail_mb=vm.available // MB, ram_total_mb=vm.total // MB, pagefile_used_mb=sw.used // MB, pagefile_total_mb=sw.total // MB,
             tree_ws_mb=ws // MB, tree_commit_mb=commit // MB, proc_peak_ws_mb=getattr(mi, "peak_wset", mi.rss) // MB,
             proc_peak_commit_mb=getattr(mi, "peak_pagefile", getattr(mi, "pagefile", mi.vms)) // MB, disk_free_gb=round(shutil.disk_usage(path).free / GB, 2))
    s |= commit_info()
    if "commit_limit_mb" in s:
        s["commit_free_mb"] = s["commit_limit_mb"] - s["commit_mb"]
    if gpu:
        s["gpu_vram_mb"] = gpu_vram_mb()
    return s


class ResourceGuard:
    def __init__(self, label: str, log: str | Path | None = None, interval: float = 5.0, path: str | Path = ".", min_disk_gb: float = 1.5,
                 min_commit_free_mb: int = 2048, min_ram_avail_mb: int = 768, gpu: bool = True):
        self.label, self.interval, self.path, self.gpu = label, interval, path, gpu
        self.limits = dict(min_disk_gb=min_disk_gb, min_commit_free_mb=min_commit_free_mb, min_ram_avail_mb=min_ram_avail_mb)
        self.log = Path(log) if log else None
        self.peaks: dict = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.samples = 0
        self._last_gpu = 0.0

    # -- sampling ----------------------------------------------------------------------------------------------------------------
    def _fold(self, s: dict) -> None:
        for k, f in (("tree_ws_mb", max), ("tree_commit_mb", max), ("commit_mb", max), ("pagefile_used_mb", max), ("gpu_vram_mb", max),
                     ("ram_avail_mb", min), ("disk_free_gb", min), ("commit_free_mb", min)):
            if s.get(k) is not None:
                self.peaks[k] = f(self.peaks[k], s[k]) if k in self.peaks else s[k]
        for k in ("proc_peak_ws_mb", "proc_peak_commit_mb"):
            self.peaks[k] = max(self.peaks.get(k, 0), s.get(k, 0))

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            use_gpu = self.gpu and time.time() - self._last_gpu >= 30
            if use_gpu:
                self._last_gpu = time.time()
            self._fold(snapshot(self.path, gpu=use_gpu))
            self.samples += 1

    def __enter__(self):
        self._fold(snapshot(self.path, gpu=self.gpu))
        self._thread = threading.Thread(target=self._loop, name="resource-guard", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=self.interval + 2)
        self._fold(snapshot(self.path, gpu=self.gpu))
        self._write(dict(event="end", label=self.label, samples=self.samples, peaks=self.peaks, aborted=bool(exc[0])))
        return False

    def _write(self, rec: dict) -> None:
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, default=float) + "\n")
                fh.flush()

    # -- safeguards --------------------------------------------------------------------------------------------------------------
    def check(self) -> dict:
        s = snapshot(self.path)
        low = []
        if s["disk_free_gb"] < self.limits["min_disk_gb"]:
            low.append(f"disk free {s['disk_free_gb']} GB < {self.limits['min_disk_gb']} GB")
        if "commit_free_mb" in s and s["commit_free_mb"] < self.limits["min_commit_free_mb"]:
            low.append(f"commit free {s['commit_free_mb']} MB < {self.limits['min_commit_free_mb']} MB")
        if s["ram_avail_mb"] < self.limits["min_ram_avail_mb"]:
            low.append(f"RAM available {s['ram_avail_mb']} MB < {self.limits['min_ram_avail_mb']} MB")
        if low:
            self._write(dict(event="stop", label=self.label, reasons=low, snapshot=s))
            raise ResourceLow("; ".join(low) + " (completed units are persisted; rerun to resume)")
        return s

    @contextmanager
    def unit(self, name: str):
        t0, before = time.time(), snapshot(self.path, gpu=self.gpu)
        base_peaks = dict(self.peaks)
        self.peaks = {}
        self._fold(before)
        try:
            yield
        finally:
            after = snapshot(self.path, gpu=self.gpu)
            self._fold(after)
            self._write(dict(event="unit", label=self.label, unit=name, seconds=round(time.time() - t0, 1), before=before, after=after, peaks_during_unit=dict(self.peaks)))
            for k, v in self.peaks.items():                         # keep run-wide peaks
                lo = k in ("ram_avail_mb", "disk_free_gb", "commit_free_mb")
                base_peaks[k] = (min if lo else max)(base_peaks[k], v) if k in base_peaks else v
            self.peaks = base_peaks

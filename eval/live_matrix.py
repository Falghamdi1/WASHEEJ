"""The live-simulation test matrix: every check on every dataset, written down whether it passes or not. SYNTHETIC DATA.

  python -m eval.live_matrix [name ...]        # default: the ten datasets in MATRIX; results in docs/platform/live/

For each dataset: load and check; replay (all of it, or the last WINDOW months for the large ones); then
  chronological      queue days never go back; events are in processing-day order
  complete           every queued record counted once
  unchanged detector the replay's alerts equal a batch run of the same detector on the same (checked) records
  no answer key      no file under hidden/ opened during load or replay (every reader watched)
  missing != zero    every missing monthly figure in the source is still missing in what the detector saw
  no future          the detector never saw a month or message after the processing day (asserted at every run)
  controls           pause, resume, reset and completion on a short window
  reproducible       the same short window twice gives the same events
then, only after the replay, the answer-key evaluation (eval/live_eval.py).
"""
from __future__ import annotations

import builtins
import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from washeej import config
from washeej.live import sources
from washeej.live.lab import LabEngine, LabRunner
from washeej.team.context import TeamContext, classify_events

OUT = config.ROOT / "docs" / "platform" / "live"
# test -> dataset, window start (None = whole dataset)
MATRIX = [
    ("1 original demonstration dataset", "team_v1", None),
    ("2 improved synthetic dataset (v2x, 1,000 customers)", "team_v2x_dev1", None),
    ("3 development dataset (with feed coverage)", "team_gen_dev", None),
    ("4 different population (1,500 customers, other period)", "p6v4_a_central_dev1", "2026-01-01"),
    ("5 additional event types (raw transaction, balance, payroll, facility feeds)", "team_v41_central_dev1", "2025-10-01"),
    ("6 missing and delayed sources (no messages, missing months, late balances)", "p6v4_d_central_dev1", "2026-01-01"),
    ("7 healthy customers only", "lab_healthy_s91001", None),
    ("8 stable and seasonal customers only", "lab_stable_seasonal", None),
    ("9 recovery and distress scenarios", "lab_recovery_s91002", None),
    ("10 newly generated, never used before", "lab_new_s91003", None),
    ("11 steady data imported from CSV (no-alert check)", "imported_steady_demo", None),
    ("12 generated steady-only population (v2 generator)", "lab_steady_s92001", None),
]
OPENED: list[str] = []


class Watch:
    """Record every file opened under a hidden/ folder (or named *_hidden*) while active."""

    def __enter__(self):
        self.saved = builtins.open, pd.read_parquet, pq.read_table, pq.read_schema, pq.read_metadata, pq.ParquetFile

        def wrap(fn):
            def inner(path, *a, **k):
                p = str(path).replace("\\", "/")
                if "/hidden/" in p or "_hidden" in p:
                    OPENED.append(p)
                return fn(path, *a, **k)
            return inner
        builtins.open, pd.read_parquet, pq.read_table, pq.read_schema, pq.read_metadata = (wrap(f) for f in self.saved[:5])
        return self

    def __exit__(self, *a):
        builtins.open, pd.read_parquet, pq.read_table, pq.read_schema, pq.read_metadata, pq.ParquetFile = self.saved


def signature(e: LabEngine) -> list:
    return [(x.type, x.customer_id, x.case_id, x.data_date) for x in e.events if not x.type.startswith("sim.")]   # not the start/pause notes


def run_one(test: str, name: str, window: str | None) -> dict:
    r = dict(test=test, dataset=name, window_start=window, checks={}, failures=[])
    ok = lambda k, v, why="": (r["checks"].__setitem__(k, bool(v)), None if v else r["failures"].append(f"{k}: {why}"))
    t0 = time.perf_counter()
    del OPENED[:]
    with Watch():
        frames, feeds, rep = sources.load(name)
        r["report"] = dict(compatible=rep.compatible, errors=rep.errors, warnings=rep.warnings, fixes=rep.fixes, sources=rep.sources,
                           summary=rep.summary)
        ok("loads", frames is not None, "; ".join(rep.errors))
        if frames is None:
            return r
        e = LabEngine(name, start=window, loaded=(frames, feeds, rep))
        t1 = time.perf_counter()
        e.run_until()
        r["seconds_replay"] = round(time.perf_counter() - t1, 1)
    r["seconds_load"] = round(t1 - t0, 1)
    r["records"] = e.n_records
    r["by_source"] = e.by_source_total
    r["stats"] = {k: v for k, v in e.stats.items() if k != "wall_seconds"}
    r["events_by_type"] = dict(sorted(e.by_type.items()))
    ok("no answer key opened", not OPENED, ", ".join(OPENED[:3]))
    ok("finished", e.finished and e.status == "completed")
    ok("chronological", bool((np.diff(e.q_day) >= 0).all()) and [x.sim_date for x in e.events] == sorted(x.sim_date for x in e.events))
    ok("every record counted once", e.stats["records_processed"] == e.n_records == sum(e.by_source.values()),
       f"{e.stats['records_processed']} vs {e.n_records}")
    ok("no processing errors", e.stats["processing_errors"] == 0, f"{e.stats['processing_errors']} errors")
    ok("no future data (asserted each run)", e.stats["future_checks"] == e.stats["detection_runs"] > 0)
    # the same detector on the same records, all at once
    f = dict(frames, events=classify_events(frames["events"]))
    batch = TeamContext.from_frames(name, f, run_detection=True)
    first = pd.Timestamp(e._months.iloc[0]) if window is None else (pd.Timestamp(window) - pd.DateOffset(months=1)).to_period("M").to_timestamp()
    want = {a.alert_id for a in batch.alerts if pd.Timestamp(a.as_of).to_period("M").to_timestamp() >= first}
    got = set(e.alerts)
    ok("same alerts as the batch detector", want == got, f"batch {len(want)}, replay {len(got)}, only batch {sorted(want - got)[:3]}, only replay {sorted(got - want)[:3]}")
    r["alerts"] = len(got)
    # missing stays missing
    fig = [c for c in sources.MONTHLY_FIGURES if c in frames["monthly"]]
    src_nan = int(frames["monthly"][fig].isna().sum().sum())
    seen_nan = int(e.ctx.monthly[fig].isna().sum().sum())
    ok("missing values not turned into zero", src_nan == seen_nan, f"source {src_nan} missing, detector saw {seen_nan}")
    r["missing_values"] = src_nan
    cov = frames["coverage"]
    if cov is not None:
        lo = first
        expect = int(((cov.status != "received") & (cov.month >= lo)).sum())
        ok("every missing month reported", e.by_type.get("dq.missing_month", 0) == expect, f"{e.by_type.get('dq.missing_month', 0)} vs {expect}")
    r["cases"] = dict(open=e.stats["cases_open"], updated=e.stats["cases_updated"], raised=e.stats["level_raised"], lowered=e.stats["level_lowered"],
                      inconclusive=e.stats["cases_inconclusive"], no_case_needed=e.stats["cases_suppressed"],
                      no_current_detection=e.stats["no_current_detection"])
    # controls, pace and reproducibility on a short window (last two months)
    short = str((pd.Timestamp(e._months.iloc[-1]) - pd.DateOffset(months=1)).date())
    ref = LabEngine(name, start=short, loaded=(frames, feeds, rep))
    ref.run_until()
    lr = LabRunner()
    lr.engine = LabEngine(name, start=short, loaded=(frames, feeds, rep))
    lr.speed("record", 400)                                  # record by record first ...
    lr.start()
    time.sleep(0.4)
    lr.pause()
    paused = lr.state()
    lr.speed("day", 0)                                       # ... then day by day at full speed
    lr.start()
    for _ in range(36000):
        if not lr.running:
            break
        time.sleep(0.05)
    done = lr.state()["status"] == "completed"
    ok("same results at any pace", set(lr.engine.alerts) == set(ref.alerts) and
       {k: v.concern for k, v in lr.engine.cases.items()} == {k: v.concern for k, v in ref.cases.items()})
    lr.reset()
    after_reset = lr.state()["position"] == 0 and lr.state()["status"] == "ready"
    lr.engine.run_until()
    ok("pause, resume, reset, complete", paused["status"] == "paused" and 0 < paused["position"] < paused["total"] and done and after_reset,
       f"paused={paused['status']}@{paused['position']}/{paused['total']} done={done} reset={after_reset}")
    ok("reproducible", signature(ref) == signature(lr.engine))
    # evaluation, only now
    from eval.live_eval import evaluate
    ev = evaluate(e, save=True)
    r["evaluation"] = {k: ev.get(k) for k in ("answer_key", "customers", "decline_customers", "healthy_customers", "cases", "concern_distribution",
                                             "decline_warned_in_time", "decline_any_warning", "healthy_with_rm_case", "healthy_with_warning",
                                             "warning_precision", "inconclusive_cases", "note")}
    r["seconds_total"] = round(time.perf_counter() - t0, 1)
    r["passed"] = not r["failures"]
    return r


def main(names: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "matrix_results.json"
    results = json.loads(path.read_text(encoding="utf-8")).get("results", {}) if path.exists() and names else {}
    todo = [m for m in MATRIX if not names or m[1] in names]
    unsupported = [d for d in sources.discover() if d["compatible"] is False]
    if any(n == "imported_steady_demo" for _, n, _ in todo) and not (config.SYNTH / "imported_steady_demo").exists():
        d = config.ROOT / "docs" / "platform" / "live" / "sample_import"          # made by tools/live/make_steady_csv.py
        frames = {k: pd.read_csv(d / f"{k}.csv", dtype=str) for k in ("customers", "monthly", "products", "events")}
        checked, rep = sources.check(frames, "imported_steady_demo")
        sources.save_import("steady_demo", checked, rep)
    for test, name, window in todo:
        print(f"== {test}: {name}", flush=True)
        try:
            res = run_one(test, name, window)
        except Exception as err:
            res = dict(test=test, dataset=name, passed=False, failures=[f"crashed: {err}"], trace=traceback.format_exc()[-2000:])
        results[name] = res
        print(json.dumps({k: res.get(k) for k in ("passed", "failures", "records", "alerts", "seconds_total")}, default=str), flush=True)
        path.write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, results=results,
                                        unsupported=[dict(name=d["name"], reason=d.get("reason")) for d in unsupported]),
                                   indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])

# WASHEEJ: memory pressure, pagefile growth and disk resources (technical report)

7 Dec 2026 (machine clock 6 Dec 2026, evening), branch `post-hackathon`. Windows 11 Pro, 16,108 MB RAM, GPU "NVIDIA GeForce RTX 3070 Laptop GPU" with 8,192 MiB, C: drive 476 GB. Everything here is **measured**
unless it says "reconstruction". Nothing was killed, restarted, deleted or reconfigured to produce it: the full suite was allowed to finish, `pagefile.sys` and virtual memory settings were not touched, no dataset or report was deleted
(one exception below: my own 86 MB temporary generation probe), the engine and the V1 frozen files are unchanged, nothing was pushed.

## 1. Root cause (short)

1. The machine carries a **very high baseline of system commit charge** (about 48 GB with nothing of ours running; per-process private memory accounts for only 17.8 to 18.7 GB of it, about 30 GB has no owner visible with user-level tools),
   so only **11 to 14 GB of commit headroom** is left under a 62,035 MB commit limit (16,108 MB RAM plus a 45,926 MB system-managed pagefile).
2. **The full test suite alone** needs up to **8.1 GB of commit and 6.3 GB of RAM** (peak, measured), which takes available RAM down to **873 MB** and system commit to within **3.7 GB** of the limit. Anything run beside it
   (four bank-scoring processes at 2.2 to 2.5 GB commit each, three generation workers at 2.65 GB each) exhausts the headroom. The system recorded a **commit peak of 62,761 MB, above the 62,034 MB limit**.
3. The 45.9 GB pagefile is an **allocation**, not heavy use: actual use is 1.9 to 2.5 GB (peak 3.8 GB since boot), pages written out per second were 0, disk time 0.3%. Its size is system-managed and sits on a disk that is 99 to 100% full,
   which is why disk-full errors appear whenever anything is written during a memory-heavy episode. The mechanism behind the transient multi-GB disk drops was **not directly observed** (section 2.5).

It is **not** Python memory leaks, **not** the GPU, **not** disk I/O saturation, and the evaluation code itself is light when run one process at a time.

## 2. Investigation (read-only)

### 2.1 Windows memory and pagefile

| Quantity | Measured |
|---|---|
| Physical RAM | 16,108 MB; free 4.9 to 6.5 GB while only the suite ran, minimum **873 MB** during the suite |
| Commit limit | 62,035 MB (RAM + pagefile) |
| Committed (nothing of ours running / suite running) | 48.1 GB / 50.7 to 56.4 GB (suite peak) |
| Commit peak since boot | **62,761 MB (above the limit)** |
| Pagefile | allocated **45,926 MB** (`AutomaticManagedPagefile = True`); current use 1.9 to 2.5 GB (4.4%); peak 3,833 MB (8.3%) |
| Paging activity (4 samples, 2 s) | pages output 0/s, pages input 8.8/s (max 16), page faults 7,900/s |
| Disk activity | disk time 0.3%, queue length 0, 132 KB/s: **no I/O saturation** |
| Kernel pools, cache | paged 1.0 GB, nonpaged 0.7 GB, file cache 0.4 GB, standby 1.7 GB |

**Allocation against use:** the pagefile is 45.9 GB on disk but holds about 2 GB. Its size follows the commit demand, not the paging.

### 2.2 Who owns the commit

Sum of per-process private commit: 17.8 GB (performance counters) and 18.7 GB (WMI, all 343 processes). System committed: 48 to 51 GB. **About 30 GB is unattributed.** Ruled out with counters: GPU (total committed
1.2 GB, shared 0.75 GB; VRAM used 68 to 103 MB; WASHEEJ code does not use the GPU, LightGBM runs on the CPU), kernel pools (1.7 GB), drivers (95 MB), WSL or Hyper-V (`vmmem` not present), our Python processes (largest 2.7 to 3.7 GB, the test runner).
Background applications account for roughly 4 GB of commit (Xbox app 745 MB, Claude desktop about 0.7 GB per window, Chrome, Discord, Voicemod, Qt and Edge web views). Attributing the rest needs RamMap or poolmon (Sysinternals, administrator): **not
downloaded or run**.

### 2.3 What each of our workloads needs (one process, alone, under the monitor)

| Workload | Time | Peak working set | Peak commit | Disk change |
|---|---|---|---|---|
| Full test suite (740 tests) | 922 s | **6,304 MB** | **8,072 MB** | 0.14 GB (min free 3.85 GB) |
| Generate one v4 dataset (bank A, central, no delivery files) | 97 s | 1,899 MB | 2,648 MB | the dataset, 86 MB |
| First-release copy of one dataset | 4 s | 1,338 MB | 2,134 MB | about 0 |
| V2 scoring, one bank, original loader | 43.0 s | 1,084 MB | 2,476 MB | 0.01 GB |
| V2 scoring, one bank, lean loader | 42.6 s | **732 MB** | **2,152 MB** | 0.01 GB |
| V2 scoring, four banks in sequence (lean) | 103 s (3 banks) | **792 MB** | **2,200 MB** | min free 4.39 GB |
| S0 engine scoring, one worker (earlier process listing, not under the monitor) | about 16 min per dataset | about 570 MB | not measured | cache files |

No growth across sequential banks (peaks 458 to 792 MB): **no leak, models are released** between banks.

### 2.4 Reconstruction of the two failures (the failing runs were not instrumented)

- *Validation generation, 3 workers:* 3 x 2.65 GB commit = 8 GB on top of 48 to 51 GB baseline, plus applications, reaches the limit. Free disk fell from 13 GB to 0 during the run and recovered to 9.2 GB when the
  processes were stopped, while the dataset folder had grown only 1.8 GB.
- *V2 scoring, 4 processes beside the suite:* 4 x 2.2 to 2.5 GB + the suite's 8.1 GB peak = 17 to 18 GB of commit on 48 to 51 GB baseline: over the 62 GB limit. Free disk fell from 6.8 to 2.1 GB.
  It stayed at 2.1 GB after the four processes were stopped and rose to 4.0 GB when the suite ended.

### 2.5 What is not explained

- The **mechanism** of the transient multi-GB disk drops: single-process runs changed free disk by at most 0.15 GB, so the drops are tied to the concurrent memory episodes, but no file or pagefile growth was observed
  directly (the pagefile stayed at 45,926 MB in every snapshot). Candidates not ruled out: pagefile-backed commit accounting, temporary files from concurrent jobs. Needs Process Monitor (Sysinternals, administrator): not run.
- The **30 GB of baseline commit** (section 2.2).

## 3. Pipeline audit (code read, no change to the engine)

| Finding | Effect | Action |
|---|---|---|
| `s2_dev.load_bank` builds all nine regime datasets and rewrites label tables, but V2 transfer work scores only the central regime | 3x more rows than needed | new `eval/s2_v2_data.load_central` (central only, labels read not rewritten) |
| `ProcessPoolExecutor` entry points (`s2_seeds`, `s2_s0`, `s2_validate`, `early_eval` with 4 workers by default) accept any worker count and check nothing | an unbounded multiple of 0.6 to 2.7 GB | `eval/guarded_run.py` supervises any command; `eval/s2_v2_run.py` is sequential (1 worker) |
| `p7_dev._LOADED` is a module-level dict that keeps every dataset's frames | tens of MB per bank, only a problem for very long multi-split sessions; no leak observed | none (not hashed-safe to edit; not needed) |
| `p7_harness.first_release`, feature builds read whole transaction tables | 1.3 GB working set per dataset, 4 s; fine one at a time | none; run one at a time |
| Hashed V1 files cannot be edited without breaking `test_frozen_models_code_and_engine_are_unchanged` | blocks in-place fixes of `s2_dev`, `s2_validate`, `s2_seeds` | new files only |
| The test suite is the largest single consumer (6.3 GB RAM, 8.1 GB commit) | dominates the budget | unchanged (it exercises the engine and the frozen files); schedule it alone |

## 4. Code changes (all new files, nothing existing edited)

- `eval/resource_guard.py`: `snapshot()`, `ResourceGuard` (a sampler thread every 5 s, about 9 ms per sample, nothing retained; `check()` raises `ResourceLow` before a unit starts when disk, commit or RAM is under the limits; `unit()` logs
  before/after, duration and peaks to JSONL). Records RAM, system commit and limit, pagefile use (`psutil.swap_memory`), process tree working set and commit, peak working set and commit, disk free and GPU VRAM (`nvidia-smi`, every 30 s).
- `eval/guarded_run.py`: runs any command under the same monitor, samples the child tree, **stops the tree** (terminate, then kill after 15 s) if disk < 1.5 GB, commit free < 2 GB or RAM < 768 MB (configurable), exit code 3, reason in the log and on stderr.
  Works with the hashed entry points without editing them. Nothing is deleted; the long jobs persist each dataset or bank, so a stop is resumable.
- `eval/s2_v2_data.py`: central-only loader, identical content to `s2_dev.load_bank`.
- `eval/s2_v2_run.py`: sequential, resumable bank runner with per-bank cleanup (`del`, `gc.collect()`), guard check before each bank, one log line per bank.
- `tests/test_resource_guard.py`: 6 tests (snapshot content and cost; the guard stops before work and keeps the log; unit logging; the lean loader equals the original; the supervisor stops a child tree and passes exit codes and peaks through).
- Resource log: `data/processed/analysis_results/stage2/resource_log.jsonl` (and `v2/resource_log*.jsonl`), not in git.

## 5. Verification

- **Identical results:** the out-of-fold scores of bank A computed with the original loader and with the lean loader are **exactly equal** (161,570 rows x 10 columns, `assert_frame_equal(check_exact=True)`; the parquet files have
  the same SHA-256). Same data, models, seeds, features and thresholds: the mathematics is unchanged.
- **Full suite after the changes:** 740 tests, **0 failures, 0 errors, 4 skipped** (the same four that need data not in this folder), run alone under the supervisor. The three Phase 8 switch-off fingerprints and the frozen-file tests pass;
  engine code hash `c16d776a4916d3e2`; `washeej/` unchanged.

## 6. Before and after

| | Before | After |
|---|---|---|
| V2 scoring, one bank | 1,084 MB working set, 2,476 MB commit | **732 MB (-32%), 2,152 MB (-13%)**, same 43 s |
| V2 scoring, four banks | four processes at once beside the suite: about 9 to 10 GB commit, over the commit limit | **one at a time: 792 MB working set, 2.2 GB commit peak; system commit never above 50.8 GB; RAM available never under 6.2 GB** |
| Safeguards | none; a full disk or commit limit was found by failure | disk, commit and RAM checked before each bank and every 2 s for supervised jobs; stop is logged and resumable |
| Monitoring | none | per-bank log of RAM, commit, pagefile, disk, GPU VRAM and duration |

**Not claimed:** the 30 GB baseline commit and the transient disk drops are not fixed, only avoided by keeping our own commit small and sequential.

## 7. Remaining limitations

- Baseline commit (about 30 GB) and the disk-drop mechanism are unexplained (section 2.5).
- The suite still needs 6.3 GB RAM and 8.1 GB commit, and on this machine leaves 873 MB of RAM at its worst moment.
- The disk is 99 to 100% full (4.4 GB free of 476 GB); validation generation needs about 4.2 GB plus its peak.
- The hashed V1 entry points still accept a large worker count; they are safe only under `guarded_run` or with 1 to 2 workers.
- The generation and S0-scoring figures are single-worker measurements; the S0 worker commit was not measured.

## 8. Recommended safe configuration

- **Run the full suite alone.** Before it, close background applications that hold commit (Xbox app, Discord, Voicemod, browsers, web views: about 4 GB or more) and have at least 7 GB RAM and 8 GB commit free.
- **V2 scoring:** `python -m eval.guarded_run --label v2 -- python -m eval.s2_v2_run scores` (one bank at a time, one worker).
- **S0 scoring and first-release copies:** `--workers 2` at most, under `eval.guarded_run` (about 0.6 GB working set per worker).
- **Dataset generation:** `--workers 1`, at most 2, under `eval.guarded_run --min-disk-gb 2.5` (2.65 GB commit per worker plus 90 to 180 MB per dataset).
- Defaults of the supervisor: stop at disk under 1.5 GB, commit free under 2 GB, RAM available under 768 MB. Raise the disk limit before generation or the sealed test.
- **Decisions for the user, not done here:** free disk (WASHEEJ is 29 GB: `WASHEEJ_HANDOVER` 19 GB with 385 datasets, `WASHEEJ_PROGRAM` 7.7 GB, backups 1.4 GB; the user profile holds about 450 GB of other data); consider a fixed pagefile size on a drive with space (needs administrator);
  approve downloading RamMap or Process Monitor to attribute the baseline commit and the disk drops.

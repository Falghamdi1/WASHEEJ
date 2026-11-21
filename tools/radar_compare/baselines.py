"""Scratch: WASHEEJ's own naive baselines (CLAUDE.md rule 7) on a dataset folder, via eval.benchmark.system_flags. Saves fires per baseline."""
import sys
from pathlib import Path
sys.path.insert(0, ".")
import pandas as pd
from washeej.team.context import TeamContext
from eval import benchmark as B
SP = Path(sys.argv[1]); name = sys.argv[2]; d = Path(sys.argv[3])
ctx = TeamContext.load(name, ds_dir=d, run_detection=True)
cases = pd.read_parquet(SP / f"wcases_{name}.parquet").assign(priority=0.0)
f = B.system_flags(ctx, cases)
keep = ["RM rule: money in -20%", "RM rules combined (any of the four)", "Detector only: level6", "Detector only: lag12"]
out = pd.concat([f[k][["customer_id", "month"]].assign(system=k) for k in keep], ignore_index=True)
out.to_parquet(SP / f"wbase_{name}.parquet", index=False); print(name, out.groupby("system").size().to_dict())

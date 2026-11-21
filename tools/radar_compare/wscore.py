"""Scratch: WASHEEJ (unchanged) detection + loop_eval scoring on a dataset folder. Outputs to scratch only."""
import sys, json, time
from pathlib import Path
sys.path.insert(0, ".")
import pandas as pd
SP = Path(sys.argv[1]); name = sys.argv[2]; group = sys.argv[3]
from washeej.team.context import TeamContext
from eval import research_early as R, loop_eval as L, benchmark as B
d = SP / "wsynth" / name
t = time.time()
ctx = TeamContext.load(name, ds_dir=d, run_detection=True)
print("alerts", len(ctx.alerts), round(time.time()-t), flush=True)
cases = R.case_table(ctx)
cases.to_parquet(SP / f"wcases_{name}.parquet", index=False)
truth = pd.read_parquet(d / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
g = L.GROUPS[group]
out = {}
for tier, sel in (("warning", B.WARN), ("any_rm_case", B.RM)):
    fires = cases[cases.concern.isin(sel)][["customer_id", "month"]]
    out[tier] = L.summarise_system(fires, truth, g["decline"], g["healthy"], g["other"])
    out[tier]["fires_n"] = int(len(fires))
(SP / f"wscore_{name}.json").write_text(json.dumps(B._jsonable(out), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
print("done", round(time.time()-t))

"""V1 on validation (doc 27 section 7; user, 22 Dec 2026: "Measure both"). SYNTHETIC DATA ONLY.
Stage 4 T1 fingerprints (eval.s4_agent.fingerprint: every alert's diagnosis, gated English and Arabic template report,
gate result, concern, primary explanation, breadth, ten-question check) with WASHEEJ_MISSING_V2 unset, S4 unset and GE.
  --code start : run with the working folder at the scratch export of 1e530ea (washeej/ and eval/), PYTHONPATH=.
  --code frozen: run from WASHEEJ_MSV2 (frozen 82ff7e7)
Writes data/processed/analysis_results/msv2/v1_val_{code}.json in WASHEEJ_MSV2 (or --out FILE for a check)."""
import pincheck
pincheck.check()            # refuse to run if doc 27a or 27a_validation/ differs from the pins

import argparse, json, os, pathlib, time
for k in ("WASHEEJ_MISSING_V2", "WASHEEJ_AGENT_S4", "WASHEEJ_AGENT_P8"):
    os.environ.pop(k, None)
from washeej import config
from eval import s4_agent as S

ap = argparse.ArgumentParser()
ap.add_argument("--code", choices=("start", "frozen"), required=True)
ap.add_argument("--datasets", default="team_msv2_val_1,team_msv2_val_2,team_msv2_val_3")
ap.add_argument("--out")
a = ap.parse_args()
MSV2 = pathlib.Path(__file__).resolve().parents[3]
if a.code == "start":
    assert config.ROOT.resolve() != MSV2.resolve(), "start code must run from the export"
    marker = (config.ROOT / "START_COMMIT").read_text(encoding="utf-8").strip()
    assert marker.startswith("1e530ea"), marker
else:
    assert config.ROOT.resolve() == MSV2.resolve(), "frozen code runs from WASHEEJ_MSV2"
    marker = "frozen 82ff7e7"
out = pathlib.Path(a.out) if a.out else MSV2 / "data" / "processed" / "analysis_results" / "msv2" / f"v1_val_{a.code}.json"
assert not out.exists(), f"{out} exists: recorded once"
names = a.datasets.split(",")
res = dict(label=config.SYNTHETIC_LABEL, code=a.code, root=str(config.ROOT), source=marker, datasets=names)
for key, value in (("unset", None), ("GE", "GE")):
    if value is None:
        os.environ.pop("WASHEEJ_AGENT_S4", None)
    else:
        os.environ["WASHEEJ_AGENT_S4"] = value
    res[key] = {n: S.fingerprint(n) for n in names}
    print(a.code, key, json.dumps(res[key]), flush=True)
os.environ.pop("WASHEEJ_AGENT_S4", None)
res["recorded"] = time.strftime("%Y-%m-%d %H:%M:%S")
out.write_text(json.dumps(res, indent=1), encoding="utf-8")

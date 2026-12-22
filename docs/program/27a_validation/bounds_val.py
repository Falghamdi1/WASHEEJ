"""V2 (ii) on validation (doc 27 section 7; user, 22 Dec 2026: "Measure both"). SYNTHETIC DATA ONLY.
Runs the frozen `eval.msv2.main_bounds` unchanged. That function refuses non-development data
(`assert args.dataset in DEVELOPMENT`); here, in this process only, the validation names are added to that tuple.
Nothing under washeej/ or eval/ changes.
  python docs/program/27a_validation/bounds_val.py --dataset team_msv2_val_N
  python docs/program/27a_validation/bounds_val.py --dataset team_v41_central_dev1 --out-dir DIR   (equivalence check)"""
import pincheck
pincheck.check()            # refuse to run if doc 27a or 27a_validation/ differs from the pins

import argparse
import pathlib
import eval.msv2_seeds as MV2
from eval import msv2 as H

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--out-dir")
a = ap.parse_args()
assert a.dataset in MV2.VALIDATION or (a.out_dir and a.dataset in MV2.DEVELOPMENT), "validation data, or development data to another folder"
if a.out_dir:
    H.OUT = pathlib.Path(a.out_dir)
else:
    assert not (H.OUT / f"bounds_{a.dataset}.json").exists(), "recorded once"
MV2.DEVELOPMENT = MV2.DEVELOPMENT + MV2.VALIDATION
H.main_bounds(argparse.Namespace(dataset=a.dataset))

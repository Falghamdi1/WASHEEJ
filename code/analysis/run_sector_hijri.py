"""Run hijri_test.py once per sector column of pos_selected_sectors_weekly.csv.
Usage: python3 -I code/analysis/run_sector_hijri.py data/original/pos_selected_sectors_weekly.csv
Writes temporary d,v files under a temp dir and prints each sector's output."""
import sys, subprocess, tempfile, os
import pandas as pd
df = pd.read_csv(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
with tempfile.TemporaryDirectory() as tmp:
    for col in [c for c in df.columns if c not in ("d", "Total")]:
        p = os.path.join(tmp, "s.csv")
        df[["d", col]].rename(columns={col: "v"}).to_csv(p, index=False)
        print("=" * 20, col)
        print(subprocess.run([sys.executable, "-I", os.path.join(here, "hijri_test.py"), p],
                             capture_output=True, text=True).stdout)

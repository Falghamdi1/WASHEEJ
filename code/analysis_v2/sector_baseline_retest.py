"""Re-test of the Hijri calendar layer on REAL SAMA weekly POS data with a fixed baseline.

Fixes relative to code/analysis/hijri_test.py (which is kept unmodified):
  1. Regression training starts 2021-07-04, after the 2020 COVID rebound (the original fitted one log
     trend from May 2020, which made same-week-last-year look far better on sector series).
  2. Methods are compared at one fixed materiality threshold (actual more than 15% below expected),
     not at -2 x in-sample residual SD, which differs by model and understates out-of-sample error.
  3. Adds `lag52_hijri`: same-week-last-year corrected for how the calendar moved between the two
     years (Ramadan shifts about 11 days a year). Coefficients are fitted on training-year differences.
Test years: 2023-07-02 and 2024-07-07 (52 weeks each). A 2022 cutoff is not used: one year of
post-COVID training data cannot identify the Hijri terms.

Usage: python -I code/analysis_v2/sector_baseline_retest.py data/original/pos_selected_sectors_weekly.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from washeej.calendar import GREG_FEATURES, HIJRI_FEATURES, weekly_features  # noqa: E402

CUTOFFS = ["2023-07-02", "2024-07-07"]
TRAIN_FROM = pd.Timestamp("2021-07-04")
MATERIAL = 0.15
DIFF_FEATS = HIJRI_FEATURES + ["sal", "sal_next"]


def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def run_series(d: pd.Series, v: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame({"d": d.values, "y": np.log(v.values.astype(float))})
    F = weekly_features(df.d).reset_index(drop=True)
    df = pd.concat([df, F], axis=1)
    df["t"] = np.arange(len(df)) / 52.0
    df["y52"] = df.y.shift(52)
    for c in DIFF_FEATS:
        df[f"d_{c}"] = df[c] - df[c].shift(52)
    out = []
    for cut in CUTOFFS:
        c = pd.Timestamp(cut)
        tr = df[df.d < c]
        te = df[(df.d >= c) & (df.d < c + pd.Timedelta(weeks=52))].copy()
        g = tr.y.tail(52).mean() - tr.y.iloc[-104:-52].mean()
        te["p_lag52"] = te.y52 + g
        trd = tr.dropna(subset=["y52"])
        Xd = np.column_stack([np.ones(len(trd))] + [trd[f"d_{f}"] for f in DIFF_FEATS])
        gam = ols(Xd, (trd.y - trd.y52).values)
        Xt = np.column_stack([np.ones(len(te))] + [te[f"d_{f}"] for f in DIFF_FEATS])
        te["p_lag52_hijri"] = te.y52 + g + (Xt @ gam - gam[0])   # growth from g, calendar shift from gamma
        for name, start, feats in (("greg_from2020", df.d.min(), GREG_FEATURES),
                                   ("greg", TRAIN_FROM, GREG_FEATURES),
                                   ("greg_hijri", TRAIN_FROM, GREG_FEATURES + HIJRI_FEATURES)):
            trr = tr[tr.d >= start]
            X = np.column_stack([np.ones(len(trr)), trr.t] + [trr[f] for f in feats])
            b = ols(X, trr.y.values)
            te[f"p_{name}"] = np.column_stack([np.ones(len(te)), te.t] + [te[f] for f in feats]) @ b
        te["cut"] = cut
        out.append(te)
    return pd.concat(out)


METHODS = ["lag52", "lag52_hijri", "greg_from2020", "greg", "greg_hijri"]


def summarise(res: pd.DataFrame, label: str) -> list[str]:
    lines = []
    for part, g in (("all", res), ("event", res[res.event == 1]), ("non-event", res[res.event == 0])):
        mape = {m: (np.exp(np.abs(g.y - g[f"p_{m}"])) - 1).mean() * 100 for m in METHODS}
        alerts = {m: int((np.exp(g.y - g[f"p_{m}"]) - 1 < -MATERIAL).sum()) for m in METHODS}
        lines.append(f"{label:22s} {part:9s} n={len(g):3d} | MAPE " + " ".join(f"{m}={mape[m]:5.1f}" for m in METHODS)
                     + " | >15%-below alerts " + " ".join(f"{alerts[m]}" for m in METHODS))
    return lines


def main(path):
    raw = pd.read_csv(path, parse_dates=["d"], encoding="utf-8")
    lines = [f"Real SAMA weekly POS (thousand SAR). Test years from {CUTOFFS}; regression trained from {TRAIN_FROM.date()}.",
             "Alert = actual more than 15% below expected (same threshold for every method).",
             "Alert columns in order: " + ", ".join(METHODS), ""]
    best = []
    for col in [c for c in raw.columns if c != "d"]:
        res = run_series(raw.d, raw[col])
        lines += summarise(res, col)
        for part, g in (("event", res[res.event == 1]), ("non-event", res[res.event == 0])):
            mape = {m: (np.exp(np.abs(g.y - g[f"p_{m}"])) - 1).mean() * 100 for m in METHODS}
            best.append((col, part, min(mape, key=mape.get)))
        # paired bootstrap: lag52_hijri vs lag52, event weeks
        ev = res[res.event == 1]
        diff = (np.abs(ev.y - ev.p_lag52) - np.abs(ev.y - ev.p_lag52_hijri)).values
        rng = np.random.default_rng(0)
        bs = [rng.choice(diff, len(diff)).mean() for _ in range(5000)]
        lines.append(f"{'':22s} event weeks |err lag52| - |err lag52_hijri| = {diff.mean():+.4f} log pts, "
                     f"95% CI [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}]")
        lines.append("")
    lines.append("Lowest-MAPE method per series and part:")
    lines += [f"  {c:22s} {p:9s} {m}" for c, p, m in best]
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])

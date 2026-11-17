"""Out-of-sample test: Gregorian-only vs Gregorian+Hijri seasonal models
on SAMA weekly POS value (national total), via KAPSARC API.
Usage: python3 -I hijri_test.py <csv_path>
"""
import sys
import numpy as np
import pandas as pd
from hijridate import Gregorian

df = pd.read_csv(sys.argv[1], parse_dates=["d"])
print("rows", len(df), "range", df.d.min().date(), df.d.max().date(), "sum", int(df.v.sum()))
gaps = df.d.diff().dt.days.dropna()
print("week-gap counts:", gaps.value_counts().to_dict())


def week_feats(start):
    days = [start + pd.Timedelta(days=i) for i in range(7)]
    ram = last10 = fitr = adha = sal = 0
    for dt in days:
        h = Gregorian(dt.year, dt.month, dt.day).to_hijri()
        if h.month == 9:
            ram += 1
            if h.day >= 20:
                last10 += 1
        if h.month == 10 and h.day <= 5:
            fitr += 1
        if h.month == 12 and 8 <= h.day <= 13:
            adha += 1
        if dt.day == 27:
            sal = 1
    return ram / 7, last10 / 7, fitr / 7, adha / 7, sal


F = np.array([week_feats(d) for d in df.d])
df["ram"], df["last10"], df["fitr"], df["adha"], df["sal"] = F.T
df["sal_next"] = df["sal"].shift(1).fillna(0)
df["t"] = np.arange(len(df)) / 52.0
doy = df.d.dt.dayofyear + 3
for k in (1, 2, 3):
    df[f"s{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
    df[f"c{k}"] = np.cos(2 * np.pi * k * doy / 365.25)
df["y"] = np.log(df.v)
df["event"] = ((df.ram > 0) | (df.fitr > 0) | (df.adha > 0)).astype(int)
print("event weeks:", int(df.event.sum()), "of", len(df))

GREG = ["t", "s1", "c1", "s2", "c2", "s3", "c3", "sal", "sal_next"]
HIJ = ["ram", "last10", "fitr", "adha"]


def fit_predict(train, test, cols):
    X = np.column_stack([np.ones(len(train))] + [train[c] for c in cols])
    beta, *_ = np.linalg.lstsq(X, train.y.values, rcond=None)
    Xt = np.column_stack([np.ones(len(test))] + [test[c] for c in cols])
    resid_sd = np.std(train.y.values - X @ beta)
    return Xt @ beta, resid_sd


rows = []
for cutoff in ["2022-07-03", "2023-07-02", "2024-07-07"]:
    c = pd.Timestamp(cutoff)
    train = df[df.d < c]
    test = df[(df.d >= c) & (df.d < c + pd.Timedelta(weeks=52))].copy()
    pa, sda = fit_predict(train, test, GREG)
    pb, sdb = fit_predict(train, test, GREG + HIJ)
    # naive: same week last year (lag 52)
    lag = df.set_index("d").y.shift(52).reindex(test.d).values
    growth = train.y.tail(52).mean() - train.y.iloc[-104:-52].mean() if len(train) >= 104 else 0
    pn = lag + growth
    test["ea"], test["eb"], test["en"] = test.y - pa, test.y - pb, test.y - pn
    test["fa_a"] = (test.ea < -2 * sda).astype(int)   # false "decline" alerts
    test["fa_b"] = (test.eb < -2 * sdb).astype(int)
    test["cut"] = cutoff
    rows.append(test)

res = pd.concat(rows)
ape = lambda e: (np.exp(np.abs(e)) - 1) * 100


def summ(g, label):
    print(f"{label:28s} n={len(g):3d}  MAPE naive={ape(g.en).mean():5.1f}  "
          f"A(Greg)={ape(g.ea).mean():5.1f}  B(+Hijri)={ape(g.eb).mean():5.1f}  "
          f"B better in {100*(np.abs(g.eb)<np.abs(g.ea)).mean():4.0f}% of weeks  "
          f"false-decline alerts A={int(g.fa_a.sum())} B={int(g.fa_b.sum())}")


print("\n== Pooled over 3 test years (156 weeks) ==")
summ(res, "all weeks")
summ(res[res.event == 1], "Hijri-event weeks")
summ(res[res.event == 0], "non-event weeks")
print("\n== By test year ==")
for cut, g in res.groupby("cut"):
    summ(g, f"from {cut} all")
    summ(g[g.event == 1], f"from {cut} event")

# paired bootstrap on event-week abs log error difference (A - B)
rng = np.random.default_rng(0)
ev = res[res.event == 1]
diff = (np.abs(ev.ea) - np.abs(ev.eb)).values
bs = [rng.choice(diff, len(diff)).mean() for _ in range(5000)]
print(f"\nEvent weeks: mean |err_A|-|err_B| (log pts) = {diff.mean():.4f}, "
      f"95% bootstrap CI [{np.percentile(bs,2.5):.4f}, {np.percentile(bs,97.5):.4f}]")
alld = (np.abs(res.ea) - np.abs(res.eb)).values
bs = [rng.choice(alld, len(alld)).mean() for _ in range(5000)]
print(f"All weeks:   mean |err_A|-|err_B| (log pts) = {alld.mean():.4f}, "
      f"95% bootstrap CI [{np.percentile(bs,2.5):.4f}, {np.percentile(bs,97.5):.4f}]")

# full-sample fit: size of effects
X = np.column_stack([np.ones(len(df))] + [df[c] for c in GREG + HIJ])
beta, *_ = np.linalg.lstsq(X, df.y.values, rcond=None)
names = ["const"] + GREG + HIJ
print("\nFull-sample coefficients (log points; full-week exposure):")
for n in ["sal", "sal_next", "ram", "last10", "fitr", "adha"]:
    b = beta[names.index(n)]
    print(f"  {n:9s} {b:+.3f}  (~{(np.exp(b)-1)*100:+.0f}%)")

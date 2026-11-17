"""Customer-month panel + decline checks on UCI Online Retail II.
Usage: python3 -I retail_panel.py <xlsx> <out_dir>"""
import sys, os, numpy as np, pandas as pd
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
x = pd.concat(pd.read_excel(src, sheet_name=None).values(), ignore_index=True)
print("raw rows", len(x))
x = x.dropna(subset=["Customer ID"]).copy()
x["cid"] = x["Customer ID"].astype(int)
x["value"] = x.Quantity * x.Price
x["cancel"] = x.Invoice.astype(str).str.startswith("C")
x["m"] = x.InvoiceDate.dt.to_period("M")
p = x.groupby(["cid", "m"]).agg(
    net_value=("value", "sum"),
    gross_sales=("value", lambda s: s[s > 0].sum()),
    returns_value=("value", lambda s: -s[s < 0].sum()),
    n_invoices=("Invoice", "nunique"), n_products=("StockCode", "nunique")).reset_index()
p["month"] = p.m.astype(str); p = p.drop(columns="m")
c = x.groupby("cid").agg(country=("Country", "first"), first_purchase=("InvoiceDate", "min"), last_purchase=("InvoiceDate", "max")).reset_index()
p = p.merge(c[["cid", "country"]], on="cid")
p = p[["cid", "country", "month", "net_value", "gross_sales", "returns_value", "n_invoices", "n_products"]].rename(columns={"cid": "customer_id"})
p.round(2).to_csv(os.path.join(out, "retail_customer_month_panel.csv"), index=False)
print("customers", p.customer_id.nunique(), "panel rows", len(p))
# Check 1: seasonality of total gross sales by month (complete months only)
t = p.groupby("month").gross_sales.sum(); t = t[(t.index >= "2009-12") & (t.index <= "2011-11")]
print("\nCheck 1 - total gross sales by month, index vs average (Dec 2009 - Nov 2011):")
print(" ".join(f"{k[2:]}:{v/t.mean():.2f}" for k, v in t.items()))
# Check 2: decline base rate, YoY on Jun-Nov
w = p.pivot_table(index="customer_id", columns="month", values="gross_sales", aggfunc="sum").fillna(0)
a = w[[f"2010-{m:02d}" for m in range(6, 12)]].sum(axis=1); b = w[[f"2011-{m:02d}" for m in range(6, 12)]].sum(axis=1)
active = a > 0; chg = b[active] / a[active] - 1
print(f"\nCheck 2 - customers buying in Jun-Nov 2010: {active.sum()}")
for th in (0.3, 0.5): print(f"  down >= {int(th*100)}% in Jun-Nov 2011: {(chg <= -th).sum()} ({(chg <= -th).mean()*100:.1f}%)")
print(f"  stopped completely: {(b[active] == 0).sum()} ({(b[active] == 0).mean()*100:.1f}%)")
# Check 3: early warning - does a fall in the first half predict stopping in the second half of 2011?
h1 = w[[f"2011-{m:02d}" for m in range(1, 6)]].sum(axis=1); h0 = w[[f"2010-{m:02d}" for m in range(1, 6)]].sum(axis=1)
base = (h0 > 0) & (h1 > 0)   # still buying in Jan-May 2011, so "stopped" is a future event
stopped = (w[[f"2011-{m:02d}" for m in range(6, 12)]].sum(axis=1) == 0)
r = (h1 / h0.replace(0, np.nan) - 1)[base]
grp = pd.cut(r, [-np.inf, -0.5, -0.2, 0.2, np.inf], labels=["fell >50%", "fell 20-50%", "flat +/-20%", "grew >20%"])
tab = pd.DataFrame({"g": grp, "stopped": stopped[base]}).groupby("g", observed=True).stopped.agg(["size", "mean"])
print("\nCheck 3 - customers still buying in Jan-May 2011; change vs Jan-May 2010 (YoY) -> share that buy nothing in Jun-Nov 2011:")
for k, row in tab.iterrows(): print(f"  {k:12s} n={int(row['size']):4d}  stopped={row['mean']*100:.0f}%")
# Check 4: concentration - customer-level noise in stable customers
st = chg[(chg.abs() <= 0.1)].index
mm = w.loc[st, [f"2011-{m:02d}" for m in range(1, 12)]]
cv = (mm.std(axis=1) / mm.mean(axis=1)).median()
print(f"\nCheck 4 - stable customers (+/-10% YoY): n={len(st)}, median month-to-month coefficient of variation = {cv:.2f}")

# Check 3b: significance of 'fell >50%' vs 'flat' (two-proportion permutation)
rng = np.random.default_rng(0)
d = pd.DataFrame({"g": grp, "s": stopped[base]}).dropna()
a1 = d[d.g == "fell >50%"].s.values; a2 = d[d.g == "flat +/-20%"].s.values
obs = a1.mean() - a2.mean(); pool = np.r_[a1, a2]; cnt = 0
for _ in range(5000):
    rng.shuffle(pool); cnt += (pool[:len(a1)].mean() - pool[len(a1):].mean()) >= obs
print(f"  'fell >50%' minus 'flat': {obs*100:+.0f} pts, one-sided permutation p = {cnt/5000:.4f}")

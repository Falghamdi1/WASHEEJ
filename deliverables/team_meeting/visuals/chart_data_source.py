"""Compute chart data for the team-meeting deck from real (SAMA POS) and synthetic (WASHEEJ v1 dev) files.
Read-only on the repo. Writes JSON to the scratchpad."""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, r"C:\Users\falgh\Washeej\WASHEEJ_HANDOVER")
from washeej.calendar import events_in_window  # noqa: F401  (verify import works)
from hijridate import Gregorian

R = r"C:\Users\falgh\Washeej\WASHEEJ_HANDOVER"
OUT = r"C:\Users\falgh\AppData\Local\Temp\claude\ec83aa4e8522ef7e\bde14b33-40a1-4970-9555-f31ca8fb6a01\scratchpad\meeting_data.json"
res = {}


def hijri_flag(d):
    """'ramadan' / 'eid' / '' for any day of the week starting at d (Umm al-Qura)."""
    tags = set()
    for k in range(7):
        g = (d + pd.Timedelta(days=k)).date()
        h = Gregorian(g.year, g.month, g.day).to_hijri()
        if h.month == 9:
            tags.add("ramadan")
        if (h.month == 10 and h.day <= 5) or (h.month == 12 and 8 <= h.day <= 13):
            tags.add("eid")
    return "eid" if "eid" in tags else ("ramadan" if "ramadan" in tags else "")


# ---- real: national weekly POS (thousand SAR) -----------------------------------------------
tot = pd.read_csv(f"{R}/data/original/pos_total_value_weekly.csv", parse_dates=["d"])
t = tot[tot.d >= "2023-01-01"].copy()
t["flag"] = t.d.apply(hijri_flag)
t["bn"] = (t.v / 1e6).round(3)  # thousand SAR -> billion SAR
res["national"] = dict(labels=t.d.dt.strftime("%Y-%m-%d").tolist(), bn=t.bn.tolist(), flag=t.flag.tolist(),
                       n_weeks=int(len(tot)), first=str(tot.d.min().date()), last=str(tot.d.max().date()))

# ---- real: sector Ramadan contrast (4 Ramadan weeks vs 4 weeks before), Ramadan 2024 and 2025 ---
sec = pd.read_csv(f"{R}/data/original/pos_selected_sectors_weekly.csv", parse_dates=["d"], encoding="latin-1")
sec.columns = ["d", "Total", "Restaurants & Cafes", "Hotels", "Clothing & Footwear", "Gas Stations"]
sec["flag"] = sec.d.apply(hijri_flag)
contrast = {}
for yr in (2024, 2025):
    s = sec[sec.d.dt.year == yr].reset_index(drop=True)
    ram = s.index[s.flag == "ramadan"].tolist()
    first = ram[0]
    r4 = s.iloc[first:first + 4]
    b4 = s.iloc[first - 4:first]
    contrast[yr] = {c: round(float(r4[c].sum() / b4[c].sum() - 1) * 100, 1) for c in sec.columns[1:6]}
    contrast[yr]["ramadan_weeks"] = [str(x.date()) for x in r4.d]
res["sector_contrast"] = contrast

# ---- synthetic v1 dev: four behaviours ---------------------------------------------------------
D = f"{R}/data/processed/synthetic/dev"
panel = pd.read_parquet(f"{D}/clean/weekly_panel.parquet")
hid = pd.read_parquet(f"{D}/scenarios_hidden.parquet")  # used ONLY to pick illustrative examples
cust = pd.read_parquet(f"{D}/customers.parquet")
weeks = (panel.week_start >= "2024-04-01") & (panel.week_start <= "2025-06-28")


def series(cid, measure="collections_total"):
    s = panel[(panel.customer_id == cid) & (panel.measure == measure)].set_index("week_start").value_sar.sort_index()
    s = s.rolling(4).sum()
    base = s[(s.index >= "2023-07-01") & (s.index < "2024-07-01")].median()
    s = s[(s.index >= "2024-04-01") & (s.index <= "2025-06-28")]
    return (s / base * 100).round(1), s


def pick(scen, sector=None, size=None):
    h = hid[hid.scenario == scen].merge(cust, on="customer_id")
    if sector:
        h = h[h.sector == sector]
    if size:
        h = h[h.size_band.isin(size)]
    return h.sort_values("customer_id")


choice = {}
def cv(cid):
    idx, _ = series(cid)
    return float(idx.std() / idx.mean()) if len(idx) > 40 else 9.0
hc = pick("none", "logistics")
choice["healthy"] = min(hc.customer_id, key=cv)
def ram_dip(cid):
    idx, _ = series(cid)
    r = idx[(idx.index >= "2025-03-09") & (idx.index <= "2025-03-30")].mean()
    b = idx[(idx.index >= "2025-01-05") & (idx.index <= "2025-02-16")].mean()
    return r / b
sa = pick("seasonal_amplified", "restaurants_cafes")
choice["seasonal"] = min(sa.customer_id, key=ram_dip)
od = pick("operational_disruption")
od = od[(pd.to_datetime(od.start_date) >= "2024-09-01") & (pd.to_datetime(od.start_date) <= "2025-02-01")]
od = od.assign(sev=od.intensity * od.ramp_days)
choice["temporary"] = od.sort_values("sev", ascending=False).iloc[0].customer_id
mg = pick("migration_gradual")
mg = mg[(pd.to_datetime(mg.start_date) <= "2025-01-15")]
choice["deteriorating"] = mg.sort_values("intensity", ascending=False).iloc[0].customer_id
beh = {}
for k, cid in choice.items():
    idx, raw = series(cid)
    row = hid[hid.customer_id == cid].iloc[0]
    c = cust[cust.customer_id == cid].iloc[0]
    beh[k] = dict(customer_id=cid, sector=c.sector, size=c.size_band, scenario=row.scenario,
                  start=None if row.start_date is None else str(row.start_date),
                  labels=[str(x.date()) for x in idx.index], index=idx.tolist())
res["behaviours"] = beh

# ---- synthetic v1: product decline vs relationship-wide decline ---------------------------------
pdl = pick("product_decline")
pdl = pdl[pdl.affected == "POS"]
pdl = pdl[pd.to_datetime(pdl.start_date) <= "2025-01-15"].sort_values("intensity", ascending=False)
mg2 = pick("migration_gradual")
mg2 = mg2[(pd.to_datetime(mg2.start_date) <= "2025-01-15")]
# relationship-wide example with both POS and transfers present
rel = None
for cid in mg2.sort_values("intensity", ascending=False).customer_id:
    m = set(panel[panel.customer_id == cid].measure)
    if {"pos_collections", "transfer_collections", "payroll"} <= m:
        rel = cid
        break
prod = None
for cid in pdl.customer_id:
    m = set(panel[panel.customer_id == cid].measure)
    if {"pos_collections", "transfer_collections", "payroll"} <= m:
        prod = cid
        break
pv = {}
for name, cid in (("product", prod), ("relationship", rel)):
    out = {}
    for meas in ("pos_collections", "transfer_collections", "payroll", "operating_out"):
        s = panel[(panel.customer_id == cid) & (panel.measure == meas)].set_index("week_start").value_sar.sort_index()
        # 4-week rolling to smooth monthly payroll
        m = s.groupby(s.index.to_period("M")).sum()
        base = m[(m.index >= pd.Period("2023-07", "M")) & (m.index <= pd.Period("2024-06", "M"))].median()
        m = m[(m.index >= pd.Period("2024-04", "M")) & (m.index <= pd.Period("2025-05", "M"))]
        out[meas] = (m / base * 100).round(1).tolist()
        out["labels"] = [str(x) for x in m.index]
    row = hid[hid.customer_id == cid].iloc[0]
    c = cust[cust.customer_id == cid].iloc[0]
    out.update(customer_id=cid, sector=c.sector, size=c.size_band, scenario=row.scenario, start=str(row.start_date))
    pv[name] = out
res["product_vs_relationship"] = pv

# ---- synthetic v1: dataset structure sample ---------------------------------------------------
cid = choice["healthy"]
acc = pd.read_parquet(f"{D}/accounts.parquet")
ph = pd.read_parquet(f"{D}/product_holdings.parquet")
tx = pd.read_parquet(f"{D}/clean/transactions.parquet")
c = cust[cust.customer_id == cid].iloc[0]
res["structure"] = dict(
    customer={k: str(c[k]) for k in ("customer_id", "sector", "size_band", "rm_id", "region", "onboard_date")},
    accounts=acc[acc.customer_id == cid][["account_id", "account_type", "open_date"]].astype(str).to_dict("records"),
    products=sorted(ph[(ph.customer_id == cid) & ph.adopted_date.notna()].product_code.tolist()),
    sample_txns=tx[(tx.customer_id == cid) & (tx.value_date.astype(str) >= "2025-05-25") & (tx.value_date.astype(str) <= "2025-05-31")]
      .sort_values(["value_date", "flow_type"]).groupby("flow_type").head(1)[["value_date", "account_id", "flow_type", "amount_sar", "n_items", "counterparty_bank"]]
      .astype(str).head(8).to_dict("records"),
    n_txn_customer=int((tx.customer_id == cid).sum()),
)
res["dataset_counts"] = dict(customers=int(len(cust)), accounts=int(len(acc)), clean_txns=int(len(tx)),
                             panel_rows=int(len(panel)), flows=int(tx.flow_type.nunique()))
FLOWMAP = {"pos_collections": ["pos_settlement"], "transfer_collections": ["transfer_collection"],
           "payroll": ["payroll_run"], "operating_out": ["supplier_payment", "government_payment"]}
tx["m"] = pd.to_datetime(tx.value_date).dt.to_period("M")
for name in ("product", "relationship"):
    cid = res["product_vs_relationship"][name]["customer_id"]
    t_ = tx[tx.customer_id == cid]
    out = res["product_vs_relationship"][name]
    for meas, fl in FLOWMAP.items():
        m = t_[t_.flow_type.isin(fl)].groupby("m").amount_sar.sum()
        m = m.reindex(pd.period_range("2023-07", "2025-05", freq="M"), fill_value=0.0)
        base = m[(m.index >= pd.Period("2023-07", "M")) & (m.index <= pd.Period("2024-06", "M"))].median()
        mm = m[m.index >= pd.Period("2024-04", "M")]
        out[meas] = (mm / base * 100).round(1).tolist()
        out["labels"] = [str(x) for x in mm.index]
json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1, default=str)
print("ok", choice, prod, rel)
print(json.dumps(contrast))

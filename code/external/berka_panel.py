"""Build an account-month panel from the raw Berka (PKDD'99) files and run usefulness checks.
Usage: python3 -I berka_panel.py <berka_data_dir> <out_dir>"""
import sys, os
import numpy as np, pandas as pd
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
rd = lambda f, **k: pd.read_csv(os.path.join(src, f), sep=";", low_memory=False, **k)
d = lambda s: pd.to_datetime(s.astype(int).astype(str).str.zfill(6), format="%y%m%d")
tr = rd("trans.asc"); tr["date"] = d(tr.date)
acc = rd("account.asc"); acc["date"] = d(acc.date)
loan = rd("loan.asc"); loan["date"] = d(loan.date)
order = rd("order.asc"); disp = rd("disp.asc"); card = rd("card.asc")
print("rows trans", len(tr), "accounts", tr.account_id.nunique(), "range", tr.date.min().date(), tr.date.max().date())
print("type counts", tr.type.value_counts().to_dict())
tr["m"] = tr.date.dt.to_period("M")
cred = tr.type.eq("PRIJEM"); deb = ~cred
op = tr.operation.fillna("")
g = tr.assign(
    inflow=np.where(cred, tr.amount, 0.0),
    outflow=np.where(deb, tr.amount, 0.0),
    in_other_bank=np.where(op.eq("PREVOD Z UCTU"), tr.amount, 0.0),
    out_other_bank=np.where(op.eq("PREVOD NA UCET"), tr.amount, 0.0),
    cash_in=np.where(op.eq("VKLAD"), tr.amount, 0.0),
    cash_out=np.where(op.eq("VYBER"), tr.amount, 0.0),
    card_out=np.where(op.eq("VYBER KARTOU"), tr.amount, 0.0),
    sanction=tr.k_symbol.fillna("").str.strip().eq("SANKC. UROK").astype(int),
).sort_values(["account_id", "date", "trans_id"])
panel = g.groupby(["account_id", "m"]).agg(
    n_trans=("trans_id", "size"), inflow=("inflow", "sum"), outflow=("outflow", "sum"),
    in_other_bank=("in_other_bank", "sum"), out_other_bank=("out_other_bank", "sum"),
    cash_in=("cash_in", "sum"), cash_out=("cash_out", "sum"), card_out=("card_out", "sum"),
    end_balance=("balance", "last"), sanction_interest_events=("sanction", "sum"),
    n_partner_banks=("bank", lambda s: s.dropna().nunique())).reset_index()
panel["month"] = panel.m.astype(str); panel = panel.drop(columns="m")
panel = panel[["account_id", "month"] + [c for c in panel.columns if c not in ("account_id", "month")]]
panel.round(2).to_csv(os.path.join(out, "berka_account_month_panel.csv"), index=False)
own = disp[disp.type == "OWNER"]
prof = acc.rename(columns={"date": "opened"}).merge(
    loan[["account_id", "date", "amount", "duration", "status"]].rename(columns={"date": "loan_date", "amount": "loan_amount", "status": "loan_status"}), on="account_id", how="left")
prof = prof.merge(order.groupby("account_id").agg(n_standing_orders=("order_id", "size"), standing_order_total=("amount", "sum")).reset_index(), on="account_id", how="left")
cards = card.merge(disp[["disp_id", "account_id"]], on="disp_id").groupby("account_id").agg(n_cards=("card_id", "size")).reset_index()
prof = prof.merge(cards, on="account_id", how="left").fillna({"n_standing_orders": 0, "standing_order_total": 0, "n_cards": 0})
prof["opened"] = prof.opened.dt.date; prof["loan_date"] = pd.to_datetime(prof.loan_date).dt.date
prof.to_csv(os.path.join(out, "berka_account_profile.csv"), index=False)
print("panel rows", len(panel), "profile rows", len(prof))

# ---- Check 1: bank-level monthly seasonality (all accounts, inflow per active account)
pm = panel.assign(mm=panel.month.str[5:7].astype(int), yy=panel.month.str[:4].astype(int))
full = pm[pm.yy.between(1996, 1998)]
season = full.groupby("mm").inflow.mean() / full.inflow.mean()
print("\nCheck 1 - mean inflow per active account by calendar month (1996-98), index 1.00 = average:")
print(" ".join(f"{m:02d}:{v:.2f}" for m, v in season.items()))

# ---- Check 2: base rate of sustained decline, YoY to remove seasonality
w = panel.pivot_table(index="account_id", columns="month", values="inflow", aggfunc="sum").fillna(0)
h97 = w[[f"1997-{m:02d}" for m in range(7, 13)]].sum(axis=1)
h98 = w[[f"1998-{m:02d}" for m in range(7, 13)]].sum(axis=1)
ok = acc.set_index("account_id").date.lt("1997-01-01").reindex(w.index) & (h97 > 0)
chg = (h98[ok] / h97[ok] - 1)
print(f"\nCheck 2 - accounts open before 1997 with H2-1997 inflow: {ok.sum()}")
for t in (0.2, 0.3, 0.5):
    print(f"  inflow down >= {int(t*100)}% (H2-1998 vs H2-1997): {(chg <= -t).sum()} accounts ({(chg <= -t).mean()*100:.1f}%)")
print(f"  median YoY change: {chg.median()*100:+.1f}%")

# ---- Check 3: does an inflow decline line up with a real distress label? (running loans C vs D)
run = loan[loan.status.isin(["C", "D"]) & loan.date.lt("1997-07-01")].set_index("account_id").status
c3 = pd.DataFrame({"status": run, "chg": (h98 / h97.replace(0, np.nan) - 1).reindex(run.index)}).dropna()
print(f"\nCheck 3 - running loans granted before Jul 1997 (C=ok, D=in debt): n={len(c3)}  C={int((c3.status=='C').sum())} D={int((c3.status=='D').sum())}")
for s in ("C", "D"):
    x = c3[c3.status == s].chg
    print(f"  {s}: median inflow change {x.median()*100:+.1f}%   share with >=20% drop {(x <= -0.2).mean()*100:.0f}%")
rng = np.random.default_rng(0)
xc, xd = c3[c3.status == "C"].chg.values, c3[c3.status == "D"].chg.values
obs = np.median(xd) - np.median(xc)
pool = np.r_[xc, xd]; cnt = 0
for _ in range(5000):
    rng.shuffle(pool); cnt += (np.median(pool[:len(xd)]) - np.median(pool[len(xd):])) <= obs
print(f"  difference in medians (D - C): {obs*100:+.1f} pts, one-sided permutation p = {cnt/5000:.3f}")

# ---- Check 4: do declining accounts move more money to other banks? (descriptive only, no churn label)
o = panel.pivot_table(index="account_id", columns="month", values="out_other_bank", aggfunc="sum").fillna(0)
ot = panel.pivot_table(index="account_id", columns="month", values="outflow", aggfunc="sum").fillna(0)
sh = lambda cols: o[cols].sum(axis=1) / ot[cols].sum(axis=1).replace(0, np.nan)
s97 = sh([f"1997-{m:02d}" for m in range(7, 13)]); s98 = sh([f"1998-{m:02d}" for m in range(7, 13)])
dec = chg[chg <= -0.3].index; stab = chg[chg.abs() <= 0.1].index
for name, idx in (("declining (>=30% drop)", dec), ("stable (+/-10%)", stab)):
    dd = (s98 - s97).reindex(idx).dropna()
    print(f"\nCheck 4 - {name}: n={len(dd)}  median change in share of outflow sent to other banks: {dd.median()*100:+.1f} pts")

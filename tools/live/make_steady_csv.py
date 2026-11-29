"""Write a small SYNTHETIC CSV dataset in which nothing changes, for the lab's import path and the "no alerts" check.

  python tools/live/make_steady_csv.py      # writes docs/platform/live/sample_import/*.csv

30 customers in 3 sectors, 24 months. Each figure is the customer's own level with a fixed, small wobble (within 2%), so
there is no change for any detector to find. Ten routine messages. Synthetic and invented: no real customer.
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "docs" / "platform" / "live" / "sample_import"
SECTORS = ("retail", "logistics", "food_restaurants")
FIGS = dict(avg_balance=400_000, eom_balance=410_000, inflow_count=120, inflow_amount=900_000, outflow_count=110, outflow_amount=850_000,
            own_transfer_out_other_banks=0, payroll_employees=25, payroll_amount=180_000, pos_volume=150_000, ecom_volume=40_000,
            active_pos_terminals=3, loan_outstanding=0, utilization=0, dpd_days=0, active_products=4, digital_logins=60, active_users=4,
            failed_txn_count=1, bank_revenue=5_000)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ids = [f"ST-{i + 1:03d}" for i in range(30)]
    customers = pd.DataFrame(dict(customer_id=ids, company_name=[f"Steady Company {i + 1}" for i in range(30)],
                                  sector=[SECTORS[i % 3] for i in range(30)], size_band="small", onboard_date="2020-01-01",
                                  employees_count=25, rm_id="RM-900"))
    months = pd.date_range("2024-01-01", periods=24, freq="MS")
    rows = []
    for k, cid in enumerate(ids):
        scale = 0.6 + 0.05 * k
        for t, m in enumerate(months):
            wobble = 1 + 0.02 * math.sin(t * 1.3 + k)
            rows.append(dict(customer_id=cid, month=m.date().isoformat(),
                             **{f: (round(v * scale * wobble, 2) if v > 100 else v) for f, v in FIGS.items()}))
    products = pd.DataFrame([dict(customer_id=c, product_code=p, open_date="2020-01-01") for c in ids for p in ("CA", "PAYROLL", "POS", "ECOM")])
    events = pd.DataFrame([dict(event_id=f"STE-{i + 1:03d}", customer_id=ids[i * 3], event_date=f"2025-0{1 + i % 9}-1{i % 9}",
                                event_type="inquiry", channel="phone", text_ar="استفسار عن كشف الحساب الشهري") for i in range(10)])
    customers.to_csv(OUT / "customers.csv", index=False)
    pd.DataFrame(rows).to_csv(OUT / "monthly.csv", index=False)
    products.to_csv(OUT / "products.csv", index=False)
    events.to_csv(OUT / "events.csv", index=False)
    (OUT / "README.txt").write_text("SYNTHETIC sample for the live lab's CSV import: 30 invented customers whose figures do not change. "
                                    "Made by tools/live/make_steady_csv.py.\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main()

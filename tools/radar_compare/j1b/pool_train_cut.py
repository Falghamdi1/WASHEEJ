"""J1b: time-disjoint version. Snapshots and events cut at SNAP_CUT, product close dates after it removed, labels only for as-of months <= LABEL_CUT (a label is known 3 months after its as-of month).
J1: pool several WASHEEJ synthetic datasets into ONE Radar training workbook under decision D1.
Information policy: months not received removed, product close reasons withheld, no text annotations.
Label sheet keeps ONLY as_of_month, decline_next_90d and the decline-start date: no scenario_id, decline_type, root_cause (D1)."""
import sys
from pathlib import Path
import pandas as pd
out = Path(sys.argv[1]); dsets = [Path(p) for p in sys.argv[2:]]
SNAP_CUT, LABEL_CUT = pd.Timestamp('2026-03-01'), pd.Timestamp('2025-12-01')
C, P, S, E, L = [], [], [], [], []
for d in dsets:
    tag = d.name.replace("team_v2x_", "") + ":"
    pub = lambda t: pd.read_parquet(d / "public" / f"{t}.parquet")
    cu, pr, mo, ev = pub("customers"), pub("products"), pub("monthly"), pub("events")
    cov = pub("data_coverage"); lb = pd.read_parquet(d / "hidden" / "labels_hidden.parquet")
    lb = lb[pd.to_datetime(lb.as_of_month) <= LABEL_CUT]
    ev = ev[pd.to_datetime(ev.event_date) <= SNAP_CUT + pd.offsets.MonthEnd(0)]
    pr = pr.assign(close_date=pr.close_date.where(pd.to_datetime(pr.close_date) <= SNAP_CUT + pd.offsets.MonthEnd(0)))
    C.append(pd.DataFrame(dict(client_id=tag + cu.customer_id, company_name=cu.company_name, sector=cu.sector_ar, segment=cu.size_band_ar, onboarding_date=cu.onboard_date,
        employees_count=cu.employees_count, service_model=cu.service_model_ar, rm_id=cu.rm_id, stc_group_customer=cu.stc_group_customer, other_banks_count=cu.other_banks_count)))
    P.append(pd.DataFrame(dict(product_id=tag + pr.product_id, client_id=tag + pr.customer_id, product_type=pr.product_code_ar, open_date=pr.open_date, status=pr.status_at_extract_ar, close_date=pr.close_date)))
    miss = cov[cov.status != "received"][["customer_id", "month"]].assign(_m=1)
    m = mo.merge(miss, on=["customer_id", "month"], how="left"); m = m[m._m.isna()].drop(columns=["_m", "data_origin"])
    m = m[m.month <= SNAP_CUT]
    m["customer_id"] = tag + m.customer_id
    S.append(m.rename(columns=dict(customer_id="client_id", month="snapshot_month", own_transfer_out_other_banks="self_transfer_out_amount", utilization="utilization_pct")))
    E.append(pd.DataFrame(dict(event_id=tag + ev.event_id, client_id=tag + ev.customer_id, event_date=ev.event_date, channel=ev.channel_ar, event_type=ev.event_type_ar, text=ev.text_ar,
        ai_sentiment=ev.sentiment_workbook_ar, status=ev.status_ar, resolution_days=ev.resolution_days)))
    L.append(pd.DataFrame(dict(client_id=tag + lb.customer_id, as_of_month=lb.as_of_month, decline_next_90d=lb.decline_next_90d, decline_start_month=lb.change_onset_month)))
with pd.ExcelWriter(out, engine="openpyxl") as w:
    for name, parts in (("clients", C), ("products", P), ("snapshot", S), ("events", E), ("labels", L)):
        pd.concat(parts, ignore_index=True).to_excel(w, sheet_name=name, index=False)
print("wrote", out, {n: sum(len(x) for x in p) for n, p in (("clients", C), ("snapshot", S), ("labels", L))})

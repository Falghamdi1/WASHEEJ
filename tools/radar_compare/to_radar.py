"""Scratch: convert a WASHEEJ synthetic dataset to Radar's workbook format. Same information WASHEEJ sees: months not received are absent, product close reasons withheld, no text annotations."""
import sys
from pathlib import Path
import pandas as pd
d = Path(sys.argv[1]); out = Path(sys.argv[2])
pub = lambda t: pd.read_parquet(d / "public" / f"{t}.parquet")
cu, pr, mo, ev = pub("customers"), pub("products"), pub("monthly"), pub("events")
cov = pub("data_coverage") if (d / "public" / "data_coverage.parquet").exists() else None
lb = pd.read_parquet(d / "hidden" / "labels_hidden.parquet")
clients = pd.DataFrame(dict(client_id=cu.customer_id, company_name=cu.company_name, sector=cu.sector_ar, segment=cu.size_band_ar, onboarding_date=cu.onboard_date,
    employees_count=cu.employees_count, service_model=cu.service_model_ar, rm_id=cu.rm_id, stc_group_customer=cu.stc_group_customer, other_banks_count=cu.other_banks_count))
products = pd.DataFrame(dict(product_id=pr.product_id, client_id=pr.customer_id, product_type=pr.product_code_ar, open_date=pr.open_date, status=pr.status_at_extract_ar, close_date=pr.close_date))
m = mo.copy()
if cov is not None:
    miss = cov[cov.status != "received"][["customer_id", "month"]].assign(_m=1)
    m = m.merge(miss, on=["customer_id", "month"], how="left"); m = m[m._m.isna()].drop(columns="_m")
m = m.drop(columns=["data_origin"]).rename(columns=dict(customer_id="client_id", month="snapshot_month", own_transfer_out_other_banks="self_transfer_out_amount", utilization="utilization_pct"))
events = pd.DataFrame(dict(event_id=ev.event_id, client_id=ev.customer_id, event_date=ev.event_date, channel=ev.channel_ar, event_type=ev.event_type_ar, text=ev.text_ar,
    ai_sentiment=ev.sentiment_workbook_ar, status=ev.status_ar, resolution_days=ev.resolution_days))
labels = pd.DataFrame(dict(client_id=lb.customer_id, as_of_month=lb.as_of_month, relationship_state=lb.relationship_state_ar, decline_next_90d=lb.decline_next_90d,
    decline_type=lb.decline_type_ar, decline_start_month=lb.change_onset_month, root_cause=lb.root_cause_ar, scenario_id=lb.scenario_id))
with pd.ExcelWriter(out, engine="openpyxl") as w:
    clients.to_excel(w, sheet_name="clients", index=False); products.to_excel(w, sheet_name="products", index=False); m.to_excel(w, sheet_name="snapshot", index=False)
    events.to_excel(w, sheet_name="events", index=False); labels.to_excel(w, sheet_name="labels", index=False)
print("wrote", out, {k: len(v) for k, v in dict(c=clients, p=products, s=m, e=events, l=labels).items()})

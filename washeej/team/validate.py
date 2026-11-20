"""Validation of a team-schema workbook after loading. SYNTHETIC DATA.

Each check returns pass / warn / fail with a count and a short detail. `fail` blocks integration
(build raises); `warn` is a documented limitation the pipeline handles. Label checks run here because
the loader must prove the labels are temporally sound, but their results never reach detection.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

LABEL_HORIZON_MONTHS = 3     # decline_next_90d looks 3 calendar months ahead (team README)


def _months_between(a: pd.Series, b: pd.Series) -> pd.Series:
    return (b.dt.year - a.dt.year) * 12 + (b.dt.month - a.dt.month)


def validate(t: dict[str, pd.DataFrame], xlsx: Path | None = None, problems: list[str] | None = None) -> dict:
    checks = []

    def add(name, ok, count=0, detail="", level="fail"):
        checks.append(dict(check=name, status="pass" if ok else level, count=int(count), detail=detail))

    cu, pr, mo, ev, lb, al = (t[k] for k in ("customers", "products", "monthly", "events", "labels", "alerts_sim"))
    cov = t.get("data_coverage")
    for p in problems or []:
        add("category values in allowed lists", False, 1, p)
    if not problems:
        add("category values in allowed lists", True)

    # --- template conformity -----------------------------------------------------------------
    if xlsx is not None:
        from washeej.team.load import TEMPLATE_XLSX, SHEETS
        if TEMPLATE_XLSX.exists():
            tpl = pd.read_excel(TEMPLATE_XLSX, sheet_name=None, nrows=0)
            src = pd.read_excel(xlsx, sheet_name=None, nrows=0)
            diff = [s for s in tpl if s in src and list(tpl[s].columns) != list(src[s].columns)]
            missing = [s for s in tpl if s not in src]
            add("headers identical to the empty template", not diff and not missing, len(diff) + len(missing),
                f"differing sheets {diff}, missing {missing}")

    # --- keys and relationships ----------------------------------------------------------------
    add("customer_id unique", not cu.customer_id.duplicated().any(), cu.customer_id.duplicated().sum())
    for name, df, key in (("product_id", pr, "product_id"), ("event_id", ev, "event_id"), ("alert_id", al, "alert_id")):
        add(f"{name} unique", not df[key].duplicated().any(), df[key].duplicated().sum())
    add("monthly (customer_id, month) unique", not mo.duplicated(["customer_id", "month"]).any(),
        mo.duplicated(["customer_id", "month"]).sum())
    ids = set(cu.customer_id)
    for name, df in (("products", pr), ("monthly", mo), ("events", ev), ("labels", lb), ("alerts_sim", al)):
        n = (~df.customer_id.isin(ids)).sum()
        add(f"{name}.customer_id resolves to a customer", n == 0, n)
    add("every customer has monthly rows", set(mo.customer_id) == ids, len(ids - set(mo.customer_id)))

    # --- time coverage -------------------------------------------------------------------------
    span = pd.period_range(mo.month.min(), mo.month.max(), freq="M")
    per = mo.groupby("customer_id").month.nunique()
    gaps = int((per < len(span)).sum())
    add("monthly rows complete for every customer", gaps == 0, gaps,
        f"{len(span)} months {span.min()}..{span.max()}; customers with missing month rows: {gaps}", "warn")
    if cov is not None:
        nm = int((cov.status != "received").sum())
        add("data coverage table present", True, nm, f"{nm} customer-months not received (missing or late)")
    else:
        add("data coverage table present", False, 0, "the approved schema has no coverage field: a zero cannot be told "
            "apart from a missing feed; zeros are treated as observed zeros", "warn")

    # --- value sanity --------------------------------------------------------------------------
    num = mo.select_dtypes("number")
    neg = int((num < 0).sum().sum())
    add("monthly numeric values non-negative", neg == 0, neg)
    add("utilization stored as 0-1 fraction", bool(mo.utilization.dropna().between(0, 1).all()),
        int((~mo.utilization.dropna().between(0, 1)).sum()), "dictionary says 0-100%; data is 0-1", "warn")
    m = mo.merge(cu[["customer_id", "employees_count"]])
    over = m[m.payroll_employees > m.employees_count]
    add("payroll_employees <= employees_count", over.empty, len(over),
        f"{over.customer_id.nunique()} customers; employees_count is static, so growing firms exceed it", "warn")
    bad = pr[pr.close_date.notna() & (pr.close_date < pr.open_date)]
    add("product close_date >= open_date", bad.empty, len(bad))
    nd = int(ev.resolution_days.isna().sum())
    add("events.resolution_days present", nd == 0, nd, "blank kept as unknown, never 0", "warn")
    out_ev = ev[(ev.event_date < mo.month.min()) | (ev.event_date > mo.month.max() + pd.offsets.MonthEnd(0))]
    add("event dates inside the data window", out_ev.empty, len(out_ev), level="warn")

    # products vs monthly activity
    for prod, col in (("PAYROLL", "payroll_employees"), ("POS", "pos_volume"), ("ECOM", "ecom_volume")):
        holders = set(pr[pr.product_code == prod].customer_id)
        n = mo[(~mo.customer_id.isin(holders)) & (mo[col] > 0)].customer_id.nunique()
        add(f"{col} > 0 only for {prod} holders", n == 0, n, level="warn")
    pm = pr.assign(o=pr.open_date.dt.to_period("M"), c=pr.close_date.dt.to_period("M"))
    j = mo[["customer_id", "month", "active_products"]].assign(m=mo.month.dt.to_period("M")).merge(pm[["customer_id", "o", "c"]])
    j["act"] = (j.o <= j.m) & (j.c.isna() | (j.c > j.m))
    cnt = j.groupby(["customer_id", "month"]).agg(act=("act", "sum"), ap=("active_products", "first"))
    mis = int((cnt.act != cnt.ap).sum())
    add("active_products agrees with product open/close dates", mis == 0, mis, level="warn")

    # --- labels (hidden): temporal correctness -----------------------------------------------------
    sc = lb.groupby("customer_id").scenario_id.nunique()
    add("one scenario per customer", bool((sc == 1).all()), int((sc > 1).sum()))
    add("every customer labelled", set(lb.customer_id) == ids, len(ids - set(lb.customer_id)))
    l2 = lb.dropna(subset=["change_onset_month"]).copy()
    l2["gap"] = _months_between(l2.as_of_month, l2.change_onset_month)
    dec = l2[l2.scenario_id.isin([f"S0{i}" for i in range(1, 9)])]      # decline scenarios; S09 and extensions S12-S14 carry an onset with label 0
    wrong = dec[(dec.decline_next_90d == 1) != dec.gap.between(1, LABEL_HORIZON_MONTHS)]
    add("decline_next_90d = 1 exactly for the 3 months before onset", wrong.empty, len(wrong))
    after = dec[dec.gap <= 0]
    add("no label rows on/after decline onset (S01-S08)", after.empty, len(after))
    s09 = l2[l2.scenario_id == "S09"]
    add("S09 'decline_start_month' is a distress onset (labels continue, all 0)",
        bool(s09.empty or (s09.decline_next_90d == 0).all()), int((s09.gap <= 0).sum()),
        "renamed change_onset_month with onset_kind='distress'", "warn")
    last_label = lb.as_of_month.max()
    ok_h = last_label + pd.DateOffset(months=LABEL_HORIZON_MONTHS) <= mo.month.max() + pd.DateOffset(months=1)
    add("labels stop early enough for a full 90-day outcome window", bool(ok_h), 0, f"last as_of {last_label.date()}")

    # --- leakage risks (handled by the loader) ----------------------------------------------------
    cr = pr  # close_reason still present in the in-memory table
    if "close_reason" in cr:
        dec_ids = set(lb[lb.scenario_id.isin([f"S0{i}" for i in range(1, 9)])].customer_id)
        comp = cr[cr.close_reason == "moved_to_competitor"]
        share = comp.customer_id.isin(dec_ids).mean() if len(comp) else 0
        add("close_reason does not reveal the scenario", share < 0.9, len(comp),
            f"{share:.0%} of 'moved_to_competitor' closures are in decline scenarios -> moved to hidden/", "warn")
    truth = lb.groupby("customer_id").scenario_id.first()
    hit = (al.detected_scenario == al.customer_id.map(truth)).mean() if len(al) else 0
    add("simulated alerts independent of the truth", hit < 0.5, len(al),
        f"detected_scenario equals the true scenario for {hit:.0%} of alerts -> UI examples only, never a metric", "warn")
    per_text = ev.groupby("text_ar").sentiment_workbook.nunique()
    add("workbook sentiment varies with context", not bool((per_text == 1).all()), int(ev.text_ar.nunique()),
        f"{ev.text_ar.nunique()} distinct texts, each with one fixed sentiment -> recomputed by WASHEEJ", "warn")

    status = "fail" if any(c["status"] == "fail" for c in checks) else ("warn" if any(c["status"] == "warn" for c in checks) else "pass")
    return dict(status=status, n_checks=len(checks), failures=sum(c["status"] == "fail" for c in checks),
                warnings=sum(c["status"] == "warn" for c in checks), checks=checks)

"""Which SYNTHETIC datasets the live simulation can replay, and a check of each one before it is used.

A dataset is a folder under data/processed/synthetic/. Two layouts exist:

  monthly layout ("team" schema)       public/customers, monthly, events, products [, data_coverage]
                                       one monthly row = one customer-month SUMMARY; one events row = one dated interaction
     + optional raw feeds              events/transactions, balances, payroll_files, facility_events (v3 generator):
                                       one row = one day's flow to one counterparty, one end-of-day balance, one payroll
                                       file, one facility event, each with the time it became available
  transaction layout ("dev" schema)    transactions_raw, balances, accounts ... at the top of the folder: read by the weekly
                                       batch pipeline, NOT by the monthly live engine (reported as not supported)

Only public/ and events/ are read here. hidden/ (the answer key) is never opened: evaluation lives in eval/.
Nothing is filled with zero: a missing column or value stays missing and is reported.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from washeej import config

# column -> kind. Required columns must exist; the others are optional and added as missing (NaN) when absent.
CUSTOMERS = {"customer_id": "id", "sector": "text"}
CUSTOMERS_OPT = {"company_name": "text", "size_band": "text", "onboard_date": "date", "employees_count": "num", "rm_id": "text"}
MONTHLY = {"customer_id": "id", "month": "month"}
# every figure the monthly detector or the investigation reads (washeej/team/monthly.py, tools.py)
MONTHLY_FIGURES = ("avg_balance", "eom_balance", "inflow_count", "inflow_amount", "outflow_count", "outflow_amount",
                   "own_transfer_out_other_banks", "payroll_employees", "payroll_amount", "pos_volume", "ecom_volume",
                   "active_pos_terminals", "loan_outstanding", "utilization", "dpd_days", "active_products", "digital_logins",
                   "active_users", "failed_txn_count", "bank_revenue")
CORE_FIGURES = ("inflow_amount", "outflow_amount", "own_transfer_out_other_banks", "pos_volume", "ecom_volume")
EVENTS = {"event_id": "id", "customer_id": "id", "event_date": "date", "text_ar": "text"}
EVENTS_OPT = {"event_type": "text", "channel": "text"}
PRODUCTS = {"customer_id": "id", "product_code": "text", "open_date": "date"}
PRODUCTS_OPT = {"product_id": "id", "close_date": "date"}
COVERAGE = {"customer_id": "id", "month": "month", "status": "text"}
RAW = {  # raw feed -> (required columns, the column that says when the row arrived)
    "transactions": (("customer_id", "date", "flow", "direction", "amount"), "available_at"),
    "balances": (("customer_id", "date", "eod_balance"), "available_at"),
    "payroll_files": (("customer_id", "amount", "beneficiaries"), "available_at"),
    "facility_events": (("customer_id", "event", "date"), "available_at"),
}
RAW_COLUMNS = {"transactions": ("customer_id", "date", "flow", "direction", "counterparty_id", "count", "amount", "is_own_account",
                                "available_at", "revision"),
               "balances": ("customer_id", "date", "eod_balance", "available_at"),
               "payroll_files": ("customer_id", "cycle", "submitted_at", "available_at", "beneficiaries", "amount", "rejected_items"),
               "facility_events": ("customer_id", "event", "date", "available_at")}
# names other datasets use for the same field (applied to imported files and reported)
ALIASES = {"client_id": "customer_id", "customer": "customer_id", "cust_id": "customer_id", "period": "month",
           "month_start": "month", "date_time": "event_date", "timestamp": "event_date", "text": "text_ar", "note": "text_ar"}
NAME = re.compile(r"^[A-Za-z0-9_]{1,60}$")


@dataclass
class Report:
    name: str
    layout: str                                   # monthly | transaction | unknown
    compatible: bool = False
    errors: list[str] = field(default_factory=list)       # blocking
    warnings: list[str] = field(default_factory=list)     # used, but noted
    fixes: list[str] = field(default_factory=list)        # what was done to make it usable (never a fill with zero)
    sources: dict = field(default_factory=dict)           # source -> rows / status
    summary: dict = field(default_factory=dict)
    has_answer_key: bool = False                          # hidden/ exists (never opened here)

    def to_json(self) -> dict:
        return self.__dict__.copy()


def folder(name: str) -> Path:
    if not NAME.match(name or ""):
        raise ValueError("invalid dataset name")
    return config.SYNTH / name


def _layout(d: Path) -> str:
    if (d / "public" / "monthly.parquet").exists():
        return "monthly"
    if (d / "transactions_raw.parquet").exists():
        return "transaction"
    return "unknown"


def discover() -> list[dict]:
    """Every folder that looks like a dataset, with a cheap description (file metadata only, no full read)."""
    out = []
    if not config.SYNTH.exists():
        return out
    for d in sorted(p for p in config.SYNTH.iterdir() if p.is_dir() and NAME.match(p.name)):
        kind = _layout(d)
        if kind == "unknown":
            continue
        row = dict(name=d.name, layout=kind, has_answer_key=(d / "hidden").exists() or any(d.glob("*_hidden.*")))
        if kind == "transaction":
            row.update(compatible=False, reason="Transaction-level layout (raw transactions and daily balances at the top level): "
                       "read by the weekly batch pipeline, not by the monthly live engine.")
        else:
            pub = d / "public"
            try:
                mo = pq.read_table(pub / "monthly.parquet", columns=["customer_id", "month"]).to_pandas()
                ev = pq.read_metadata(pub / "events.parquet").num_rows if (pub / "events.parquet").exists() else None
                raw = {k: pq.read_metadata(d / "events" / f"{k}.parquet").num_rows for k in RAW if (d / "events" / f"{k}.parquet").exists()}
                row.update(compatible=None, customers=int(mo.customer_id.nunique()), months=int(mo.month.nunique()),
                           first_month=str(pd.Timestamp(mo.month.min()).date()), last_month=str(pd.Timestamp(mo.month.max()).date()),
                           interactions=ev, coverage=(pub / "data_coverage.parquet").exists(), raw_feeds=raw,
                           granularity="raw event feeds + monthly summaries" if raw else "monthly summaries + interactions",
                           imported=d.name.startswith("imported_"))
            except Exception as err:                                   # unreadable: listed, not loadable
                row.update(compatible=False, reason=f"Cannot read the public tables: {err}")
        out.append(row)
    return out


# ------------------------------------------------------------------------------------------------ typing helpers
def _as(df: pd.DataFrame, col: str, kind: str, rep: Report, table: str) -> pd.Series | None:
    s = df[col]
    if kind == "id":
        bad = s.isna() | (s.astype(str).str.strip() == "")
        if bad.any():
            rep.warnings.append(f"{table}: {int(bad.sum())} rows without {col} were set aside")
        return s.astype(str).str.strip().where(~bad).astype(object)
    if kind in ("date", "month"):
        t = pd.to_datetime(s, errors="coerce")
        try:
            t = t.dt.tz_localize(None)
        except (TypeError, AttributeError):
            pass
        bad = t.isna() & s.notna()
        if bad.any():
            rep.warnings.append(f"{table}: {int(bad.sum())} values of {col} are not dates; those rows were set aside")
        if kind == "month":
            start = t.dt.to_period("M").dt.to_timestamp()
            moved = (start != t) & t.notna()
            if moved.any():
                rep.fixes.append(f"{table}: {int(moved.sum())} {col} values moved to the first day of their month")
            t = start
        return t
    if kind == "num":
        n = pd.to_numeric(s, errors="coerce")
        bad = n.isna() & s.notna()
        if bad.any():
            rep.warnings.append(f"{table}: {int(bad.sum())} values of {col} are not numbers; kept as missing (not zero)")
        return n.astype("float64")
    return s


def _need(df: pd.DataFrame, cols: dict, table: str, rep: Report) -> bool:
    miss = [c for c in cols if c not in df.columns]
    if miss:
        rep.errors.append(f"{table}: required column(s) missing: {', '.join(miss)}")
        return False
    return True


def _alias(df: pd.DataFrame, table: str, rep: Report) -> pd.DataFrame:
    ren = {c: ALIASES[c.lower()] for c in df.columns if c.lower() in ALIASES and ALIASES[c.lower()] not in df.columns}
    if table == "monthly" and "month" not in df.columns and "date" in df.columns:
        ren["date"] = "month"
    if table == "events" and "event_date" not in df.columns and "date" in df.columns:
        ren["date"] = "event_date"
    if ren:
        rep.fixes.append(f"{table}: columns mapped " + ", ".join(f"{a} -> {b}" for a, b in ren.items()))
    return df.rename(columns=ren)


# ------------------------------------------------------------------------------------------------ the check
def check(frames: dict, name: str, rep: Report | None = None) -> tuple[dict | None, Report]:
    """Validate raw public tables. Returns (typed frames ready for the engine, report); frames is None when not usable."""
    rep = rep or Report(name=name, layout="monthly")
    out = {}
    cu = frames.get("customers")
    mo = frames.get("monthly")
    if cu is None or mo is None:
        rep.errors.append("customers and monthly tables are required")
        return None, rep
    cu, mo = _alias(cu.copy(), "customers", rep), _alias(mo.copy(), "monthly", rep)
    if not (_need(cu, CUSTOMERS, "customers", rep) and _need(mo, MONTHLY, "monthly", rep)):
        return None, rep

    # customers
    cu["customer_id"] = _as(cu, "customer_id", "id", rep, "customers")
    cu = cu[cu.customer_id.notna()]
    dup = cu.customer_id.duplicated()
    if dup.any():
        rep.fixes.append(f"customers: {int(dup.sum())} duplicate customer rows set aside (first kept)")
        cu = cu[~dup]
    for c, k in CUSTOMERS_OPT.items():
        if c not in cu.columns:
            cu[c] = pd.NA if k == "text" else np.nan
            rep.warnings.append(f"customers: {c} not provided (left unknown)")
    cu["employees_count"] = pd.to_numeric(cu.employees_count, errors="coerce").astype("float64")
    cu["onboard_date"] = pd.to_datetime(cu.onboard_date, errors="coerce").dt.date
    cu["region"] = "not recorded"
    known = set(cu.customer_id)

    # monthly summaries
    mo["customer_id"] = _as(mo, "customer_id", "id", rep, "monthly")
    mo["month"] = _as(mo, "month", "month", rep, "monthly")
    mo = mo[mo.customer_id.notna() & mo.month.notna()]
    orphan = ~mo.customer_id.isin(known)
    if orphan.any():
        rep.warnings.append(f"monthly: {int(orphan.sum())} rows for customers not in the customer table were set aside")
        mo = mo[~orphan]
    dup = mo.duplicated(["customer_id", "month"])
    if dup.any():
        rep.fixes.append(f"monthly: {int(dup.sum())} duplicate customer-month rows set aside (first kept)")
        mo = mo[~dup]
    absent = [c for c in MONTHLY_FIGURES if c not in mo.columns]
    for c in absent:
        mo[c] = np.nan
    if absent:
        (rep.errors if set(absent) & set(CORE_FIGURES) else rep.warnings).append(
            f"monthly: figure(s) not provided: {', '.join(absent)} (left unknown, never zero)")
    for c in MONTHLY_FIGURES:
        mo[c] = _as(mo, c, "num", rep, "monthly")
    other = mo.select_dtypes("number").columns.difference(MONTHLY_FIGURES)
    mo[other] = mo[other].astype("float64")
    nulls = {c: int(mo[c].isna().sum()) for c in MONTHLY_FIGURES if mo[c].isna().any() and c not in absent}
    if nulls:
        rep.warnings.append("monthly: missing values kept as unknown: " + ", ".join(f"{k} {v}" for k, v in sorted(nulls.items())))
    if mo.empty:
        rep.errors.append("monthly: no usable rows")
    out["customers"], out["monthly"] = cu.reset_index(drop=True), mo.sort_values(["customer_id", "month"]).reset_index(drop=True)

    # interactions
    ev = frames.get("events")
    if ev is None or len(ev) == 0:
        rep.warnings.append("events: no interactions in this dataset (customer messages and notes will not appear)")
        ev = pd.DataFrame({c: pd.Series(dtype="object") for c in (*EVENTS, *EVENTS_OPT)})
        ev["event_date"] = pd.to_datetime(ev.event_date)
    else:
        ev = _alias(ev.copy(), "events", rep)
        if not _need(ev, EVENTS, "events", rep):
            return None, rep
        ev["customer_id"] = _as(ev, "customer_id", "id", rep, "events")
        ev["event_date"] = _as(ev, "event_date", "date", rep, "events")
        ev = ev[ev.customer_id.notna() & ev.event_date.notna() & ev.customer_id.isin(known)]
        dup = ev.event_id.duplicated()
        if dup.any():
            rep.fixes.append(f"events: {int(dup.sum())} duplicate event ids set aside (first kept)")
            ev = ev[~dup]
        ev["text_ar"] = ev.text_ar.fillna("").astype(str)
        for c in EVENTS_OPT:
            if c not in ev.columns:
                ev[c] = "not recorded"
    out["events"] = ev.reset_index(drop=True)

    # product holdings
    pr = frames.get("products")
    if pr is None or len(pr) == 0:
        rep.warnings.append("products: no product holdings: series that depend on a product (payroll, POS, e-commerce) are not built")
        pr = pd.DataFrame(dict(product_id=pd.Series(dtype="object"), customer_id=pd.Series(dtype="object"),
                               product_code=pd.Series(dtype="object"), open_date=pd.Series(dtype="datetime64[ns]"),
                               close_date=pd.Series(dtype="datetime64[ns]")))
    else:
        pr = _alias(pr.copy(), "products", rep)
        if not _need(pr, PRODUCTS, "products", rep):
            return None, rep
        pr["customer_id"] = _as(pr, "customer_id", "id", rep, "products")
        pr["open_date"] = _as(pr, "open_date", "date", rep, "products")
        if "close_date" not in pr.columns:
            pr["close_date"] = pd.NaT
        pr["close_date"] = pd.to_datetime(pr.close_date, errors="coerce")
        if "product_id" not in pr.columns:
            pr["product_id"] = [f"PR-{i + 1:06d}" for i in range(len(pr))]
        pr = pr[pr.customer_id.isin(known)]
    out["products"] = pr.reset_index(drop=True)

    # feed coverage: which customer-months were received
    cov = frames.get("coverage")
    if cov is None:
        rep.warnings.append("coverage: feed completeness not recorded: a reported zero is taken as an observed zero")
        out["coverage"] = None
    else:
        cov = cov.copy()
        if _need(cov, COVERAGE, "coverage", rep):
            cov["month"] = _as(cov, "month", "month", rep, "coverage")
            cov = cov[cov.month.notna() & cov.customer_id.isin(known)]
            out["coverage"] = cov.reset_index(drop=True)
        else:
            return None, rep

    rep.sources.update(customers=len(cu), monthly_rows=len(mo), interactions=len(out["events"]), products=len(out["products"]),
                       coverage_rows=None if out["coverage"] is None else len(out["coverage"]),
                       months_not_received=None if out["coverage"] is None else int((out["coverage"].status != "received").sum()))
    if len(mo):
        rep.summary.update(customers=int(mo.customer_id.nunique()), first_month=str(mo.month.min().date()),
                           last_month=str(mo.month.max().date()), months=int(mo.month.nunique()),
                           sectors=int(cu.sector.nunique()))
        short = mo.groupby("customer_id").size()
        few = int((short < 7).sum())
        if few:
            rep.warnings.append(f"{few} customers have fewer than 7 months: too little history to judge them (reported, not guessed)")
    rep.compatible = not rep.errors
    return (out if rep.compatible else None), rep


def _read(p: Path) -> pd.DataFrame | None:
    return pd.read_parquet(p) if p.exists() else None


def load(name: str, raw: bool = True) -> tuple[dict | None, dict, Report]:
    """Read and check one dataset: (public frames for the engine, raw event feeds, report). Never opens hidden/."""
    d = folder(name)
    rep = Report(name=name, layout=_layout(d), has_answer_key=(d / "hidden").exists())
    if rep.layout == "transaction":
        rep.errors.append("Transaction-level layout: the monthly live engine needs public/customers, monthly, events and products. "
                          "This layout is read by the weekly batch pipeline (washeej/pipeline.py); a monthly summary would have to "
                          "be built from it first.")
        return None, {}, rep
    if rep.layout != "monthly":
        rep.errors.append("No public/monthly.parquet: not a dataset the live engine can read")
        return None, {}, rep
    pub = d / "public"
    frames = {"customers": _read(pub / "customers.parquet"), "monthly": _read(pub / "monthly.parquet"),
              "events": _read(pub / "events.parquet"), "products": _read(pub / "products.parquet"),
              "coverage": _read(pub / "data_coverage.parquet")}
    out, rep = check(frames, name, rep)
    feeds = {}
    if out is not None and raw:
        feeds = load_raw(d, set(out["customers"].customer_id), rep)
    rep.summary["granularity"] = "raw event feeds + monthly summaries" if feeds else "monthly summaries + interactions"
    return out, feeds, rep


def load_raw(d: Path, known: set, rep: Report) -> dict:
    """The raw feeds under events/, with the time each row became available. Duplicated deliveries are set aside."""
    feeds = {}
    for k, (req, avail) in RAW.items():
        p = d / "events" / f"{k}.parquet"
        if not p.exists():
            continue
        cols = [c for c in RAW_COLUMNS[k] if c in pq.read_schema(p).names]
        if not set(req) <= set(cols):
            rep.warnings.append(f"raw feed {k}: columns missing ({', '.join(sorted(set(req) - set(cols)))}); feed not replayed")
            continue
        t = pq.read_table(p, columns=cols).to_pandas(strings_to_categorical=True)
        t = t[t.customer_id.isin(known)]
        when = t[avail] if avail in t.columns else None
        if when is None:                                                  # an end-of-day figure is known the next morning
            base = t["date"] if "date" in t.columns else t["submitted_at"]
            when = pd.to_datetime(base) + pd.Timedelta(days=1)
            rep.fixes.append(f"raw feed {k}: no arrival time recorded; taken as the morning after its date")
        t["arrives"] = pd.to_datetime(when)
        late = 0
        if "date" in t.columns:
            late = int((t.arrives.dt.normalize() > pd.to_datetime(t["date"]).dt.normalize()).sum())
        if k == "transactions":
            key = [c for c in ("customer_id", "date", "flow", "direction", "counterparty_id", "amount", "count") if c in t.columns]
            dup = t.duplicated(key)
            if "revision" in t.columns:
                rev = int((t.revision.fillna(0) > 0).sum())
                if rev:
                    rep.warnings.append(f"raw feed transactions: {rev} rows are revisions of earlier rows (kept, marked)")
            if dup.any():
                rep.fixes.append(f"raw feed transactions: {int(dup.sum())} rows delivered twice set aside (first kept)")
                t = t[~dup]
        if late:
            rep.warnings.append(f"raw feed {k}: {late} rows arrived after the day they describe (replayed when they arrived)")
        feeds[k] = t.sort_values("arrives", kind="stable").reset_index(drop=True)
        rep.sources[f"raw_{k}"] = len(t)
    return feeds


def save_import(name: str, frames: dict, rep: Report) -> Path:
    """Write a checked import as a new dataset folder imported_<name>/public. Refuses to overwrite anything."""
    d = folder(f"imported_{name}")
    if d.exists():
        raise FileExistsError("a dataset with this name already exists")
    (d / "public").mkdir(parents=True)
    (d / "meta").mkdir()
    for key, file in (("customers", "customers"), ("monthly", "monthly"), ("events", "events"), ("products", "products"),
                      ("coverage", "data_coverage")):
        f = frames.get(key)
        if f is None:
            continue
        f = f.copy()
        if "onboard_date" in f.columns:
            f["onboard_date"] = pd.to_datetime(f.onboard_date, errors="coerce")
        f.assign(data_origin="SYNTHETIC (imported)").to_parquet(d / "public" / f"{file}.parquet", index=False)
    (d / "meta" / "import_report.json").write_text(json.dumps(rep.to_json(), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return d

"""Read-only analytical context for a team-schema (monthly) dataset. SYNTHETIC DATA.

Exposes the same attributes the existing agent, workflow and UI read from washeej.context.DataContext
(customers, holdings, facilities, panel, preds[PRIMARY/SECONDARY], alerts, customer(), alert()), plus
monthly-specific ones (monthly, products, events, coverage, tools). Reads only data/processed/synthetic/
<name>/public/. Never opens the dataset's hidden folder.

preds keys: PRIMARY holds the 'level6_sector' baseline, SECONDARY the naive 'level6' baseline (the
`method` column names the actual method); LAG holds 'lag12' for evaluation only.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.context import PRIMARY, SECONDARY
from washeej.schemas import Alert
from washeej.team.arabic import classify
from washeej.team.fieldmap import PRODUCT_TO_TAXONOMY
from washeej.team.monthly import (LAG_METHOD, MONTHLY_DETECT, PRIMARY_METHOD, SECONDARY_METHOD, MonthlyConfig, detect_monthly,
                                  interaction_events, long_panel, predict_monthly, product_events,
                                  service_events)
from washeej.team.tools import TEAM_TOOL_DESCRIPTIONS, TEAM_TOOLS

LAG = "lag12"
TEAM_DATASETS = ("team_v1", "team_gen_dev", "team_gen_holdout", "team_gen_holdout2")


def team_dataset_dir(name: str) -> Path:
    return config.SYNTH / name


def classify_events(ev: pd.DataFrame) -> pd.DataFrame:
    """Add WASHEEJ's reading of each Arabic interaction; the original text is never changed."""
    ev = ev.copy()
    from washeej.team.arabic_hybrid import get_reader      # the rules unless WASHEEJ_ARABIC_READER=hybrid
    reader = get_reader()
    cls_ = ev.text_ar.map(reader)
    ev["intent"] = cls_.map(lambda x: x["intent"])
    ev["sentiment"] = cls_.map(lambda x: x["sentiment"])
    ev["other_bank_reference"] = cls_.map(lambda x: x["other_bank_reference"])
    ev["cues"] = cls_.map(lambda x: ", ".join(x["cues"]))
    from washeej.team.arabic import mentions_renewal      # detection loop, iteration 2: a note that records a facility renewal
    ev["renewal_reference"] = ev.text_ar.map(mentions_renewal)
    return ev


def read_public(name: str, ds_dir: Path | None = None, ignore_coverage: bool = False) -> dict[str, pd.DataFrame | None]:
    """The PUBLIC tables of a team-schema dataset, typed for computation. Never opens the hidden folder."""
    d = Path(ds_dir or team_dataset_dir(name)) / "public"
    cu = pd.read_parquet(d / "customers.parquet")
    cu["region"] = "not recorded"
    cu["employees_count"] = cu.employees_count.astype("float64")
    cu["onboard_date"] = pd.to_datetime(cu["onboard_date"]).dt.date
    mo = pd.read_parquet(d / "monthly.parquet")
    num = mo.select_dtypes("number").columns          # nullable Int64 -> float64 (NaN stays missing, never 0)
    mo[num] = mo[num].astype("float64")
    cov = None if ignore_coverage or not (d / "data_coverage.parquet").exists() else pd.read_parquet(d / "data_coverage.parquet")
    return {"customers": cu, "products": pd.read_parquet(d / "products.parquet"), "monthly": mo,
            "events": classify_events(pd.read_parquet(d / "events.parquet")), "coverage": cov}


@dataclass
class TeamContext:
    name: str
    ds_dir: Path
    customers: pd.DataFrame
    products: pd.DataFrame
    monthly: pd.DataFrame
    events: pd.DataFrame
    coverage: pd.DataFrame | None
    grain: str = "month"
    mcfg: MonthlyConfig = field(default_factory=MonthlyConfig)
    det: object = MONTHLY_DETECT
    panel: pd.DataFrame | None = None
    preds: dict[str, pd.DataFrame] = field(default_factory=dict)
    product_stops: pd.DataFrame | None = None
    alerts: list[Alert] = field(default_factory=list)
    tools: dict = field(default_factory=lambda: dict(TEAM_TOOLS))
    tool_descriptions: dict = field(default_factory=lambda: dict(TEAM_TOOL_DESCRIPTIONS))
    _m: dict = field(default_factory=dict, repr=False)
    # Candidate B (deliverables/early_detection_impl): reassess inside the suppression window when a new high-specificity sign appears
    reassess_on_specific: bool = field(default_factory=lambda: os.environ.get("WASHEEJ_REASSESS", "") == "1")

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, name: str, ds_dir: Path | None = None, run_detection: bool = True, ignore_coverage: bool = False) -> "TeamContext":
        f = read_public(name, ds_dir, ignore_coverage)
        return cls.from_frames(name, f, run_detection, ds_dir=Path(ds_dir or team_dataset_dir(name)))

    @classmethod
    def from_frames(cls, name: str, f: dict, run_detection: bool = True, ds_dir: Path | None = None) -> "TeamContext":
        """Build a context from in-memory public tables (used by the chronological engine, which only ever
        passes the records delivered so far)."""
        ctx = cls(name=name, ds_dir=Path(ds_dir or team_dataset_dir(name)), customers=f["customers"], products=f["products"],
                  monthly=f["monthly"], events=f["events"], coverage=f.get("coverage"))
        if run_detection:
            ctx.run_detection()
        return ctx

    def run_detection(self) -> list[Alert]:
        self.panel = long_panel(self.monthly, self.products, self.coverage)
        pm = predict_monthly(self.panel, self.customers, self.mcfg)
        self.preds = {PRIMARY: pm[PRIMARY_METHOD], SECONDARY: pm[SECONDARY_METHOD], LAG: pm[LAG_METHOD]}
        mo = self.monthly
        if self.coverage is not None:      # a month not received cannot show a product stopping
            miss = self.coverage[self.coverage.status != "received"][["customer_id", "month"]].assign(_m=1)
            mo = mo.merge(miss, on=["customer_id", "month"], how="left")
            mo = mo[mo._m.isna()].drop(columns="_m")
        self.product_stops = pd.concat([product_events(mo, self.products), service_events(mo),
                                        interaction_events(self.events, pd.DatetimeIndex(sorted(self.monthly.month.unique())))],
                                       ignore_index=True)
        specific = None
        if self.reassess_on_specific:
            from washeej.team.review import sign_panel, specific_sign_months
            specific = specific_sign_months(sign_panel(self.monthly, self.events, self.coverage))
        self.alerts = detect_monthly({PRIMARY_METHOD: pm[PRIMARY_METHOD], SECONDARY_METHOD: pm[SECONDARY_METHOD]},
                                     self.product_stops, self.det, specific)
        return self.alerts

    # ------------------------------------------------------------------ point-in-time accessors
    def upto(self, cid: str, month) -> pd.DataFrame:
        """The customer's monthly rows up to and including `month` (never later). Months not received
        in a coverage table are removed (unknown, not zero)."""
        if cid not in self._m:
            m = self.monthly[self.monthly.customer_id == cid].sort_values("month")
            if self.coverage is not None:
                bad = set(self.coverage[(self.coverage.customer_id == cid) & (self.coverage.status != "received")].month)
                m = m[~m.month.isin(bad)]
            self._m[cid] = m
        m = self._m[cid]
        return m[m.month <= pd.Timestamp(month).to_period("M").to_timestamp()]

    def events_upto(self, cid: str, as_of, days: int = 120) -> pd.DataFrame:
        e = self.events[self.events.customer_id == cid]
        a = pd.Timestamp(as_of)
        return e[(e.event_date <= a) & (e.event_date > a - pd.Timedelta(days=days))].sort_values("event_date")

    def products_asof(self, cid: str, month) -> set[str]:
        end = pd.Timestamp(month) + pd.offsets.MonthEnd(0)
        p = self.products[(self.products.customer_id == cid) & (self.products.open_date <= end)]
        return set(p[p.close_date.isna() | (p.close_date > end)].product_code)

    def products_ever(self, cid: str) -> set[str]:
        return set(self.products[self.products.customer_id == cid].product_code)

    # ------------------------------------------------------------------ shapes the existing UI/workflow read
    @property
    def holdings(self) -> pd.DataFrame:
        p = self.products
        return pd.DataFrame({"customer_id": p.customer_id, "product_code": p.product_code.map(lambda c: PRODUCT_TO_TAXONOMY.get(c, c)),
                             "account_id": None, "eligible_date": pd.NaT, "offered_date": pd.NaT,
                             "adopted_date": p.open_date, "closed_date": p.close_date})

    @property
    def facilities(self) -> pd.DataFrame:
        p = self.products[self.products.product_code == "WCF"]
        lim = (self.monthly[self.monthly.utilization > 0].assign(limit=lambda d: d.loan_outstanding / d.utilization)
               .groupby("customer_id").limit.median())
        return pd.DataFrame({"customer_id": p.customer_id, "product_code": "WCF", "limit_sar": p.customer_id.map(lim).fillna(0.0),
                             "start_date": p.open_date, "end_date": p.close_date})

    def customer(self, cid: str) -> pd.Series:
        return self.customers.set_index("customer_id").loc[cid]

    def alert(self, alert_id: str) -> Alert:
        return next(a for a in self.alerts if a.alert_id == alert_id)

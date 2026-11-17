"""Read-only analytical context shared by detection, evidence tools and the UI.

Loads PUBLIC tables and the clean ledger of one dataset, fits the baselines, runs tiered detection.
Never opens hidden ground-truth files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.baselines import FitConfig, build_context, predict, prepare
from washeej.detect import DetectConfig, detect_tiered, dormancy_events
from washeej.schemas import Alert

PRIMARY, SECONDARY = "pooled_hijri", "lag52"


@dataclass
class DataContext:
    name: str
    ds_dir: Path
    customers: pd.DataFrame
    holdings: pd.DataFrame
    facilities: pd.DataFrame
    balances: pd.DataFrame
    panel: pd.DataFrame
    txns: pd.DataFrame
    fit: FitConfig = field(default_factory=FitConfig)
    det: DetectConfig = field(default_factory=DetectConfig)
    preds: dict[str, pd.DataFrame] = field(default_factory=dict)
    dormancy: pd.DataFrame | None = None
    alerts: list[Alert] = field(default_factory=list)
    _by_cust: dict = field(default_factory=dict, repr=False)

    @classmethod
    def load(cls, name: str, ds_dir: Path | None = None, run_detection: bool = True) -> "DataContext":
        d = ds_dir or config.dataset_dir(name)
        tx = pd.read_parquet(d / "clean" / "transactions.parquet")
        tx["value_date"] = pd.to_datetime(tx["value_date"])
        bal = pd.read_parquet(d / "balances.parquet")
        bal["date"] = pd.to_datetime(bal["date"])
        ctx = cls(name=name, ds_dir=d, customers=pd.read_parquet(d / "customers.parquet"),
                  holdings=pd.read_parquet(d / "product_holdings.parquet"),
                  facilities=pd.read_parquet(d / "facilities.parquet"), balances=bal,
                  panel=pd.read_parquet(d / "clean" / "weekly_panel.parquet"), txns=tx)
        if run_detection:
            ctx.run_detection()
        return ctx

    def run_detection(self, start: str = "2024-07-07", end: str | None = None) -> list[Alert]:
        p = prepare(self.panel, self.customers, self.fit)
        bctx = build_context(p, [PRIMARY, SECONDARY])
        self.preds = {m: predict(p, m, self.fit, bctx) for m in (PRIMARY, SECONDARY)}
        end = end or str(self.panel.week_start.max().date())
        weeks = pd.date_range(start, end, freq="7D")
        self.dormancy = dormancy_events(self.txns, self.holdings, weeks, pd.Timestamp(self.fit.fit_end), self.det)
        self.alerts = detect_tiered(self.preds[PRIMARY], self.preds[SECONDARY], self.det, self.dormancy)
        return self.alerts

    def cust_txns(self, cid: str) -> pd.DataFrame:
        if not self._by_cust:
            self._by_cust = {k: g for k, g in self.txns.groupby("customer_id")}
        return self._by_cust.get(cid, self.txns.iloc[0:0])

    def customer(self, cid: str) -> pd.Series:
        return self.customers.set_index("customer_id").loc[cid]

    def alert(self, alert_id: str) -> Alert:
        return next(a for a in self.alerts if a.alert_id == alert_id)

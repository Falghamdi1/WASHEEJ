"""The live simulation lab: any compatible SYNTHETIC dataset, replayed record by record in arrival order.
SYNTHETIC DATA SIMULATION. Not connected to any bank system. Separate from the product's own engine
(washeej/api/server.py SIM): nothing here changes the product's cases, customers or the manager workflow.

What happens, in order (one queue, sorted by arrival day, then kind, then customer):
  1. a record arrives    interaction, product closure, raw feed row (transaction, end-of-day balance, payroll file,
                         facility event), or one customer's monthly summary row
  2. it is folded into that customer's state (month-to-date money in and out, top payer's share, latest balance,
                         latest payroll file, latest message, latest monthly figures). Missing stays missing.
  3. when every monthly row of month M has arrived, the EXISTING monthly detector runs on the records delivered so far
     (washeej.team.context.TeamContext, unchanged): new alerts are investigated by the existing agent and gate, and
     a customer who already has a case gets "case updated" with the old and new level.

What this is not: the detector is monthly. A transaction or a message changes the customer's state at once but can
only change a risk assessment at the next month's detection run. No alert is created anywhere else.
The answer key (hidden/) is never opened here: post-run evaluation is eval/live_eval.py.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from washeej import config
from washeej.context import PRIMARY
from washeej.live import sources
from washeej.live.engine import SIM_LABEL, Engine, Event
from washeej.team.concern import LEVEL_LABEL
from washeej.team.context import TeamContext, classify_events, team_dataset_dir

SRC = ("interaction", "closure", "transaction", "balance", "payroll", "facility", "monthly", "close")
RANK = {"monthly": 1, "close": 2}                     # same day: feeds and messages, then monthly rows, then detection
RAW_SRC = {"transactions": "transaction", "balances": "balance", "payroll_files": "payroll", "facility_events": "facility"}
KEEP_EVENTS = 4000                                    # the stream keeps the latest events; every counter covers the whole run
LADDER = ("normal", "contextual_change", "monitor", "early_warning", "high_priority")   # inconclusive is off the ladder
EXTERNAL_IN = ("collection", "pos", "ecom", "other_in")


class IncompatibleDataset(Exception):
    def __init__(self, report: sources.Report):
        super().__init__("; ".join(report.errors) or "dataset not usable")
        self.report = report


class LabEngine(Engine):
    """The existing chronological engine, fed one record at a time from a validated dataset."""

    def __init__(self, dataset: str, start: str | None = None, end: str | None = None, raw: bool = True, snapshot_day: int = 1,
                 loaded: tuple | None = None):
        frames, feeds, report = loaded or sources.load(dataset, raw=raw)
        if frames is None:
            raise IncompatibleDataset(report)
        frames = dict(frames)
        frames["events"] = classify_events(frames["events"])
        self.dataset, self.snapshot_day, self.ignore_coverage = dataset, snapshot_day, False
        self.source, self.feeds, self.report = frames, (feeds if raw else {}), report
        mo = frames["monthly"]
        first, last = mo.month.min(), mo.month.max()
        self.start = pd.Timestamp(start) if start else first
        self.end = pd.Timestamp(end) if end else (last + pd.DateOffset(months=1) + pd.Timedelta(days=snapshot_day - 1))
        self.log_dir = config.SYNTH / "live_runs" / "lab"
        self.lock = threading.RLock()
        self.new_event = threading.Condition(self.lock)
        cov = frames["coverage"]
        bad = cov[cov.status != "received"] if cov is not None else None
        self._not_received = {} if bad is None else {(str(r.customer_id), pd.Timestamp(r.month)): str(r.status) for r in bad.itertuples()}
        self._build_queue()
        self.reset()

    # ------------------------------------------------------------------ the arrival queue
    def _build_queue(self) -> None:
        parts = []

        def add(src: str, days: pd.Series, idx: np.ndarray | None = None) -> None:
            d = pd.to_datetime(days).dt.normalize()
            keep = (d >= self.start.normalize()) & (d <= self.end)
            d = d[keep]
            i = (np.arange(len(keep)) if idx is None else idx)[keep.to_numpy()]
            if len(d):
                parts.append((d.to_numpy("datetime64[D]").astype(np.int32), np.full(len(d), RANK.get(src, 0), np.int8),
                              np.full(len(d), SRC.index(src), np.int8), i.astype(np.int64)))

        s = self.source
        add("interaction", s["events"].event_date)
        pr = s["products"]
        closed = pr.close_date.notna().to_numpy()
        add("closure", pr.close_date[closed].reset_index(drop=True), np.flatnonzero(closed))
        for feed, src in RAW_SRC.items():
            if feed in self.feeds:
                add(src, self.feeds[feed].arrives)
        mo = s["monthly"]
        delivery = mo.month + pd.DateOffset(months=1) + pd.Timedelta(days=self.snapshot_day - 1)
        add("monthly", delivery)
        months = pd.Series(sorted(mo.month.unique()))
        self._months = months
        add("close", months + pd.DateOffset(months=1) + pd.Timedelta(days=self.snapshot_day - 1))
        if parts:
            day, rank, src, idx = (np.concatenate(x) for x in zip(*parts))
        else:
            day = rank = src = idx = np.array([], np.int64)
        cust = np.zeros(len(idx), np.int64)                      # customer order inside a day: deterministic, file order irrelevant
        mo_rank = {c: k for k, c in enumerate(sorted(s["customers"].customer_id))}
        for code, name in enumerate(SRC):
            sel = src == code
            if not sel.any() or name == "close":
                continue
            frame = {"interaction": s["events"], "closure": pr, "monthly": mo}.get(name)
            if frame is None:
                frame = self.feeds[{v: k for k, v in RAW_SRC.items()}[name]]
            ids = frame.customer_id.to_numpy()[idx[sel]]
            cust[sel] = [mo_rank.get(str(c), -1) for c in ids]
        o = np.lexsort((idx, cust, src, rank, day))
        self.q_day, self.q_rank, self.q_src, self.q_idx = day[o], rank[o], src[o], idx[o]
        self.n_records = int((self.q_src != SRC.index("close")).sum())
        self.by_source_total = {SRC[c]: int((self.q_src == c).sum()) for c in np.unique(self.q_src)}

    # ------------------------------------------------------------------ state
    def reset(self) -> None:
        with self.lock:
            self.today = self.start
            self.pos = 0
            self.events: list[Event] = []
            self.seq = 0
            self.cases, self.alerts, self.investigations, self.assessments = {}, {}, {}, {}
            self.ctx = None
            self.state: dict[str, dict] = {}
            self.timeline: dict[str, list] = {}
            self.threads: dict[str, dict] = {}                # customer -> their latest case and its level
            self.by_type: dict[str, int] = {}
            self.by_source: dict[str, int] = {}
            self.touched: set[str] = set()
            self.stats = dict(records_processed=0, snapshots=0, interactions=0, customers_monitored=0, checks=0, candidates=0,
                              cases_open=0, cases_suppressed=0, cases_inconclusive=0, cases_updated=0, level_raised=0, level_lowered=0,
                              no_current_detection=0, dq_warnings=0, processing_errors=0, late_rows=0, days_processed=0,
                              detection_runs=0, wall_seconds=0.0, future_checks=0)
            self.status = "ready"
            self._coverage_note_sent = False
            self.run_id = f"lab-{self.dataset}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
            self._emit("sim.reset", "notice", f"Lab ready on {self.dataset}: {self.n_records:,} records to replay, "
                       f"{self.start:%d %b %Y} to {self.end:%d %b %Y}. {SIM_LABEL}",
                       data={"dataset": self.dataset, "records": self.n_records, "by_source": self.by_source_total,
                             "start": str(self.start.date()), "end": str(self.end.date()), "granularity": self.report.summary.get("granularity")})

    def _emit(self, type_: str, severity: str, message: str, customer_id=None, case_id=None, data_date=None, data=None) -> Event:
        self.seq += 1
        e = Event(seq=self.seq, type=type_, sim_date=str(self.today.date()), data_date=data_date, severity=severity, message=message,
                  customer_id=customer_id, case_id=case_id, data=data or {})
        self.events.append(e)
        if len(self.events) > 2 * KEEP_EVENTS:
            del self.events[:len(self.events) - KEEP_EVENTS]
        self.by_type[type_] = self.by_type.get(type_, 0) + 1
        return e

    def since(self, seq: int, limit: int = 400) -> list[Event]:
        ev = self.events
        if not ev:
            return []
        i = max(0, seq - ev[0].seq + 1)
        return ev[i:i + limit]

    @property
    def finished(self) -> bool:
        return self.pos >= len(self.q_src)

    def _cs(self, cid: str) -> dict:
        s = self.state.get(cid)
        if s is None:
            s = self.state[cid] = dict(records=0, mtd_month=None, mtd_in=0.0, mtd_out=0.0, payers={}, top_payer_share=None,
                                       own_out_mtd=0.0, balance=None, balance_date=None, payroll=None, interactions=0,
                                       last_message=None, other_bank_mentions=0, closed_products=[], monthly=None,
                                       months_received=0, months_missing=0, last_at=None)
        return s

    # ------------------------------------------------------------------ stepping
    def step_record(self) -> list[Event]:
        """Process exactly one queued record (or one month-end detection run)."""
        with self.lock:
            if self.finished:
                return []
            n0 = self.seq
            t0 = time.perf_counter()
            self._advance_to(self.q_day[self.pos])
            self._handle(self.pos, detail=True)
            self.pos += 1
            self._done(t0)
            return self.since(n0)

    def step_day(self) -> list[Event]:
        """Process every record of the next day that has records (empty days are skipped, the clock moves on)."""
        with self.lock:
            if self.finished:
                return []
            n0 = self.seq
            t0 = time.perf_counter()
            day = self.q_day[self.pos]
            self._advance_to(day)
            end = self.pos + int(np.searchsorted(self.q_day[self.pos:], day, side="right"))
            self._handle_slice(self.pos, end)
            self.pos = end
            self._done(t0)
            return self.since(n0)

    def step_month(self) -> list[Event]:
        """Run until the next month-end detection run has been processed (or the queue ends)."""
        runs, out = self.stats["detection_runs"], []
        while not self.finished and self.stats["detection_runs"] == runs:
            out += self.step_day()
        return out

    def run_until(self, until=None) -> None:
        stop = (pd.Timestamp(until) if until is not None else self.end).to_datetime64().astype("datetime64[D]").astype(np.int32)
        while not self.finished and self.q_day[self.pos] <= stop:
            self.step_day()

    def _advance_to(self, day) -> None:
        d = pd.Timestamp(np.datetime64(int(day), "D"))
        if d > self.today:
            self.stats["days_processed"] += (d - self.today).days
        self.today = max(self.today, d)

    def _done(self, t0: float) -> None:
        self.stats["wall_seconds"] += time.perf_counter() - t0
        if self.finished and self.status != "completed":
            self.status = "completed"
            self._emit("sim.completed", "notice", f"Replay completed: {self.stats['records_processed']:,} records, "
                       f"{self.stats['detection_runs']} monthly detection runs, {len(self.cases)} alerts investigated.", data=dict(self.stats))

    def _handle_slice(self, a: int, b: int) -> None:
        src = self.q_src[a:b]
        for code in np.unique(src):
            name = SRC[code]
            rows = self.q_idx[a:b][src == code]
            if name in ("transaction", "balance") and len(rows) > 1:
                self._batch_feed(name, rows)
            elif name == "monthly" and len(rows) > 1:
                self._batch_monthly(rows)
            elif name == "close":
                for i in rows:
                    self._safe(self._close_month, int(i))
            else:
                for i in rows:
                    self._safe(self._row, name, int(i), True)

    def _handle(self, pos: int, detail: bool) -> None:
        name, i = SRC[self.q_src[pos]], int(self.q_idx[pos])
        if name == "close":
            self._safe(self._close_month, i)
        else:
            self._safe(self._row, name, i, detail)

    def _safe(self, fn, *a) -> None:
        try:
            fn(*a)
        except Exception as err:                                     # a bad record is reported, never silently skipped
            self.stats["processing_errors"] += 1
            self._emit("dq.processing_error", "warning", f"A record could not be processed and was set aside: {err}",
                       data={"error": str(err)[:300], "step": getattr(fn, "__name__", "")})

    # ------------------------------------------------------------------ one record
    def _count(self, src: str, cid: str | None, n: int = 1) -> None:
        self.stats["records_processed"] += n
        self.by_source[src] = self.by_source.get(src, 0) + n
        if cid:
            self.touched.add(cid)

    def _row(self, name: str, i: int, detail: bool) -> None:
        if name == "interaction":
            r = self.source["events"].iloc[i]
            cid = str(r.customer_id)
            self._count(name, cid)
            self.stats["interactions"] += 1
            s = self._cs(cid)
            s["records"] += 1
            s["interactions"] += 1
            s["last_at"] = str(r.event_date)
            s["last_message"] = dict(date=str(r.event_date.date()), intent=r.intent, type=r.event_type)
            if r.other_bank_reference:
                s["other_bank_mentions"] += 1
            flag = "; mentions another bank or provider" if r.other_bank_reference else ""
            sev = "notice" if r.intent in ("exit_signal", "external_offer", "service_failure", "complaint", "distress") else "info"
            self._emit("record.interaction", sev, f"Customer message received ({str(r.event_type).replace('_', ' ')}): reads as "
                       f"{str(r.intent).replace('_', ' ')}{flag}.", customer_id=cid, data_date=str(r.event_date.date()),
                       data={"source": "interactions", "intent": r.intent, "sentiment": r.sentiment, "channel": r.channel,
                             "event_type": r.event_type, "other_bank_reference": bool(r.other_bank_reference), "text_ar": r.text_ar,
                             "effect": {"interactions": s["interactions"], "other_bank_mentions": s["other_bank_mentions"]}})
        elif name == "closure":
            r = self.source["products"].iloc[i]
            cid = str(r.customer_id)
            self._count(name, cid)
            s = self._cs(cid)
            s["records"] += 1
            s["closed_products"].append(str(r.product_code))
            self._emit("record.product_closed", "notice", f"Product closed: {r.product_code}.", customer_id=cid,
                       data_date=str(pd.Timestamp(r.close_date).date()),
                       data={"source": "products", "product": str(r.product_code), "effect": {"closed_products": len(s["closed_products"])}})
        elif name == "monthly":
            self._monthly_row(i, detail=detail)
        else:
            self._feed_row(name, i)

    def _feed_row(self, name: str, i: int) -> None:
        feed = {v: k for k, v in RAW_SRC.items()}[name]
        r = self.feeds[feed].iloc[i]
        cid = str(r.customer_id)
        self._count(name, cid)
        s = self._cs(cid)
        s["records"] += 1
        s["last_at"] = str(r.arrives)
        when = str(pd.Timestamp(r["date"] if "date" in r.index else r.get("submitted_at")).date())
        if name == "transaction":
            before = s["top_payer_share"]
            self._fold_transactions(self.feeds["transactions"].iloc[[i]])
            amount = float(r.amount)
            effect = {"money_in_month_to_date": round(s["mtd_in"], 2), "money_out_month_to_date": round(s["mtd_out"], 2),
                      "top_payer_share": s["top_payer_share"], "top_payer_share_before": before}
            self._emit("record.transaction", "info", f"Transaction: {r.direction} {amount:,.2f} SAR ({r.flow}).", customer_id=cid,
                       data_date=when, data={"source": "transactions", "flow": str(r.flow), "direction": str(r.direction),
                                             "amount": amount, "counterparty": str(r.get("counterparty_id", "")), "effect": effect})
        elif name == "balance":
            before = s["balance"]
            s["balance"], s["balance_date"] = float(r.eod_balance), when
            self._emit("record.balance", "info", f"End-of-day balance {s['balance']:,.2f} SAR.", customer_id=cid, data_date=when,
                       data={"source": "balances", "amount": s["balance"],
                             "effect": {"balance": s["balance"], "change": None if before is None else round(s["balance"] - before, 2)}})
        elif name == "payroll":
            before = s["payroll"]
            s["payroll"] = dict(date=str(pd.Timestamp(r.get("submitted_at")).date()), amount=float(r.amount),
                                beneficiaries=int(r.beneficiaries), rejected=int(r.get("rejected_items") or 0))
            ch = None if before is None else s["payroll"]["beneficiaries"] - before["beneficiaries"]
            self._emit("record.payroll", "notice" if ch and ch < 0 else "info",
                       f"Payroll file: {s['payroll']['beneficiaries']} employees, {s['payroll']['amount']:,.2f} SAR"
                       + (f" ({ch:+d} employees since the last file)" if ch else "") + ".",
                       customer_id=cid, data_date=s["payroll"]["date"],
                       data={"source": "payroll_files", "amount": s["payroll"]["amount"], "effect": {**s["payroll"], "employees_change": ch}})
        elif name == "facility":
            self._emit("record.facility", "notice", f"Facility event: {str(r.event).replace('_', ' ')}.", customer_id=cid, data_date=when,
                       data={"source": "facility_events", "event": str(r.event)})

    def _fold_transactions(self, t: pd.DataFrame) -> int:
        """Month-to-date money in and out, and the top payer's share of external money in, per customer, by the month the
        rows describe. A row for a month the customer has already moved past is counted as late, not re-opened.
        Returns how many customers' top-payer share moved by 10 points or more."""
        amt = t.amount.astype("float64").to_numpy()
        inn = (t.direction.astype(str) == "in").to_numpy()
        own = t.is_own_account.fillna(False).astype(bool).to_numpy() if "is_own_account" in t else np.zeros(len(t), bool)
        ext = inn & ~own & t.flow.astype(str).isin(EXTERNAL_IN).to_numpy()
        df = pd.DataFrame(dict(c=t.customer_id.astype(str).to_numpy(), m=pd.to_datetime(t["date"]).dt.strftime("%Y-%m").to_numpy(),
                               i=np.where(inn, amt, 0.0), o=np.where(inn, 0.0, amt), w=np.where(~inn & own, amt, 0.0)))
        sums = df.groupby(["c", "m"], sort=True)[["i", "o", "w"]].sum()
        pay: dict = {}
        if ext.any() and "counterparty_id" in t:
            q = df[ext].assign(p=t.counterparty_id.astype(str).to_numpy()[ext], a=amt[ext])
            for (c, m, cp), v in q.groupby(["c", "m", "p"], sort=False).a.sum().items():
                pay.setdefault((c, m), {})[cp] = float(v)
        moved = 0
        for (c, m), i, o, w in zip(sums.index, sums.i.to_numpy(), sums.o.to_numpy(), sums.w.to_numpy()):
            st = self._cs(c)
            if st["mtd_month"] is not None and m < st["mtd_month"]:
                self.stats["late_rows"] += int(((df.c == c) & (df.m == m)).sum())
                continue
            if m != st["mtd_month"]:
                st.update(mtd_month=m, mtd_in=0.0, mtd_out=0.0, payers={}, own_out_mtd=0.0)
            before = st["top_payer_share"]
            st["mtd_in"] += float(i)
            st["mtd_out"] += float(o)
            st["own_out_mtd"] += float(w)
            for cp, v in pay.get((c, m), {}).items():
                st["payers"][cp] = st["payers"].get(cp, 0.0) + v
            total = sum(st["payers"].values())
            st["top_payer_share"] = round(max(st["payers"].values()) / total, 3) if total > 0 else None
            if before is not None and st["top_payer_share"] is not None and abs(st["top_payer_share"] - before) >= 0.10:
                moved += 1
        return moved

    def _batch_feed(self, name: str, rows: np.ndarray) -> None:
        feed = {v: k for k, v in RAW_SRC.items()}[name]
        t = self.feeds[feed].iloc[rows]
        cids, counts = np.unique(t.customer_id.astype(str).to_numpy(), return_counts=True)
        last_at = str(t.arrives.max())
        for c, n in zip(cids, counts):
            st = self._cs(c)
            st["records"] += int(n)
            st["last_at"] = last_at
        self.touched.update(cids)
        changed = 0
        if name == "transaction":
            changed = self._fold_transactions(t)
        else:
            last = t.assign(_c=t.customer_id.astype(str).to_numpy()).groupby("_c", sort=False).tail(1)
            for c, bal, d in zip(last._c, last.eod_balance.astype("float64"), pd.to_datetime(last["date"])):
                st = self._cs(c)
                st["balance"], st["balance_date"] = float(bal), str(d.date())
        self.stats["records_processed"] += len(t)
        self.by_source[name] = self.by_source.get(name, 0) + len(t)
        self._emit("record.batch", "info", f"{len(t):,} {'transactions' if name == 'transaction' else 'end-of-day balances'} arrived for "
                   f"{t.customer_id.nunique()} customers" + (f"; the top payer's share moved by 10 points or more for {changed}" if changed else "")
                   + ".", data={"source": feed, "rows": len(t), "customers": int(t.customer_id.nunique()), "top_payer_moved": changed})

    def _monthly_row(self, i: int, detail: bool) -> dict:
        r = self.source["monthly"].iloc[i]
        cid, m = str(r.customer_id), pd.Timestamp(r.month)
        self._count("monthly", cid)
        s = self._cs(cid)
        s["records"] += 1
        status = self._not_received.get((cid, m), "received")
        figures = {k: (None if pd.isna(r[k]) else float(r[k])) for k in ("inflow_amount", "payroll_amount", "avg_balance",
                                                                           "pos_volume", "ecom_volume", "digital_logins")}
        prev = s["monthly"]
        dd = str((m + pd.offsets.MonthEnd(0)).date())
        if status != "received":
            s["months_missing"] += 1
            self.stats["dq_warnings"] += 1
            self._emit("dq.missing_month", "warning", f"Feed for {m:%b %Y} not received ({status}): treated as unknown, not zero.",
                       customer_id=cid, data_date=dd, data={"source": "monthly", "month": str(m.date()), "status": status})
        else:
            s["months_received"] += 1
            s["monthly"] = dict(month=str(m.date()), **figures)
        if detail:
            change = {}
            if prev and status == "received":
                for k, v in figures.items():
                    p = prev.get(k)
                    change[k] = None if v is None or not p else round((v - p) / abs(p) * 100, 1)
            unknown = [k for k, v in figures.items() if v is None]
            self._emit("record.monthly", "info", f"Monthly summary for {m:%b %Y} arrived" + ("" if status == "received" else " (not received)")
                       + (f"; unknown: {', '.join(unknown)}" if unknown else "") + ".", customer_id=cid, data_date=dd,
                       data={"source": "monthly", "month": str(m.date()), "status": status, "figures": figures,
                             "change_vs_previous_pct": change, "unknown": unknown})
        return figures

    def _batch_monthly(self, rows: np.ndarray) -> None:
        m = pd.Timestamp(self.source["monthly"].iloc[rows[0]].month)
        for i in rows:
            self._monthly_row(int(i), detail=False)
        self._emit("record.snapshot", "info", f"Monthly summaries for {m:%b %Y} arrived for {len(rows)} customers "
                   "(monthly totals, not daily activity).", data_date=str((m + pd.offsets.MonthEnd(0)).date()),
                   data={"source": "monthly", "month": str(m.date()), "rows": int(len(rows))})

    # ------------------------------------------------------------------ month-end detection (the existing detector)
    def _close_month(self, k: int) -> None:
        m = pd.Timestamp(self._months.iloc[k])
        dd = str((m + pd.offsets.MonthEnd(0)).date())
        f = self._delivered_frames()
        self.stats["snapshots"] += 1
        self.stats["detection_runs"] += 1
        # no-future guard: the detector must only ever see what has arrived
        assert f["monthly"].empty or f["monthly"].month.max() <= m, "a later month reached the detector"
        assert f["events"].empty or f["events"].event_date.max() <= self.today, "a later message reached the detector"
        self.stats["future_checks"] += 1
        n_cust = int(f["monthly"][f["monthly"].month == m].customer_id.nunique())
        self._emit("detection.started", "info", f"Month-end detection for {m:%b %Y}: comparing {n_cust} customers' figures with their "
                   "own history and their sector, using records delivered up to today only.", data_date=dd,
                   data={"month": str(m.date()), "customers": n_cust})
        if self.source["coverage"] is None and not self._coverage_note_sent:
            self._coverage_note_sent = True
            self.stats["dq_warnings"] += 1
            self._emit("dq.coverage_unknown", "warning", "Feed completeness is not recorded in this dataset: reported zeros are taken as "
                       "observed zeros.", data_date=dd)
        t0 = time.perf_counter()
        ctx = TeamContext.from_frames(self.dataset, f, run_detection=True, ds_dir=team_dataset_dir(self.dataset))
        self.ctx = ctx
        self.stats["customers_monitored"] = int(f["monthly"].customer_id.nunique())
        p = ctx.preds[PRIMARY]
        cur = p[p.week_start == m]
        checked = int(cur.z.notna().sum())
        self.stats["checks"] += checked
        self._emit("baseline.updated", "info", f"Compared {checked} monthly figures with what each customer normally does; "
                   f"{int((cur.z < -1).sum())} were below normal.", data_date=dd,
                   data={"series_checked": checked, "below_range": int((cur.z < -1).sum()), "too_little_history": int(cur.z.isna().sum())})
        below = {}
        for cid, g in cur.groupby("customer_id", sort=False):
            z = {r.measure: (None if pd.isna(r.z) else round(float(r.z), 2)) for r in g.itertuples()}
            entry = dict(month=str(m.date()), z=z, below=[k for k, v in z.items() if v is not None and v < -1],
                         value={r.measure: (None if pd.isna(r.value_sar) else round(float(r.value_sar), 2)) for r in g.itertuples()},
                         expected={r.measure: (None if pd.isna(r.expected_sar) else round(float(r.expected_sar), 2)) for r in g.itertuples()},
                         alert=None, concern=None, enough_history=any(v is not None for v in z.values()))
            self.timeline.setdefault(str(cid), []).append(entry)
            below[str(cid)] = entry
        new = [a for a in ctx.alerts if pd.Timestamp(a.as_of).to_period("M").to_timestamp() == m and a.alert_id not in self.alerts]
        hit = set()
        for a in new:
            cid = str(a.customer_id)
            prev = self.threads.get(cid)
            self._open_case(ctx, a, dd)
            asm = self.assessments[a.alert_id]
            if cid in below:
                below[cid].update(alert=a.alert_id, concern=asm.concern)
            hit.add(cid)
            if prev is not None:
                was, now = prev["concern"], asm.concern
                if was == now:
                    way = "unchanged"
                elif was in LADDER and now in LADDER:
                    way = "raised" if LADDER.index(now) > LADDER.index(was) else "lowered"
                else:
                    way = "changed"                          # to or from inconclusive: neither up nor down
                self.stats["cases_updated"] += 1
                if way in ("raised", "lowered"):
                    self.stats[f"level_{way}"] += 1
                self._emit("case.updated", "notice" if way == "raised" else "info",
                           f"New evidence for this customer ({m:%b %Y}): level {LEVEL_LABEL.get(was, was)} -> {LEVEL_LABEL.get(now, now)}.",
                           customer_id=cid, case_id=a.alert_id, data_date=dd,
                           data={"previous_case": prev["case_id"], "from": was, "to": now, "direction": way})
            self.threads[cid] = dict(case_id=a.alert_id, concern=asm.concern, month=str(m.date()), detected=True)
        for cid, th in self.threads.items():
            if cid in hit or not th.get("detected"):
                continue
            e = below.get(cid)
            if e is None or not e["enough_history"]:
                continue
            th["detected"] = False                                   # said once, until the next detection
            self.stats["no_current_detection"] += 1
            self._emit("case.no_current_detection", "info", f"No detection condition met for this customer in {m:%b %Y}"
                       + ("; its figures are within the expected range." if not e["below"] else
                          f"; still below normal: {', '.join(e['below'])}.") + " The existing case is unchanged; the manager decides.",
                       customer_id=cid, case_id=th["case_id"], data_date=dd,
                       data={"case": th["case_id"], "below": e["below"], "concern": th["concern"]})
        quiet = int(cur.customer_id.nunique()) - len(hit)
        self._emit("detection.finished", "notice" if new else "info",
                   f"Detection for {m:%b %Y} finished in {time.perf_counter() - t0:.1f}s: {len(new)} new alert(s); "
                   f"{quiet} customers met no detection condition.", data_date=dd,
                   data={"month": str(m.date()), "new_alerts": len(new), "no_condition_met": quiet, "seconds": round(time.perf_counter() - t0, 2)})

    # ------------------------------------------------------------------ what the page shows
    def snapshot(self) -> dict:
        last = self.events[-1] if self.events else None
        secs = self.stats["wall_seconds"] or 1e-9
        nxt = None if self.finished else str(pd.Timestamp(np.datetime64(int(self.q_day[self.pos]), "D")).date())
        return dict(label=SIM_LABEL, dataset=self.dataset, status=self.status, today=str(self.today.date()), next_record_day=nxt,
                    start=str(self.start.date()), end=str(self.end.date()), stats=dict(self.stats), position=self.pos,
                    total=int(len(self.q_src)), records_total=self.n_records, by_source=dict(self.by_source),
                    by_source_total=self.by_source_total, by_type=dict(self.by_type), customers_affected=len(self.touched),
                    customers=int(self.source["customers"].customer_id.nunique()),
                    records_per_second=round(self.stats["records_processed"] / secs, 1), last_event=last.to_json() if last else None,
                    n_events=self.seq, report=self.report.to_json())

    def customer(self, cid: str) -> dict | None:
        cu = self.source["customers"]
        row = cu[cu.customer_id == cid]
        if row.empty:
            return None
        r = row.iloc[0]
        series = []
        if self.ctx is not None:
            p = self.ctx.preds[PRIMARY]
            g = p[p.customer_id == cid]
            for mname, h in g.groupby("measure"):
                series.append(dict(measure=mname, points=[dict(month=str(x.week_start.date()),
                                                                value=None if pd.isna(x.value_sar) else float(x.value_sar),
                                                                expected=None if pd.isna(x.expected_sar) else float(x.expected_sar),
                                                                lower=None if pd.isna(x.lower_sar) else float(x.lower_sar),
                                                                z=None if pd.isna(x.z) else float(x.z)) for x in h.sort_values("week_start").itertuples()]))
        cases = []
        for cid_case, c in self.cases.items():
            if c.customer_id != cid:
                continue
            inv = self.investigations.get(cid_case)
            asm = self.assessments.get(cid_case)
            ev = [] if inv is None else [dict(id=e.evidence_id, direction=e.direction, hypothesis=e.hypothesis, text=e.text, strength=e.strength)
                                         for e in inv.diagnosis.evidence if e.available and e.direction in ("for", "against")]
            cases.append(dict(case_id=cid_case, month=c.data_month, opened_on=c.opened_on, status=c.status, concern=c.concern,
                              verdict=c.verdict, confidence=c.confidence, headline=c.headline, action=c.action_title,
                              trigger=c.trigger, gate=None if inv is None else inv.gate.passed,
                              primary=None if asm is None else asm.primary_explanation, evidence_for=[e for e in ev if e["direction"] == "for"][:6],
                              evidence_against=[e for e in ev if e["direction"] == "against"][:4],
                              unknowns=[] if inv is None else list(inv.report.missing_evidence or [])[:4]))
        recent = [e.to_json() for e in self.events if e.customer_id == cid][-40:]
        return dict(customer_id=cid, company_name=None if pd.isna(r.get("company_name")) else str(r.get("company_name")),
                    sector=str(r.sector), state=self.state.get(cid), timeline=self.timeline.get(cid, []), series=series,
                    cases=sorted(cases, key=lambda x: x["month"]), thread=self.threads.get(cid), recent_events=recent)


# ---------------------------------------------------------------------------------------------- the controller
class LabRunner:
    """One person's lab: an engine, a background thread and the pace. Pace is records or simulated days per second."""

    def __init__(self):
        self.engine: LabEngine | None = None
        self.unit, self.rate = "day", 7.0                          # 0 = as fast as possible
        self.running = False
        self.thread: threading.Thread | None = None
        self.stop_flag = threading.Event()
        self.error: str | None = None
        self.used = time.time()

    def load(self, dataset: str, start: str | None = None, end: str | None = None, raw: bool = True) -> None:
        self.pause()
        self.engine = LabEngine(dataset, start=start, end=end, raw=raw)
        self.error = None

    def reset(self) -> None:
        self.pause()
        if self.engine:
            self.engine.reset()

    def speed(self, unit: str, rate: float) -> None:
        if unit not in ("record", "day"):
            raise ValueError("unit must be record or day")
        self.unit, self.rate = unit, max(0.0, min(float(rate), 10000.0))

    def _run(self) -> None:
        e = self.engine
        try:
            while not self.stop_flag.is_set() and not e.finished:
                t0 = time.perf_counter()
                before = e.today
                if self.unit == "record":
                    e.step_record()
                    wait = 1.0 / self.rate if self.rate else 0
                else:
                    e.step_day()
                    wait = max(1, (e.today - before).days) / self.rate if self.rate else 0
                if wait:
                    self.stop_flag.wait(max(0.0, wait - (time.perf_counter() - t0)))
        except Exception as err:                                     # reported on the page; the run stops
            self.error = str(err)
            e.status = "error"
            e._emit("sim.error", "warning", f"The replay stopped: {err}")
        self.running = False
        if not e.finished and e.status != "error":
            e.status = "paused"
            e._emit("sim.paused", "info", f"Replay paused at {e.today:%d %b %Y} ({e.pos:,} of {len(e.q_src):,} queue items).")

    def start(self) -> None:
        if self.running or not self.engine or self.engine.finished:
            return
        self.stop_flag.clear()
        self.running = True
        self.engine.status = "running"
        self.engine._emit("sim.running", "info", f"Replay running at {self.rate:g} {'records' if self.unit == 'record' else 'days'} per second"
                          if self.rate else "Replay running as fast as possible.", data={"unit": self.unit, "rate": self.rate})
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def pause(self) -> None:
        if self.running:
            self.stop_flag.set()
            if self.thread:
                self.thread.join(timeout=120)
        self.running = False

    def step(self, unit: str) -> None:
        self.pause()
        e = self.engine
        {"record": e.step_record, "day": e.step_day, "month": e.step_month}[unit]()
        if not e.finished:
            e.status = "paused"

    def state(self) -> dict:
        self.used = time.time()
        if not self.engine:
            return dict(loaded=False, running=False, unit=self.unit, rate=self.rate)
        s = self.engine.snapshot()
        s.update(loaded=True, running=self.running, unit=self.unit, rate=self.rate, error=self.error)
        return s


class LabSessions:
    """At most `limit` labs in memory, one per person; the least recently used idle one is dropped first."""

    def __init__(self, limit: int = 3):
        self.limit = limit
        self.items: OrderedDict[str, LabRunner] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key: str) -> LabRunner:
        with self.lock:
            r = self.items.get(key)
            if r is None:
                idle = [k for k, v in self.items.items() if not v.running]
                while len(self.items) >= self.limit and idle:
                    self.items.pop(idle.pop(0))
                r = self.items[key] = LabRunner()
            self.items.move_to_end(key)
            return r

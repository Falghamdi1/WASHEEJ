"""Program Phase 6: acceptance checks on generator v4 DEVELOPMENT data (15 section 6). SYNTHETIC DATA ONLY. Evaluation code.

  python -m eval.p6_dq_v4 run       writes data_intelligence/p6_dq_v4.json and prints a summary

Checks (none of them looks at detection performance):
  loader      the team loader's checks per dataset (fail / warn)
  counts      customers and roles per bank and regime
  scan        artifact scan per bank (central): no one_role, step or whole flags allowed
  shortcuts   static attributes alone (AUC limit 0.60), note text before onset, note kinds in one role only
  coverage    every coverage state occurs (canon.coverage) at monthly as-of dates
  mapping     bank-format delivery files -> canon -> money in per customer-month equals the product's monthly table;
              no auto-mapped field wrong, no critical field auto-mapped, duplicates found
  observable  hidden first_observable_at: share of decliners observable, never before the footprint
  volatility  median sd of monthly log money-in change, healthy customers (target 0.35-0.50, V-2)
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from canon import coverage as CV
from canon import mapping as M
from canon.catalogue import FIELDS
from eval import dq_v3
from eval import p6_artifact_scan as S
from washeej import config

BANKS, REGIMES, SEEDS = ("a", "b", "c", "d"), ("pessimistic", "central", "favourable"), (1, 2, 3)
EVENT_BANKS = ("a", "c", "d")
BUSINESS_IN = ("collection", "pos", "ecom")
OUT = config.ROOT / "data" / "processed" / "analysis_results" / "data_intelligence" / "p6_dq_v4.json"


def name(bank, regime, i, split="dev"):
    return f"p6v4_{bank}_{regime}_{split}{i}"


def _d(n):
    return config.SYNTH / n


def loader_and_counts() -> dict:
    out = {}
    for b in BANKS:
        for r in REGIMES:
            for i in SEEDS:
                n = name(b, r, i)
                rep = json.loads((_d(n) / "meta" / "validation_report.json").read_text(encoding="utf-8"))
                t = pd.read_parquet(_d(n) / "hidden" / "v3_truth_hidden.parquet")
                out[n] = dict(loader_fail=[c["check"] for c in rep["checks"] if c["status"] == "fail"],
                              loader_warn=[c["check"] for c in rep["checks"] if c["status"] == "warn"],
                              roles=t.role.value_counts().to_dict(), customers=len(t))
    return out


def scan() -> dict:
    out = {}
    for b in EVENT_BANKS:
        f = S.scan([name(b, "central", i) for i in SEEDS])
        bad = f[f.flag.isin(["one_role", "step", "whole"])]
        out[b] = dict(flags=bad.drop(columns=["other_roles"], errors="ignore").to_dict("records"), n_values=len(f),
                      review=f[f.flag == "ratio"][["check", "table", "value", "healthy_share", "decline_share"]].to_dict("records"))
    return out


def shortcuts() -> dict:
    out = {}
    for b in ("a", "c"):                                                  # bank D delivers no notes
        out[b] = dq_v3.shortcuts([dq_v3.load(name(b, "central", i)) for i in SEEDS])
        out[b] = {k: v for k, v in out[b].items() if k in ("n_decline", "n_healthy", "static_attributes_auc", "static_limit",
                                                          "note_text_only_auc_before_onset", "note_kinds_found_in_one_role_only")}
    return out


def coverage() -> dict:
    out = {}
    for b in BANKS:
        n = name(b, "central", 1)
        fb = pd.read_parquet(_d(n) / "events" / "feed_batches.parquet").assign(source=lambda x: x.customer_id + "|" + x.source_name)
        prof = json.loads((_d(n) / "meta" / "bank_profile.json").read_text(encoding="utf-8"))
        avail = set(fb[fb.source_name.isin(prof["sources"])].source)
        counts: dict[str, int] = {}
        for as_of in pd.date_range(fb.period.min() + pd.DateOffset(months=6), fb.period.max() + pd.DateOffset(months=1), freq="MS"):
            st = CV.states(fb[["source", "period", "due_at"]], fb[fb.received_at <= as_of][["source", "period", "rows"]], available=avail, as_of=as_of)
            for k, v in st.state.value_counts().items():
                counts[k] = counts.get(k, 0) + int(v)
        out[b] = counts
    return out


def _money_in(tx: pd.DataFrame) -> pd.Series:
    t = tx[tx.flow.isin(BUSINESS_IN)]
    v = np.where(t.direction == "in", t.amount, -t.amount)               # a reversal or correction in an inflow flow nets off
    return pd.Series(v, index=t.index).groupby([t.customer_id, t.booking_date.dt.to_period("M").dt.to_timestamp()]).sum()


def mapping() -> dict:
    out = {}
    for b in BANKS:
        n = name(b, "central", 1)
        key = json.loads((_d(n) / "hidden" / "delivery_mapping_hidden.json").read_text(encoding="utf-8"))["key"]
        dups = pd.read_parquet(_d(n) / "hidden" / "delivery_duplicates_hidden.parquet")
        res, canon_tables = dict(auto=[], confirm=0, truth=0, wrong_auto=[], critical_auto=[], duplicates_removed=0,
                                 duplicates_injected=int(len(dups))), {}
        for tbl, answers in key.items():
            df = pd.read_parquet(_d(n) / "delivery" / f"{tbl}.parquet")
            props = M.propose(df, bank=b, table=tbl)
            for p in props:
                exp = answers.get(p.source_field, [None])[0]
                if p.status == "auto":
                    res["auto"].append(p.source_field)
                    if p.canonical != exp:
                        res["wrong_auto"].append([p.source_field, p.canonical, exp])
                    if p.canonical and FIELDS[p.canonical].criticality == "critical":
                        res["critical_auto"].append(p.source_field)
                res["confirm"] += p.status == "confirm"
                res["truth"] += p.status == "truth"
            mp = M.confirm(props, {f: (v[0], v[1]) for f, v in answers.items() if v[0]}, bank=b, version="dq-1")
            c_, removed = M.dedupe(M.apply(mp, df))
            res["duplicates_removed"] += removed or 0
            canon_tables[tbl] = c_
        if "accounts" in canon_tables:
            canon_tables["transactions"] = M.attach_customer(canon_tables["transactions"], canon_tables["accounts"])
        if "monthly_flows" in canon_tables:
            m = canon_tables["monthly_flows"]
            got = m[m.flow.isin(BUSINESS_IN)].groupby(["customer_id", "month"]).amount.sum()
        else:
            got = _money_in(canon_tables["transactions"])
        mo = pd.read_parquet(_d(n) / "public" / "monthly.parquet").merge(pd.read_parquet(_d(n) / "public" / "data_coverage.parquet"),
                                                                           on=["customer_id", "month"])
        mo = mo[mo.status == "received"].set_index(["customer_id", "month"]).inflow_amount
        got.index.names = mo.index.names
        diff = (got.reindex(mo.index).fillna(0) - mo).abs()
        res |= dict(customer_months=int(len(mo)), max_abs_diff_sar=round(float(diff.max()), 2), months_off_by_more_than_1_sar=int((diff > 1).sum()))
        out[b] = res
    return out


def observable() -> dict:
    out = {}
    for r in REGIMES:
        rows = []
        for b in BANKS:
            for i in SEEDS:
                n = name(b, r, i)
                t = pd.read_parquet(_d(n) / "hidden" / "v3_truth_hidden.parquet").set_index("customer_id")
                ob = pd.read_parquet(_d(n) / "hidden" / "v4_observable_hidden.parquet")
                d = t[t.role == "decline"]
                first = ob.groupby("customer_id").first_observable_at.min().reindex(d.index)
                start = d.footprint_start_at.fillna(d.onset_at)
                lead = (d.onset_at - first).dt.days
                rows.append(pd.DataFrame(dict(lead=lead, never=first.isna(), before_fp=(first < start).fillna(False))))
        x = pd.concat(rows)
        out[r] = dict(decliners=len(x), never_observable=int(x.never.sum()), observable_before_footprint=int(x.before_fp.sum()),
                      **{f"observable_{k}d_before_onset": int((x.lead >= k).sum()) for k in (7, 30, 60, 90)},
                      observable_only_at_or_after_onset=int(((x.lead <= 0) & ~x.never).sum()))
    return out


def volatility() -> dict:
    out = {}
    for b in BANKS:
        vals = []
        for i in SEEDS:
            n = name(b, "central", i)
            mo = pd.read_parquet(_d(n) / "public" / "monthly.parquet").merge(pd.read_parquet(_d(n) / "public" / "data_coverage.parquet"),
                                                                               on=["customer_id", "month"])
            t = pd.read_parquet(_d(n) / "hidden" / "v3_truth_hidden.parquet")
            mo = mo[(mo.status == "received") & mo.customer_id.isin(t[t.role == "healthy"].customer_id)].sort_values(["customer_id", "month"])
            for _, g in mo.groupby("customer_id"):
                x = g.inflow_amount.to_numpy(float)
                ok = (x[1:] > 0) & (x[:-1] > 0)
                dlt = np.log(x[1:][ok] / x[:-1][ok])
                if len(dlt) >= 6:
                    vals.append(dlt.std(ddof=1))
        out[b] = round(float(np.median(vals)), 3)
    return out


def run() -> None:
    res = dict(label=config.SYNTHETIC_LABEL)
    for k, f in (("loader", loader_and_counts), ("scan", scan), ("shortcuts", shortcuts), ("coverage", coverage), ("mapping", mapping),
                 ("observable", observable), ("volatility", volatility)):
        res[k] = f()
        print(k, "done", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    fails = {n: v["loader_fail"] for n, v in res["loader"].items() if v["loader_fail"]}
    print("loader fails:", fails or "none")
    print("scan flags:", {b: [(x["check"], x["value"], x["healthy_share"], x["decline_share"]) for x in v["flags"]] for b, v in res["scan"].items()})
    print("shortcuts:", res["shortcuts"])
    print("coverage:", res["coverage"])
    print("mapping:", {b: {k: v for k, v in m.items()} for b, m in res["mapping"].items()})
    print("observable:", res["observable"])
    print("volatility:", res["volatility"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run}[sys.argv[1]]()

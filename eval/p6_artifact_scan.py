"""Program Phase 6, Workstream 1: artifact scan of generated data. SYNTHETIC DATA ONLY. Evaluation code: reads hidden truth.

  python -m eval.p6_artifact_scan run        (v3.1 central development data only; validation and test are not read)

Four checks, every coded value of every event table, healthy against decline customers:
  presence     share of customers with at least one such event; flag `one_role` if one side has it and the other never does
  calendar     transactions on the first or last day of a month, per flow; same flag
  onset_step   file-level rate (late payroll files, rejected items) after onset against healthy; flag `step` at 5x or more
  whole_move   of payers or payroll branches that lose 20% or more, the share that leave entirely; flag `whole` when it
               exceeds the healthy share by 0.3 or more
A flag is a finding to review; `one_role` and `whole` describe the generator, not the world. Thresholds were set so that
the five artifacts already known (03 section 6) are found; values never flagged before are the new information.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from washeej import config

DEV = ["team_v41_central_dev1", "team_v41_central_dev2", "team_v41_central_dev3"]
OUT = config.ROOT / "data" / "processed" / "analysis_results" / "data_intelligence" / "p6_artifact_scan.json"
MIN_CUSTOMERS, ONE_ROLE_SHARE, RATIO, STEP, WHOLE_GAP, MIN_MOVED = 3, 0.02, 5.0, 5.0, 0.3, 20


def _dir(name):
    return config.ROOT / "data" / "processed" / "synthetic" / name


PAYROLL_COLS = dict(customer_id="object", branch="object", cycle="datetime64[ns]", due_date="datetime64[ns]", submitted_at="datetime64[ns]",
                    available_at="datetime64[ns]", beneficiaries="int64", amount="float64", rejected_items="int64")
INTERACTION_COLS = dict(customer_id="object", occurred_at="datetime64[ns]", available_at="datetime64[ns]", event_type="object",
                        channel="object", ai_sentiment="object", status="object")


def _opt(path, cols: dict) -> pd.DataFrame:
    """A table the bank does not deliver (v4 bank D: payroll files, notes) is empty, not an error."""
    return pd.read_parquet(path) if path.exists() else pd.DataFrame({c: pd.Series(dtype=t) for c, t in cols.items()})


def load(names: list[str]) -> dict[str, pd.DataFrame]:
    out: dict[str, list] = {}
    for n in names:
        d = _dir(n)
        tabs = {"truth": pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet",
                                         columns=["customer_id", "role", "scenario_id", "onset_at"]),
                "transactions": pd.read_parquet(d / "events" / "transactions.parquet",
                                                columns=["customer_id", "date", "flow", "direction", "counterparty_id", "amount", "is_own_account"]),
                "payroll_files": _opt(d / "events" / "payroll_files.parquet", PAYROLL_COLS),
                "facility_events": pd.read_parquet(d / "events" / "facility_events.parquet"),
                "interactions": _opt(d / "events" / "interactions.parquet", INTERACTION_COLS),
                "coverage": pd.read_parquet(d / "events" / "coverage.parquet")}
        for k, v in tabs.items():
            v = v.copy()
            v["customer_id"] = n + ":" + v["customer_id"].astype(str)
            out.setdefault(k, []).append(v)
    return {k: pd.concat(v, ignore_index=True) for k, v in out.items()}


def presence(ev: pd.DataFrame, truth: pd.DataFrame, table: str, field: str, check: str = "presence") -> pd.DataFrame:
    """ev: customer_id, value, at. Share of customers per role with at least one event of each value."""
    t = truth.set_index("customer_id")
    n_h, n_d = int((t.role == "healthy").sum()), int((t.role == "decline").sum())
    e = ev.assign(role=ev.customer_id.map(t.role), onset=ev.customer_id.map(t.onset_at))
    rows = []
    for value, g in e.groupby("value"):
        h = g[g.role == "healthy"].customer_id.nunique()
        d = g[g.role == "decline"]
        dn = d.customer_id.nunique()
        hs, ds = h / max(n_h, 1), dn / max(n_d, 1)
        flag = ""
        if (h == 0 and dn >= MIN_CUSTOMERS and ds >= ONE_ROLE_SHARE) or (dn == 0 and h >= MIN_CUSTOMERS and hs >= ONE_ROLE_SHARE):
            flag = "one_role"
        elif min(hs, ds) > 0 and max(hs, ds) / min(hs, ds) >= RATIO and min(h, dn) >= MIN_CUSTOMERS:
            flag = "ratio"
        rows.append(dict(check=check, table=table, field=field, value=str(value), healthy_share=round(hs, 4), decline_share=round(ds, 4),
                         decline_before_onset=round(d[d["at"] < d.onset].customer_id.nunique() / max(n_d, 1), 4),
                         decline_after_onset=round(d[d["at"] >= d.onset].customer_id.nunique() / max(n_d, 1), 4),
                         other_roles={r: int(x.customer_id.nunique()) for r, x in g[~g.role.isin(["healthy", "decline"])].groupby("role")},
                         flag=flag))
    return pd.DataFrame(rows)


def whole_share(before: pd.Series, after: pd.Series) -> float:
    """Of units that lost 20% or more, the share that left entirely (95% or more)."""
    ret = after.fillna(0).to_numpy() / before.to_numpy()
    moved = ret < 0.8
    return float((ret[moved] <= 0.05).mean()) if moved.any() else float("nan")


def _anchor(truth: pd.DataFrame, data_start: pd.Series, data_end: pd.Series) -> pd.Series:
    """Onset for decliners; the middle of the data for everyone else (a pseudo-onset for comparison)."""
    t = truth.set_index("customer_id")
    mid = data_start + (data_end - data_start) / 2
    return t.onset_at.where(t.role == "decline").fillna(mid.reindex(t.index))


def _windows(df, at, unit, amount, anchor):
    a = df.customer_id.map(anchor)
    pre = (df[at] < a) & (df[at] >= a - pd.DateOffset(months=6))
    post = (df[at] >= a + pd.DateOffset(months=3)) & (df[at] < a + pd.DateOffset(months=9))
    b = df[pre].groupby(["customer_id", unit])[amount].sum()
    f = df[post].groupby(["customer_id", unit])[amount].sum()
    return b[b > 0], f.reindex(b[b > 0].index)


def whole_moves(T: dict, truth: pd.DataFrame) -> pd.DataFrame:
    tx, pf = T["transactions"], T["payroll_files"]
    span = tx.groupby("customer_id").date.agg(["min", "max"])
    anchor = _anchor(truth, span["min"], span["max"])
    scen = truth.set_index("customer_id")
    rows = []
    for table, df, at, unit, amount in [("transactions", tx[(tx.flow == "collection") & (tx.direction == "in")], "date", "counterparty_id", "amount"),
                                        ("payroll_files", pf, "cycle", "branch", "beneficiaries")]:
        b, f = _windows(df, at, unit, amount, anchor)
        key = pd.Series(b.index.get_level_values(0), index=b.index)
        role, sc = key.map(scen.role), key.map(scen.scenario_id)
        healthy = whole_share(b[role == "healthy"], f[role == "healthy"])
        for s in sorted(sc[role == "decline"].unique()):
            m = (role == "decline") & (sc == s)
            ret = f[m].fillna(0) / b[m]
            moved = int((ret < 0.8).sum())
            ws = whole_share(b[m], f[m])
            flag = "whole" if moved >= MIN_MOVED and ws - healthy >= WHOLE_GAP else ""
            rows.append(dict(check="whole_move", table=table, field=unit, value=f"{'payers' if table == 'transactions' else 'branches'}|{s}",
                             healthy_share=round(healthy, 3), decline_share=round(ws, 3), moved_units=moved, flag=flag))
    return pd.DataFrame(rows)


def onset_steps(T: dict, truth: pd.DataFrame) -> pd.DataFrame:
    pf = T["payroll_files"].copy()
    pf["late"] = pf.submitted_at > pf.due_date
    pf["rejected"] = pf.rejected_items > 0
    t = truth.set_index("customer_id")
    pf["role"], pf["scenario"], pf["onset"] = (pf.customer_id.map(t[c]) for c in ("role", "scenario_id", "onset_at"))
    rows = []
    for kind in ("late", "rejected"):
        h = pf[pf.role == "healthy"][kind].mean()
        for s, g in pf[pf.role == "decline"].groupby("scenario"):
            pre, post = g[g.cycle < g.onset][kind], g[g.cycle >= g.onset][kind]
            r = post.mean() / h if h > 0 else np.inf
            flag = "step" if len(post) >= 30 and r >= STEP else ""
            rows.append(dict(check="onset_step", table="payroll_files", field=kind, value=f"{kind}|{s}", healthy_share=round(h, 4),
                             decline_before_onset=round(pre.mean(), 4) if len(pre) else None, decline_after_onset=round(post.mean(), 4),
                             files_after=len(post), flag=flag))
    return pd.DataFrame(rows)


def scan(names: list[str] = DEV) -> pd.DataFrame:
    return scan_tables(load(names))


def scan_tables(T: dict) -> pd.DataFrame:
    """T: truth, transactions, payroll_files, facility_events, interactions, coverage (one or more datasets joined)."""
    truth = T["truth"]
    tx = T["transactions"]
    parts = []
    ev = lambda df, value, at: pd.DataFrame({"customer_id": df.customer_id, "value": value, "at": df[at]})
    parts.append(presence(ev(T["facility_events"], T["facility_events"].event, "date"), truth, "facility_events", "event"))
    for col in ("event_type", "channel", "ai_sentiment", "status"):
        parts.append(presence(ev(T["interactions"], T["interactions"][col], "occurred_at"), truth, "interactions", col))
    combo = tx.flow + "|" + tx.direction + np.where(tx.is_own_account, "|own", "")
    parts.append(presence(ev(tx, combo, "date"), truth, "transactions", "flow|direction|own"))
    parts.append(presence(ev(T["coverage"], T["coverage"].status, "month"), truth, "coverage", "status"))
    for pos, mask in (("first_day", tx.date.dt.day == 1), ("last_day", tx.date.dt.day == tx.date.dt.days_in_month)):
        sub = tx[mask]
        parts.append(presence(ev(sub, sub.flow + "|" + pos, "date"), truth, "transactions", "flow|day_of_month", check="calendar"))
    parts += [onset_steps(T, truth), whole_moves(T, truth)]
    return pd.concat(parts, ignore_index=True).fillna({"flag": ""})


def run() -> None:
    f = scan()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(label=config.SYNTHETIC_LABEL, datasets=DEV, findings=f.to_dict("records")),
                              ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f[f.flag != ""].drop(columns=["other_roles"], errors="ignore").to_string())
    print(len(f), "values scanned,", int((f.flag != "").sum()), "flagged")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run}[sys.argv[1]]()

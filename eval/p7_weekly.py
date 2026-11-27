"""Program Phase 7, weekly 7-day track W1 (protocol 20 sections 3 and 4.1). SYNTHETIC DATA ONLY. Development data only.

  python -m eval.p7_weekly run        writes data_intelligence/p7_weekly.json

Banks A, C and D only (bank B delivers monthly data: "not supported"). Assessed every Sunday t from rows with date in the
last 28 days and available_at <= t. Indicators (fixed in the protocol): money in, distinct paying counterparties, own-account
transfers out, average end-of-day balance (each against the customer's median of the previous 26 Sundays), payroll
beneficiaries (A, C), complaint / service-failure / price notes in the last 28 days (A, C).
W1 = logistic for onset within 7 days, fitted on central seeds other than the scored one, added to S0 with a threshold
keeping the stress-set false-positive rate within S0 + 0.5 points. S0's 7-day result is what its monthly warnings give.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from eval import early_eval as E
from eval import p7_dev as D
from eval import p7_harness as H
from eval import phase4_candidates as P4
from simgen.generator_v4 import BUSINESS_IN
from washeej import config

BANKS = ("a", "c", "d")
HIST_WEEKS, WIN = 26, 27                  # usual = median of the previous 26 Sundays; window = date in [t - 27, t]
NOTE_TYPES = {"شكوى", "تعطل خدمة", "تفاوض على الأسعار"}
CACHE = config.RESULTS / "data_intelligence" / "p7_weekly"


def _grid(start, end):
    first = start + pd.Timedelta(days=(6 - start.dayofweek) % 7)
    return pd.date_range(first, end, freq="7D")


def _window_sum(df, cids, sundays, date, avail, value):
    """Sum of `value` over rows with date in [t-27, t] and avail <= t, for every customer and Sunday t (difference array)."""
    s0 = sundays[0]
    ci = pd.Index(cids).get_indexer(df.customer_id)
    lo = np.maximum(df[date].values, df[avail].values)
    ws = np.ceil((lo - s0.to_datetime64()) / np.timedelta64(7, "D")).astype(int)
    we = np.floor(((df[date].values + np.timedelta64(WIN, "D")) - s0.to_datetime64()) / np.timedelta64(7, "D")).astype(int)
    ws, we = np.clip(ws, 0, len(sundays)), np.clip(we, -1, len(sundays) - 1)
    ok = (ws <= we) & (ci >= 0)
    acc = np.zeros((len(cids), len(sundays) + 1))
    v = np.asarray(value if not isinstance(value, str) else df[value].values, dtype=float)
    np.add.at(acc, (ci[ok], ws[ok]), v[ok])
    np.add.at(acc, (ci[ok], we[ok] + 1), -v[ok])
    return np.cumsum(acc, axis=1)[:, :-1]


def _distinct(df, cids, sundays, date, avail, key):
    s0 = sundays[0]
    lo = np.maximum(df[date].values, df[avail].values)
    ws = np.clip(np.ceil((lo - s0.to_datetime64()) / np.timedelta64(7, "D")).astype(int), 0, len(sundays))
    we = np.clip(np.floor(((df[date].values + np.timedelta64(WIN, "D")) - s0.to_datetime64()) / np.timedelta64(7, "D")).astype(int), -1, len(sundays) - 1)
    x = pd.DataFrame(dict(c=df.customer_id.values, k=df[key].values, ws=ws, we=we))
    x = x[x.ws <= x.we].drop_duplicates()
    span = (x.we - x.ws + 1).to_numpy()
    rep = x.loc[x.index.repeat(span)].assign(w=lambda z: z.ws + z.groupby(level=0).cumcount())
    n = rep.drop_duplicates(["c", "k", "w"]).groupby(["c", "w"]).size()
    out = np.zeros((len(cids), len(sundays)))
    ci = pd.Index(cids).get_indexer(n.index.get_level_values(0))
    out[ci, n.index.get_level_values(1)] = n.to_numpy()
    return out


def _ratio(m):
    usual = pd.DataFrame(m).T.rolling(HIST_WEEKS, min_periods=HIST_WEEKS).median().shift(1).T.to_numpy()
    return m / np.where(usual > 0, usual, np.nan)


def weekly(b, r, i) -> pd.DataFrame:
    path = CACHE / f"{D.fr(b, r, i)}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    s = config.SYNTH / D.src(b, r, i)
    ev = lambda t: pd.read_parquet(s / "events" / f"{t}.parquet") if (s / "events" / f"{t}.parquet").exists() else None
    tx = ev("transactions")
    cids = np.sort(tx.customer_id.unique())
    sundays = _grid(tx.date.min(), tx.date.max())
    feats = {}
    inflow = tx[tx.flow.isin(BUSINESS_IN)]
    feats["w_money_in"] = _ratio(_window_sum(inflow, cids, sundays, "date", "available_at", "amount"))
    coll = tx[tx.flow == "collection"]
    feats["w_payers"] = _ratio(_distinct(coll, cids, sundays, "date", "available_at", "counterparty_id"))
    own = tx[tx.flow == "own_out"]
    feats["w_own_out"] = np.clip(_window_sum(own, cids, sundays, "date", "available_at", "amount") /
                                 np.maximum(pd.DataFrame(_window_sum(own, cids, sundays, "date", "available_at", "amount")).T.rolling(HIST_WEEKS, min_periods=HIST_WEEKS).median().shift(1).T.to_numpy(), 1.0), 0, 50)
    bal = ev("balances")
    bsum = _window_sum(bal, cids, sundays, "date", "available_at", "eod_balance")
    bcnt = _window_sum(bal, cids, sundays, "date", "available_at", np.ones(len(bal)))
    feats["w_balance"] = _ratio(bsum / np.where(bcnt > 0, bcnt, np.nan))
    pf, it = ev("payroll_files"), ev("interactions")
    if pf is not None:
        feats["w_payroll_benef"] = _ratio(_window_sum(pf, cids, sundays, "submitted_at", "available_at", "beneficiaries"))
    if it is not None:
        n = it[it.event_type.isin(NOTE_TYPES)]
        feats["w_notes"] = _window_sum(n, cids, sundays, "occurred_at", "available_at", np.ones(len(n)))
    idx = pd.MultiIndex.from_product([cids, sundays], names=["customer_id", "t"])
    f = pd.DataFrame({k: v.ravel() for k, v in feats.items()}, index=idx).reset_index()
    f["wi"] = np.tile(np.arange(len(sundays)), len(cids))
    f = f[f.wi >= HIST_WEEKS + 4]
    CACHE.mkdir(parents=True, exist_ok=True)
    f.to_parquet(path, index=False)
    return f


def frame(b, r, i) -> pd.DataFrame:
    n = D.fr(b, r, i)
    f = E.prefix(weekly(b, r, i), n)
    t = D.load(b, r, i)["truth"].set_index("customer_id")
    f["role"] = t.role.reindex(f.customer_id).to_numpy()
    f["lead"] = (pd.to_datetime(t.change_onset_month.reindex(f.customer_id).to_numpy()) - f.t.to_numpy()) / np.timedelta64(1, "D")
    return f


def rows7(f):
    use = f.role.isin(["healthy", "recovery"]) | ((f.role == "decline") & (f.lead > 0))
    return f[use].assign(y=((f.role == "decline") & (f.lead > 0) & (f.lead <= 7)).astype(int)[use])


def s0_hit7(b, r) -> set:
    """Decliners whose monthly S0 warnings reach the RM at least 7 days before onset, inside the valid window."""
    truth = D.pool(b, r, "truth").set_index("customer_id")
    fl = D.load_flags(b, r, "WASHEEJ warning")
    on = fl.customer_id.map(truth.change_onset_month.where(truth.role == "decline"))
    fl = fl[on.notna()]
    on = on[on.notna()]
    rel = (fl.month.dt.year - on.dt.year) * 12 + fl.month.dt.month - on.dt.month
    lead = (on - (fl.month + pd.offsets.MonthBegin(1) + pd.Timedelta(days=H.ASSESS_DAY[b] - 1))).dt.days
    ok = (rel >= -D.WINDOW) & (rel <= E.W_END) & (lead >= 7)
    return set(fl.customer_id[ok])


def evaluate(b, r, wk_fires: pd.DataFrame) -> dict:
    truth = D.pool(b, r, "truth").set_index("customer_id")
    dec = truth.index[truth.role == "decline"]
    stress = truth.index[truth.role.isin(["healthy", "recovery"])]
    s0 = set(D.load_flags(b, r, "WASHEEJ warning").customer_id)
    on = wk_fires.customer_id.map(truth.change_onset_month.where(truth.role == "decline"))
    lead = (on - wk_fires.t).dt.days
    wk_hit = set(wk_fires.customer_id[(lead >= 7) & (lead <= D.WINDOW * 30.5)])
    base = s0_hit7(b, r)
    out = dict(S0_early7=E._ci(len(base & set(dec)), len(dec)), added_early7=E._ci(len((base | wk_hit) & set(dec)), len(dec)),
               S0_stress_fp=E._ci(len(s0 & set(stress)), len(stress)),
               added_stress_fp=E._ci(len((s0 | set(wk_fires.customer_id)) & set(stress)), len(stress)))
    out["gain"] = E._ci(out["added_early7"]["k"] - out["S0_early7"]["k"], len(dec))
    return out


def run() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, protocol="20_Phase7_Protocol.md section 4.1", banks={}, not_supported=["b"])
    for b in BANKS:
        fs = {(r, i): frame(b, r, i) for r in D.REGIMES for i in D.SEEDS}
        cols = [c for c in fs[("central", 1)].columns if c.startswith("w_")]
        sc = {}
        for i in D.SEEDS:
            tr = pd.concat([rows7(fs[("central", k)]) for k in D.SEEDS if k != i], ignore_index=True)
            model = P4.make("lr").fit(P4.matrix(tr, cols), tr.y)
            for r in D.REGIMES:
                f = fs[(r, i)]
                sc[(r, i)] = f[["customer_id", "t"]].assign(p=model.predict_proba(P4.matrix(f, cols))[:, 1])
        truth = D.pool(b, "central", "truth").set_index("customer_id")
        stress = truth.index[truth.role.isin(["healthy", "recovery"])]
        best = pd.concat([sc[("central", i)] for i in D.SEEDS]).groupby("customer_id").p.max().reindex(stress).fillna(-np.inf)
        s0 = pd.Series(stress.isin(set(D.load_flags(b, "central", "WASHEEJ warning").customer_id)), index=stress)
        thr = H.matched_threshold(best, s0)
        res["banks"][b] = dict(threshold=thr, columns=cols)
        for r in D.REGIMES:
            x = pd.concat([sc[(r, i)] for i in D.SEEDS], ignore_index=True)
            res["banks"][b][r] = evaluate(b, r, x[x.p >= thr])
        print(b, {r: (res["banks"][b][r]["S0_early7"]["k"], res["banks"][b][r]["added_early7"]["k"], res["banks"][b][r]["S0_stress_fp"]["k"],
                      res["banks"][b][r]["added_stress_fp"]["k"]) for r in D.REGIMES}, flush=True)
        (config.RESULTS / "data_intelligence" / "p7_weekly.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"run": run}[sys.argv[1]]()

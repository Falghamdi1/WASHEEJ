"""Monthly baselines and change detection for the team-schema data (customer x month). SYNTHETIC DATA.

Why a monthly path: the approved dataset is a monthly snapshot, not a transaction ledger, so the weekly
pooled Hijri regression (washeej/baselines.py) cannot be fitted on it. The detection RULE is reused
unchanged (washeej.detect.breach_table: persistent, material, statistically unusual shortfall); only the
expected values are built monthly. All baselines use data strictly before the predicted month.

Baselines (log scale, y = log(value + c)):
  level6         naive level: median of y over months t-8..t-3 (6 months, skipping the 2 most recent so a
                 slow decline does not pull its own baseline down). No calendar knowledge.
  level6_sector  level6 + the same-month median deviation of sector peers (customer excluded, >= 4 peers).
                 Peers' month-t values are known at month end, so this uses no future data. It carries the
                 sector's Ramadan / Eid / summer movement from the first year, when no own last-year exists.
  lag12          same month last year x trailing growth (needs 15 months; reported in eval as the
                 'same-period-last-year' baseline that CLAUDE.md requires, not used for alerts).
sigma: robust SD (1.4826 x MAD) of the customer's own past residuals for that method; floor 0.05.
Months marked not received in a data-coverage table are NaN: never zero, never a breach.
"""
from __future__ import annotations

from dataclasses import dataclass

import warnings

import numpy as np
import pandas as pd

from washeej.calendar import events_in_window
from washeej.detect import DetectConfig, breach_table
from washeej.schemas import Alert, MeasureChange, Window

PRIMARY_METHOD, SECONDARY_METHOD, LAG_METHOD = "level6_sector", "level6", "lag12"

# measure -> product that must be held for the series to exist (None = always)
MEASURE_PRODUCT = {"inflow_amount": None, "avg_balance": None, "digital_logins": None, "payroll_amount": "PAYROLL",
                   "card_sales": ("POS", "ECOM"), "pos_volume": "POS", "ecom_volume": "ECOM"}
MEASURE_LABEL = {"inflow_amount": "Money in", "avg_balance": "Average balance", "digital_logins": "Digital logins",
                 "payroll_amount": "Payroll paid through the bank", "card_sales": "Card sales (POS + e-commerce)",
                 "pos_volume": "POS sales", "ecom_volume": "E-commerce sales"}

MONTHLY_DETECT = DetectConfig(window=3, min_breaches=2, z_breach=1.0, z_window=1.0, material=0.15, suppress_weeks=3)
SUPPORT_MATERIAL = 0.25
# DESIGN CHOICES, not fitted to labels: a 3-month window with 2 breaches mirrors the weekly 8/6 rule
# ("sustained, not a blip"). CORE measures carry the relationship's money (money in, payroll, POS,
# e-commerce). SUPPORT measures (average balance, digital logins) move early but are noisy (payment timing,
# staff behaviour), so they need a larger shortfall (25%) and can only raise a WATCH, never an ALERT.
# Card collections are judged as POS + e-commerce together: a fall in one channel that the other absorbs is
# a channel question, not money leaving the bank, so the single channels are SUPPORT measures.
CORE_MEASURES = ("inflow_amount", "payroll_amount", "card_sales")
SUPPORT_MEASURES = ("avg_balance", "digital_logins", "pos_volume", "ecom_volume")


@dataclass(frozen=True)
class MonthlyConfig:
    level_months: int = 6
    gap_months: int = 2
    min_obs: int = 4
    min_peers: int = 4
    sigma_floor: float = 0.05
    min_history_months: int = 6
    offset_from: str = "history"     # "full" = Stage 2 behaviour (log offset from the whole series)


def long_panel(monthly: pd.DataFrame, products: pd.DataFrame, coverage: pd.DataFrame | None = None) -> pd.DataFrame:
    """customer x measure x month, values in the measure's unit; NaN where the month was not received.
    A series exists only when its producing product was ever held (no 'decline' for a product never used)."""
    held = products.groupby("customer_id").product_code.agg(set).to_dict()
    rows = []
    monthly = monthly.assign(card_sales=monthly.pos_volume + monthly.ecom_volume)
    for m, prod in MEASURE_PRODUCT.items():
        d = monthly[["customer_id", "month", m]].rename(columns={m: "value_sar"}).assign(measure=m)
        if prod:
            need = set(prod) if isinstance(prod, tuple) else {prod}
            d = d[d.customer_id.map(lambda c: bool(need & set(held.get(c, ()))))]
        rows.append(d)
    ops = monthly.assign(value_sar=(monthly.outflow_amount - monthly.own_transfer_out_other_banks).clip(lower=0))
    rows.append(ops[["customer_id", "month", "value_sar"]].assign(measure="operating_out"))
    p = pd.concat(rows, ignore_index=True)
    if coverage is not None and len(coverage):
        miss = coverage[coverage.status != "received"][["customer_id", "month"]].assign(_miss=True)
        p = p.merge(miss, on=["customer_id", "month"], how="left")
        p.loc[p._miss.fillna(False).astype(bool), "value_sar"] = np.nan
        p = p.drop(columns="_miss")
    return p.rename(columns={"month": "week_start"}).sort_values(["customer_id", "measure", "week_start"]).reset_index(drop=True)


def _robust_sd(x: np.ndarray, floor: float) -> float:
    x = x[np.isfinite(x)]
    if len(x) < 4:
        return np.nan
    return float(max(1.4826 * np.median(np.abs(x - np.median(x))), floor))


def _nanmedian_rows(w: np.ndarray, min_count: int) -> np.ndarray:
    """Row-wise median ignoring NaN; NaN where fewer than `min_count` values (w: rows x window)."""
    cnt = np.isfinite(w).sum(axis=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(w, axis=1)
    med[cnt < min_count] = np.nan
    return med


def _lagged_window(Y: np.ndarray, lags) -> np.ndarray:
    """Stack Y shifted by each lag: (S, T, len(lags)); positions before the series start are NaN."""
    S, T = Y.shape
    lags = list(lags)
    out = np.full((S, T, len(lags)), np.nan)
    for j, k in enumerate(lags):
        if k < T:
            out[:, k:, j] = Y[:, :T - k]
    return out


def predict_monthly(panel: pd.DataFrame, customers: pd.DataFrame, cfg: MonthlyConfig = MonthlyConfig()) -> dict[str, pd.DataFrame]:
    """Predictions for the three methods; columns match washeej.baselines.predict so the weekly detector,
    tools and UI can read them (`week_start` holds the month start; `history_weeks` holds months).

    Vectorised over a (series x month) matrix (Phase 3). tests/reference/monthly_reference.py keeps the
    original row-by-row version and tests prove both give the same predictions.
    The log offset c comes from the series' first `min_history_months` observed months only, so a later
    month never changes an earlier prediction (no future information; a chronological run gives the same
    result as a batch run). cfg.offset_from="full" reproduces the Stage 2 behaviour."""
    p = panel[panel.measure != "operating_out"]
    sector_of = customers.set_index("customer_id").sector
    keys = p[["customer_id", "measure"]].drop_duplicates().sort_values(["customer_id", "measure"]).reset_index(drop=True)
    months = pd.DatetimeIndex(sorted(p.week_start.unique()))
    idx = pd.MultiIndex.from_frame(keys)
    V = (p.pivot_table(index=["customer_id", "measure"], columns="week_start", values="value_sar", aggfunc="first", dropna=False)
         .reindex(idx).reindex(columns=months).to_numpy(dtype=float))
    present = (p.assign(_one=1).pivot_table(index=["customer_id", "measure"], columns="week_start", values="_one", aggfunc="first")
               .reindex(idx).reindex(columns=months).notna().to_numpy())
    S, T = V.shape
    if cfg.offset_from == "full":
        pos = np.where(V > 0, V, np.nan)
    else:
        order = np.cumsum(np.isfinite(V), axis=1)
        pos = np.where((V > 0) & (order <= cfg.min_history_months), V, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        medpos = np.nanmedian(pos, axis=1)
    c = np.where(np.isfinite(medpos), np.maximum(1.0, 0.05 * medpos), 1.0)
    Y = np.log(V + c[:, None])
    hist = np.concatenate([np.zeros((S, 1)), np.cumsum(np.isfinite(V), axis=1)[:, :-1]], axis=1).astype(int)
    L, G = cfg.level_months, cfg.gap_months
    lvl = _nanmedian_rows(_lagged_window(Y, range(G + 1, G + 1 + L)).reshape(S * T, L), cfg.min_obs).reshape(S, T)
    # sector same-month deviation, leave-one-out: the customer never sets its own baseline
    dev = Y - lvl
    sec = np.array([sector_of.get(cid) for cid in keys.customer_id], dtype=object)
    meas = keys.measure.to_numpy()
    sdev = np.full((S, T), np.nan)
    groups = pd.DataFrame({"s": sec, "m": meas}).groupby(["s", "m"]).indices
    for _, gi in groups.items():
        D = dev[gi]
        k = len(gi)
        for t in range(T):
            v = D[:, t]
            ok = np.isfinite(v)
            if ok.sum() < cfg.min_peers:
                continue
            for j in range(k):
                others = v[ok & (np.arange(k) != j)]
                if len(others) >= cfg.min_peers:
                    sdev[gi[j], t] = np.median(others)
    ysec = np.where(np.isfinite(sdev), lvl + sdev, lvl)
    # lag12: same month last year + growth of trailing 3 months vs the same 3 months a year earlier
    grow = (_nanmedian_rows(_lagged_window(Y, range(1, 4)).reshape(S * T, 3), 2)
            - _nanmedian_rows(_lagged_window(Y, range(13, 16)).reshape(S * T, 3), 2)).reshape(S, T)
    y12 = np.full((S, T), np.nan)
    if T > 12:
        y12[:, 12:] = Y[:, :T - 12]
    y12 = y12 + np.clip(grow, -0.7, 0.7)
    # fallback sigma: spread of the trailing window (pandas rolling(L, min_periods=min_obs) semantics)
    fbw = _lagged_window(Y, range(0, L))
    avail = np.minimum(np.arange(T) + 1, L)[None, :]
    nan_inside = np.isnan(fbw).sum(axis=2) > (L - avail)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(fbw, axis=2, keepdims=True)
        mad = np.nanmedian(np.abs(fbw - med), axis=2)
    fb = np.maximum(1.4826 * mad, cfg.sigma_floor)
    fb[np.broadcast_to(avail < cfg.min_obs, fb.shape) | nan_inside] = np.nan
    fbs = np.full((S, T), np.nan)
    sh = G + 1
    if T > sh:
        fbs[:, sh:] = fb[:, :T - sh]
    rows = pd.DataFrame({"customer_id": np.repeat(keys.customer_id.to_numpy(), T), "measure": np.repeat(meas, T),
                         "sector": np.repeat(sec, T), "week_start": np.tile(months, S)})
    young = hist < cfg.min_history_months
    out = {}
    for method, YH in ((SECONDARY_METHOD, lvl), (PRIMARY_METHOD, ysec), (LAG_METHOD, y12)):
        R = Y - YH
        sig = np.full((S, T), np.nan)
        for t in range(1, T):                       # expanding robust SD of PAST residuals only
            past = R[:, :t]
            cnt = np.isfinite(past).sum(axis=1)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                m = np.nanmedian(past, axis=1)
                md = np.nanmedian(np.abs(past - m[:, None]), axis=1)
            v = np.maximum(1.4826 * md, cfg.sigma_floor)
            v[cnt < 4] = np.nan
            sig[:, t] = v
        sig = np.where(np.isfinite(sig), sig, fbs)
        sig = np.maximum(np.where(np.isfinite(sig), sig, 0.15), cfg.sigma_floor)
        q = rows.copy()
        q["value_sar"] = V.ravel()
        q["y"] = Y.ravel()
        q["c"] = np.repeat(c, T)
        q["history_weeks"] = hist.ravel()
        q["yhat"] = np.where(young, np.nan, YH).ravel()
        q["sigma"] = sig.ravel()
        q["expected_sar"] = np.where(young, np.nan, np.exp(YH) - c[:, None]).ravel()
        q["lower_sar"] = np.where(young, np.nan, np.maximum(np.exp(YH - sig) - c[:, None], 0)).ravel()
        q["z"] = np.where(young, np.nan, (Y - YH) / sig).ravel()
        q["method"] = method
        q["event"] = 0
        out[method] = q[present.ravel()].reset_index(drop=True)
    return out


# ------------------------------------------------------------------------------------------ detection
def product_events(monthly: pd.DataFrame, products: pd.DataFrame, regular_months: int = 6) -> pd.DataFrame:
    """Monthly analogue of product dormancy: a product used every month for >= `regular_months` that
    shows no usage this month. PAYROLL: payroll_employees = 0; POS: active_pos_terminals = 0;
    WCF: loan_outstanding falls to 0 with no days past due (full early repayment)."""
    held = products.groupby("customer_id").product_code.agg(set).to_dict()
    rules = (("PAYROLL", "payroll_employees"), ("POS", "active_pos_terminals"), ("WCF", "loan_outstanding"))
    out = []
    for cid, m in monthly.sort_values("month").groupby("customer_id"):
        for prod, col in rules:
            if prod not in held.get(cid, set()):
                continue
            used = (m[col] > 0).to_numpy()
            run = 0
            for i, (month, u) in enumerate(zip(m.month, used)):
                if u:
                    run += 1
                    continue
                if run >= regular_months and not (prod == "WCF" and m.dpd_days.iloc[i] > 0):
                    out.append(dict(customer_id=cid, product_code=prod, week_start=month, months_used_before=run))
                    break
                run = 0
        # own-account transfers to other banks surging: >= 3x the usual monthly level AND >= 10% of usual money
        # in, two months running. Usual = median of months t-14..t-3 (needs 6). DESIGN CHOICE, not label-fitted.
        x, inflow = m.own_transfer_out_other_banks.to_numpy(), m.inflow_amount.to_numpy()
        prev = False
        for i in range(len(m)):
            lo, hi = max(0, i - 14), i - 2
            if hi - lo < 6:
                continue
            base, base_in = np.nanmedian(x[lo:hi]), np.nanmedian(inflow[lo:hi])
            hit = bool(x[i] >= 3 * max(base, 1.0) and x[i] >= 0.10 * base_in)
            if hit and prev:
                out.append(dict(customer_id=cid, product_code="OWN_ACCOUNTS", week_start=m.month.iloc[i], months_used_before=2,
                                kind="transfer_surge"))
                break
            prev = hit
    df = pd.DataFrame(out, columns=["customer_id", "product_code", "week_start", "months_used_before", "kind"])
    df["kind"] = df.kind.fillna("product_dormancy")
    return df


def interaction_events(events: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Interaction signals that open a WATCH case (never an alert on their own), as of each month end:
       EXIT_OR_OFFER       an interaction classified exit_signal or external_offer in the last 90 days
       SERVICE_COMPLAINTS  >= 3 service failures / complaints in the last 90 days
    Uses the classifier output (washeej.team.arabic), never the workbook's pre-filled sentiment.
    DESIGN CHOICE from the team scenario catalogue (S05, S06 lead with interactions). First month only."""
    cols = ["customer_id", "product_code", "week_start", "months_used_before", "kind"]
    out = []
    if events.empty:
        return pd.DataFrame(out, columns=cols)
    months = pd.DatetimeIndex(months)
    ends = (months + pd.offsets.MonthEnd(0)).to_numpy()
    lo = ends - np.timedelta64(90, "D")
    e = events.assign(event_date=pd.to_datetime(events.event_date))
    for code, intents, need in (("EXIT_OR_OFFER", ["exit_signal", "external_offer"], 1),
                                ("SERVICE_COMPLAINTS", ["service_failure", "complaint"], 3)):
        for cid, g in e[e.intent.isin(intents)].groupby("customer_id"):
            d = np.sort(g.event_date.to_numpy())
            n = np.searchsorted(d, ends, side="right") - np.searchsorted(d, lo, side="right")   # events in (end-90d, end]
            first = np.flatnonzero(n >= need)
            if len(first):
                out.append(dict(customer_id=cid, product_code=code, week_start=months[first[0]], months_used_before=1,
                                kind="interaction_signal"))
    return pd.DataFrame(out, columns=cols)


def service_events(monthly: pd.DataFrame, coverage: pd.DataFrame | None = None) -> pd.DataFrame:
    """Service-failure signal that opens a WATCH case (Phase 3): the 3-month average of failed transactions is
    at least 2.5x the customer's usual level (median of months t-14..t-3, >= 6 months) and at least 3 a month,
    two months running. DESIGN CHOICE from the approved data audit (S05 leads with failed transactions)."""
    cols = ["customer_id", "product_code", "week_start", "months_used_before", "kind"]
    out = []
    for cid, m in monthly.sort_values("month").groupby("customer_id"):
        x = m.failed_txn_count.to_numpy(dtype=float)
        r3 = pd.Series(x).rolling(3, min_periods=3).mean().to_numpy()
        prev = False
        for i in range(len(x)):
            lo, hi = max(0, i - 14), i - 2
            if hi - lo < 6:
                continue
            usual = np.nanmedian(x[lo:hi])
            hit = bool(np.isfinite(r3[i]) and r3[i] >= max(3.0, 2.5 * max(usual, 0.5)))
            if hit and prev:
                out.append(dict(customer_id=cid, product_code="FAILED_TXN", week_start=m.month.iloc[i], months_used_before=2,
                                kind="service_signal"))
                break
            prev = hit
    return pd.DataFrame(out, columns=cols)


WATCH_KINDS = ("interaction_signal", "service_signal")   # can open a watch, never an alert on their own


def _month_end(ts) -> pd.Timestamp:
    return pd.Timestamp(ts) + pd.offsets.MonthEnd(0)


def detect_monthly(preds: dict[str, pd.DataFrame], events: pd.DataFrame, cfg: DetectConfig = MONTHLY_DETECT,
                   specific: dict | None = None) -> list[Alert]:
    """Two-tier monthly detection, same rule as washeej.detect.detect_tiered:
       alert = both baselines fire in the same month, or a regularly used product stopped
       watch = only one baseline fires. Suppression per (customer, tier) for cfg.suppress_weeks MONTHS.
       Candidate B (off unless `specific` is given): inside that window a candidate month is still allowed when a high-specificity
       sign (washeej.team.review) is true in it and was not true in the month of the last alert for the same customer and tier. The extra alert does not
       restart the suppression clock, so B only ever adds alerts.
       `specific` maps customer -> set of data months in which a sign is true."""
    from dataclasses import replace
    scfg = replace(cfg, material=SUPPORT_MATERIAL)

    def table(pred):
        core, sup = pred[pred.measure.isin(CORE_MEASURES)], pred[pred.measure.isin(SUPPORT_MEASURES)]
        t = pd.concat([breach_table(core, cfg), breach_table(sup, scfg)], ignore_index=True)
        t["core"] = t.measure.isin(CORE_MEASURES)
        return t
    bp, bs = table(preds[PRIMARY_METHOD]), table(preds[SECONDARY_METHOD])
    fp = bp[bp.fire].groupby(["customer_id", "week_start"]).agg(p=("core", "size"), pc=("core", "sum"))
    fs = bs[bs.fire].groupby(["customer_id", "week_start"]).agg(s=("core", "size"), sc=("core", "sum"))
    ev = pd.concat([fp, fs], axis=1).fillna(0).reset_index()
    if len(events):
        k = events.assign(strong=~events.kind.isin(WATCH_KINDS))
        d = k.groupby(["customer_id", "week_start"]).agg(d=("strong", "sum"), di=("strong", lambda x: int((~x).sum()))).reset_index()
        ev = ev.merge(d, on=["customer_id", "week_start"], how="outer").fillna(0)
    else:
        ev = ev.assign(d=0, di=0)
    ev = ev.sort_values(["week_start", "customer_id"])
    alerts, last = [], {}
    for _, r in ev.iterrows():
        cid, mo = r.customer_id, pd.Timestamp(r.week_start)
        tier = "alert" if ((r.pc > 0 and r.sc > 0) or r.d > 0) else "watch"   # both baselines on a CORE measure, or a product stop
        key = (cid, tier)
        reassess = False
        if key in last and mo < last[key] + pd.DateOffset(months=cfg.suppress_weeks):
            sm = specific.get(cid, ()) if specific else ()
            if not (mo in sm and last[key] not in sm):
                continue
            reassess = True                                   # allowed by candidate B; it does not restart the suppression clock,
        if not reassess:                                      # so B can only add alerts, never remove one that was raised before
            last[key] = mo
        bt = bp if (r.p > 0 or r.s == 0) else bs
        evs = events
        if r.d == 0 and r.p == 0 and r.s == 0:            # interaction-only case: cite the interaction signal
            evs = events[events.kind.isin(WATCH_KINDS)]
        elif r.d > 0:
            evs = events[~events.kind.isin(WATCH_KINDS)]
        name = f"persistent_breach_monthly_v1[{PRIMARY_METHOD if bt is bp else SECONDARY_METHOD}]"
        a = _make_alert(len(alerts) + 1, cid, mo, bt, evs, cfg, name)
        a.tier = tier
        a.corroborated_by = [n for n, f in zip((f"persistent_breach_monthly_v1[{PRIMARY_METHOD}]",
                                                f"persistent_breach_monthly_v1[{SECONDARY_METHOD}]", "product_stop_monthly_v1",
                                                "interaction_signal_v1"), (r.p, r.s, r.d, r.di)) if f > 0]
        alerts.append(a)
    return alerts


def _make_alert(n, cid, mo, bt, events, cfg, name) -> Alert:
    cur = bt[(bt.customer_id == cid) & (bt.week_start == mo)]
    start = (mo - pd.DateOffset(months=cfg.window - 1))
    end = _month_end(mo)
    measures = []
    for _, r in cur.iterrows():
        if not (np.isfinite(r.act_w) and np.isfinite(r.exp_w)):
            continue
        measures.append(MeasureChange(measure=r.measure, actual_sar=round(float(r.act_w), 2), expected_sar=round(float(r.exp_w), 2),
                                      lower_band_sar=round(float(r.low_w), 2),
                                      change_pct=round(float(r.change_w) * 100, 1) if np.isfinite(r.change_w) else 0.0,
                                      weeks_below_band=int(r.n_breach), weeks_in_window=cfg.window))
    firing = cur[cur.fire]
    dorm = events[(events.customer_id == cid) & (events.week_start == mo)] if len(events) else pd.DataFrame()
    if len(firing):
        pref = firing.set_index("measure")
        core = pref[pref.core] if pref.core.any() else pref
        trig = "inflow_amount" if "inflow_amount" in core.index else core.z_mean.idxmin()
        score, det = float(-pref.loc[trig, "z_mean"]), name
    else:
        trig = f"{dorm.kind.iloc[0]}:{dorm.product_code.iloc[0]}"
        score = float(dorm.months_used_before.iloc[0])
        det = {"interaction_signal": "interaction_signal_v1", "service_signal": "service_signal_v1"}.get(dorm.kind.iloc[0], "product_stop_monthly_v1")
    # SAR priority basis: shortfall in money in over the window; if money in is not short, the shortfall
    # in the flagged SAR measure (synthetic, for ordering only; not revenue and not an ROI figure)
    rar = None
    for meas in ("inflow_amount", trig):
        row = cur[cur.measure == meas]
        if len(row) and np.isfinite(row.exp_w.iloc[0]) and meas not in ("digital_logins",):
            v = float(max(row.exp_w.iloc[0] - row.act_w.iloc[0], 0))
            if v > 0 or rar is None:
                rar = v
            if v > 0:
                break
    hist = int(cur.history_weeks.max()) if len(cur) else 0
    return Alert(alert_id=f"ALM-{n:05d}", customer_id=cid, as_of=end.date(), window=Window(start=start.date(), end=end.date()),
                 detector=det, measures=measures, trigger_measure=trig, anomaly_score=round(score, 3), history_weeks=hist,
                 calendar_overlap=events_in_window(start, end), revenue_at_risk_sar=None if rar is None else round(rar, 2))

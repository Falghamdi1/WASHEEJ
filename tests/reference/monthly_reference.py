"""Reference (pre-Phase-3) implementations of the monthly baselines and interaction trigger, kept ONLY
so tests can prove the vectorised versions in washeej/team/monthly.py give identical results."""
import numpy as np
import pandas as pd

from washeej.team.monthly import LAG_METHOD, PRIMARY_METHOD, SECONDARY_METHOD, MonthlyConfig

def _robust_sd(x: np.ndarray, floor: float) -> float:
    x = x[np.isfinite(x)]
    if len(x) < 4:
        return np.nan
    return float(max(1.4826 * np.median(np.abs(x - np.median(x))), floor))


def predict_monthly(panel: pd.DataFrame, customers: pd.DataFrame, cfg: MonthlyConfig = MonthlyConfig()) -> dict[str, pd.DataFrame]:
    """Predictions for the three methods; columns match washeej.baselines.predict so the weekly
    detector, tools and UI can read them (`week_start` holds the month start; `history_weeks` holds months)."""
    p = panel[panel.measure != "operating_out"].copy()
    p["sector"] = p.customer_id.map(customers.set_index("customer_id").sector)
    c = p.groupby(["customer_id", "measure"]).value_sar.transform(lambda s: max(1.0, 0.05 * float(s[s > 0].median())) if (s > 0).any() else 1.0)
    p["c"] = c
    p["y"] = np.log(p.value_sar + p.c)
    g = p.groupby(["customer_id", "measure"], sort=False)
    p["k"] = g.cumcount()
    p["history_weeks"] = g.value_sar.transform(lambda s: s.notna().cumsum().shift(1).fillna(0)).astype(int)
    L, G = cfg.level_months, cfg.gap_months
    lag = lambda s, k: s.shift(k)
    lvl = []
    for (_, _), s in g.y:
        win = pd.concat([lag(s, G + 1 + i) for i in range(L)], axis=1)
        med = win.median(axis=1, skipna=True)
        med[win.notna().sum(axis=1) < cfg.min_obs] = np.nan
        lvl.append(med)
    p["yhat_level"] = pd.concat(lvl)
    # sector same-month deviation, customer excluded
    p["dev"] = p.y - p.yhat_level
    def loo_median(d: pd.Series) -> pd.Series:      # leave-one-out: the customer never sets its own baseline
        v = d.to_numpy()
        ok = np.isfinite(v)
        out = np.full(len(v), np.nan)
        for i in range(len(v)):
            others = v[ok & (np.arange(len(v)) != i)]
            if len(others) >= cfg.min_peers:
                out[i] = np.median(others)
        return pd.Series(out, index=d.index)
    p["sector_dev"] = p.groupby(["sector", "measure", "week_start"]).dev.transform(loo_median)
    p["yhat_sector"] = p.yhat_level + p.sector_dev.fillna(0.0)
    p.loc[p.sector_dev.isna(), "yhat_sector"] = p.yhat_level      # no peers: fall back to level (flagged below)
    # lag12: same month last year + growth of trailing 3 months vs the same 3 months a year earlier
    l12 = []
    for _, s in g.y:
        grow = s.shift(1).rolling(3, min_periods=2).median() - s.shift(13).rolling(3, min_periods=2).median()
        l12.append(s.shift(12) + grow.clip(-0.7, 0.7))
    p["yhat_lag12"] = pd.concat(l12)
    out = {}
    for method, col in ((SECONDARY_METHOD, "yhat_level"), (PRIMARY_METHOD, "yhat_sector"), (LAG_METHOD, "yhat_lag12")):
        q = p[["customer_id", "measure", "sector", "week_start", "value_sar", "y", "c", "history_weeks", col]].rename(columns={col: "yhat"})
        q["resid"] = q.y - q.yhat
        sig = []
        for _, s in q.groupby(["customer_id", "measure"], sort=False).resid:
            arr = s.to_numpy()
            sig.append(pd.Series([_robust_sd(arr[:i], cfg.sigma_floor) for i in range(len(arr))], index=s.index))
        q["sigma"] = pd.concat(sig)
        # too few past residuals: use the spread of the baseline window itself
        fb = q.groupby(["customer_id", "measure"]).y.transform(
            lambda s: s.rolling(cfg.level_months, min_periods=cfg.min_obs).apply(lambda w: _robust_sd(w - np.median(w), cfg.sigma_floor), raw=True).shift(cfg.gap_months + 1))
        q["sigma"] = q.sigma.fillna(fb).fillna(0.15).clip(lower=cfg.sigma_floor)
        q["expected_sar"] = np.exp(q.yhat) - q.c
        q["lower_sar"] = np.maximum(np.exp(q.yhat - q.sigma) - q.c, 0)
        q["z"] = (q.y - q.yhat) / q.sigma
        q.loc[q.history_weeks < cfg.min_history_months, ["yhat", "expected_sar", "lower_sar", "z"]] = np.nan
        q["method"] = method
        q["event"] = 0
        out[method] = q.drop(columns=["resid"]).reset_index(drop=True)
    return out


def interaction_events(events: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Interaction signals that open a WATCH case (never an alert on their own), as of each month end:
       EXIT_OR_OFFER       an interaction classified exit_signal or external_offer in the last 90 days
       SERVICE_COMPLAINTS  >= 3 service failures / complaints in the last 90 days
    Uses the classifier output (washeej.team.arabic), never the workbook's pre-filled sentiment.
    DESIGN CHOICE from the team scenario catalogue (S05, S06 lead with interactions)."""
    out = []
    e = events.assign(event_date=pd.to_datetime(events.event_date))
    for cid, g in e.groupby("customer_id"):
        done = set()
        for mo in months:
            end = mo + pd.offsets.MonthEnd(0)
            w = g[(g.event_date <= end) & (g.event_date > end - pd.Timedelta(days=90))]
            for code, hit in (("EXIT_OR_OFFER", w.intent.isin(["exit_signal", "external_offer"]).any()),
                              ("SERVICE_COMPLAINTS", w.intent.isin(["service_failure", "complaint"]).sum() >= 3)):
                if hit and code not in done:
                    done.add(code)
                    out.append(dict(customer_id=cid, product_code=code, week_start=mo, months_used_before=1, kind="interaction_signal"))
    return pd.DataFrame(out, columns=["customer_id", "product_code", "week_start", "months_used_before", "kind"])



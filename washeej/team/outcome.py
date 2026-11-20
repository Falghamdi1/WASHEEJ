"""Monthly outcome tracking after an RM action (MEASURE). SYNTHETIC DATA.

Monthly counterpart of washeej.workflow.outcome_after: compares the months after the action with the
level the customer had BEFORE the alert (months t-8..t-3 of the alert month, the same months the level
baseline uses). It describes what happened after the action; it does not show the action caused it.
No outcome is ever written for a month that has not happened yet.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from washeej.schemas import Alert
from washeej.team.tools import _trigger
from washeej.workflow import Outcome


def outcome_after_monthly(ctx, alert: Alert, action_date: date | None = None, months: int = 3, min_months: int = 2,
                          measure: str | None = None) -> Outcome:
    meas = measure or _trigger(alert)
    m = ctx.monthly[ctx.monthly.customer_id == alert.customer_id].copy()
    m["card_sales"] = m.pos_volume + m.ecom_volume
    col = meas if meas in m else "inflow_amount"
    if ctx.coverage is not None:
        bad = set(ctx.coverage[(ctx.coverage.customer_id == alert.customer_id) & (ctx.coverage.status != "received")].month)
        m = m[~m.month.isin(bad)]
    end = pd.Timestamp(alert.as_of).to_period("M").to_timestamp()
    act = pd.Timestamp(action_date or alert.as_of).to_period("M").to_timestamp()
    base = m[(m.month >= end - pd.DateOffset(months=8)) & (m.month <= end - pd.DateOffset(months=3))][col].mean()
    win = m[(m.month > end - pd.DateOffset(months=3)) & (m.month <= end)][col].mean()
    post = m[(m.month > act) & (m.month <= act + pd.DateOffset(months=months))][col]
    ch = lambda x: None if pd.isna(x) or not base else round(float((x / base - 1) * 100), 1)
    pre_c, post_c = ch(win), ch(post.mean() if len(post) else float("nan"))
    if len(post) < min_months or post_c is None:
        status = "insufficient_follow_up"
    elif post_c >= -10:
        status = "recovered"
    elif pre_c is not None and post_c >= pre_c * (2 / 3):
        status = "stabilised"
    else:
        status = "continued_decline"
    return Outcome(alert_id=alert.alert_id, customer_id=alert.customer_id, action_date=act.date(),
                   follow_up_weeks_available=int(len(post)), pre_change_pct=pre_c, post_change_pct=post_c, status=status,
                   note=f"Observed {col} in the {months} months after the action against the pre-alert level "
                        "(follow_up_weeks_available counts MONTHS for monthly data). Not evidence that the action caused it.")

"""Program Phase 8b: two defects seen during the audit, checked with every source present. SYNTHETIC DATA ONLY.

  python -m eval.p8b_checks

1. A tool that fails on a trigger measure. 2. Months the coverage table already marks as not received: does a stated
percentage still count them as zero? Public data only; nothing is changed.
"""
from __future__ import annotations

import json
import sys
from collections import Counter

import pandas as pd

from eval import p8_agent as P
from washeej import config
from washeej.context import PRIMARY
from washeej.diagnose import diagnose
from washeej.team.context import TeamContext
from washeej.team.tools import _months, _trigger
from washeej.tools import run_all

DATASETS = ("team_v1", "team_v41_central_dev1")        # the demo dataset and the audit's dataset


def check(name: str) -> dict:
    ctx = TeamContext.load(name)
    preds = ctx.preds[PRIMARY]
    failed, by_trigger = Counter(), Counter(_trigger(a) for a in ctx.alerts)
    gap_alerts, stated, verdicts, examples = 0, 0, Counter(), []
    for a in ctx.alerts:
        meas = _trigger(a)
        end, w, *_ = _months(a)
        gaps = ctx.coverage[(ctx.coverage.customer_id == a.customer_id) & ctx.coverage.month.isin(w)
                            & (ctx.coverage.status != "received")] if ctx.coverage is not None else []
        if meas != "card_sales" and not len(gaps):
            continue
        items = run_all(ctx, a)
        failed.update(f"{e.tool}: {e.values['error']} on a {meas} alert" for e in items if "error" in e.values)
        if not len(gaps):
            continue
        gap_alerts += 1
        verdicts[diagnose(a, items).verdict.value] += 1
        s = preds[(preds.customer_id == a.customer_id) & (preds.measure == meas) & preds.week_start.isin(w)].dropna(subset=["expected_sar"])
        got = s.dropna(subset=["value_sar"])
        said = [e for e in items if e.tool == "baseline_calendar_check" and e.available and "change_vs_sector_adjusted_pct" in e.values]
        if said and len(got) < len(s):
            stated += 1
            received = (got.value_sar.sum() / got.expected_sar.sum() - 1) * 100 if got.expected_sar.sum() > 0 else None
            if len(examples) < 5:
                examples.append(dict(alert=a.alert_id, stated_pct=said[0].values["change_vs_sector_adjusted_pct"],
                                     received_months_only_pct=None if received is None else round(float(received), 1),
                                     months_missing=int(len(gaps)), text=said[0].text))
    return dict(alerts=len(ctx.alerts), card_sales_alerts=by_trigger["card_sales"], tool_failures=dict(failed),
                alerts_with_a_flagged_month_in_window=gap_alerts, their_verdicts=dict(verdicts),
                stating_a_percentage_that_counts_the_missing_month_as_zero=stated, examples=examples)


def main() -> None:
    res = dict(label=config.SYNTHETIC_LABEL, **{n: check(n) for n in DATASETS})
    (P.OUT / "p8b_checks.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

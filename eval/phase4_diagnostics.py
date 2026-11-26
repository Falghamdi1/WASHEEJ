"""Why does the original engine warn so many healthy customers on generator-v3 development data? SYNTHETIC DATA ONLY.

  python -m eval.phase4_diagnostics

1. How often STABLE or healthy customers show a liquidity-like pattern, in v3 and in the older generator's data.
2. Which signal families are behind the original engine's warnings on healthy v3 customers (central dev1, first 250).
Development data only.
"""
from __future__ import annotations

import collections
import json
import sys

import pandas as pd

from eval import benchmark as B
from eval import early_eval as E
from washeej import config

SETS = (("team_v4_central_dev1", True), ("team_v41_central_dev1", True), ("team_v2x_dev1", False), ("team_v2s_dev1", False))


def liquidity_patterns(name: str, v3: bool) -> dict:
    d = config.SYNTH / name
    m = pd.read_parquet(d / "public" / "monthly.parquet").sort_values(["customer_id", "month"])
    if v3:
        t = pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet")
        keep = set(t[t.role == "healthy"].customer_id)
    else:
        t = pd.read_parquet(d / "hidden" / "truth_hidden.parquet")
        keep = set(t[t.scenario_id == "S11"].customer_id)                  # the older data's stable customers
    m = m[m.customer_id.isin(keep)]
    g = m.groupby("customer_id")

    def base(col):
        return g[col].transform(lambda s: s.shift(3).rolling(6, min_periods=6).median())

    def two(x):
        return x & x.groupby(m.customer_id).shift(1, fill_value=False)

    own, usual_in = m.own_transfer_out_other_banks, base("inflow_amount")
    surge = (own >= 3 * base("own_transfer_out_other_banks").clip(lower=1)) & (own >= 0.10 * usual_in) & usual_in.notna()
    bb = base("avg_balance")
    low = (m.avg_balance <= 0.75 * bb) & bb.notna()
    n = m.customer_id.nunique()
    share = lambda x: round(m[x].customer_id.nunique() / n, 3)
    return dict(dataset=name, customers=int(n), months=int(g.size().median()), own_transfer_surge_ever=share(surge),
                own_transfer_surge_two_months=share(two(surge)), balance_down_25pct_two_months=share(two(low)),
                money_in_months_15pct_below_own_level=round(float((m.inflow_amount < 0.85 * usual_in)[usual_in.notna()].mean()), 3))


def healthy_warning_families(name: str = "team_v4_central_dev1", limit: int = 250) -> dict:
    from washeej.diagnose import diagnose
    from washeej.gate import apply_gate
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(name)
    role = E._public(name)[0].set_index("customer_id").role
    fams, trig, n = collections.Counter(), collections.Counter(), 0
    for a in ctx.alerts:
        if role.get(a.customer_id) != "healthy":
            continue
        dx = diagnose(a, run_all(ctx, a))
        s = assess(a, dx, apply_gate(template_report(a, dx), dx, a).final_report)
        if s.concern not in B.WARN:
            continue
        n += 1
        fams.update(s.families)
        trig[a.trigger_measure.split(":")[0]] += 1
        if n >= limit:
            break
    return dict(dataset=name, healthy_warnings_sampled=n, share_with_family={k: round(v / n, 2) for k, v in fams.most_common()},
                triggers=dict(trig.most_common(6)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    res = dict(label=config.SYNTHETIC_LABEL, liquidity_patterns=[liquidity_patterns(n, v) for n, v in SETS],
               healthy_warnings_v30=healthy_warning_families("team_v4_central_dev1"),
               healthy_warnings_v31=healthy_warning_families("team_v41_central_dev1"))
    out = config.RESULTS / "data_intelligence"
    out.mkdir(parents=True, exist_ok=True)
    (out / "phase4_diagnostics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))

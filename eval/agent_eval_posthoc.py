"""POST-HOC reading beside the pre-registered agent evaluation: was the benign pattern even there when the case was raised?
SYNTHETIC DATA ONLY. Hidden generator timing is re-derived for evaluation only.

  python -m eval.agent_eval_posthoc

A benign pattern (all but T_season) starts on a drawn day t0; the first alert of a customer often comes before it. This
checks that, and reads the first alert from t0's month to 5 months later. Nothing here replaces section 6.
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from eval import agent_eval_v3 as A
from eval import early_eval as E
from washeej import config
from washeej.sim import team_generator_v3 as G

AFTER_MONTHS = 5


def pattern_starts(names=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """customer -> month of t0 (the generator's own stream), and the public not-received months."""
    starts, gaps = [], []
    for name in names or A.NAMES:
        d = config.SYNTH / name
        cfg = json.loads((d / "meta" / "v3_config.json").read_text(encoding="utf-8"))
        cal = G._Cal(cfg["start"], cfg["months"])
        base_id = (cfg["seed"] % 90) * 1000 + 1000
        for cid in pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet").customer_id:
            t0 = int(G._rng(cfg["seed"], int(cid[3:]) - base_id - 1, 10).integers(cal.first[12], cal.first[cal.T - 8]))
            starts.append((f"{name}:{cid}", cal.months[cal.mi[t0]]))
        cov = pd.read_parquet(d / "public" / "data_coverage.parquet")
        gaps.append(E.prefix(cov[cov.status != "received"][["customer_id", "month"]], name))
    return pd.DataFrame(starts, columns=["customer_id", "t0_month"]), pd.concat(gaps, ignore_index=True)


def main() -> None:
    cases = pd.read_parquet(A.OUT / "agent_cases_val.parquet")
    scored = pd.read_parquet(A.OUT / "agent_scored_val.parquet")
    truth = A.load_truth()
    starts, gaps = pattern_starts()
    feed = truth[(truth.role == "healthy") & (truth.scenario_secondary == "T_feed")].customer_id
    first_gap = gaps.groupby("customer_id").month.min()
    t0 = starts.set_index("customer_id").t0_month
    check = [c for c in feed if first_gap.get(c) != t0[c]]
    assert len(feed) and not check, f"t0 does not match the first missing month for {len(check)} feed-gap customers"
    missing = {c: set(g.month) for c, g in gaps.groupby("customer_id")}
    window = lambda r: {r.month - pd.DateOffset(months=i) for i in range(3)}
    gap_in_window = lambda r: bool(window(r) & missing.get(r.customer_id, set()))

    h = scored[scored.role == "healthy"].merge(starts, on="customer_id")
    patterned = h[(h.scenario_id.str.startswith("T_") & (h.scenario_id != "T_season")) | (h.scenario_secondary.isin(["T_feed", "T_restructure", "T_treasury", "T_service"]))]
    before = {k: [int((g.month < g.t0_month).sum()), int(len(g))] for k, g in h[h.scenario_id.str.startswith("T_") & (h.scenario_id != "T_season")].groupby("scenario_id")}
    fg = h[h.scenario_secondary == "T_feed"]
    in_win = [gap_in_window(r) for r in fg.itertuples()]

    # post-hoc unit: the first alert from t0's month to AFTER_MONTHS later
    j = cases.merge(truth, on="customer_id").merge(starts, on="customer_id").sort_values(["customer_id", "month", "tier", "alert_id"])
    rel = (j.month.dt.year - j.t0_month.dt.year) * 12 + j.month.dt.month - j.t0_month.dt.month
    j = j[(j.role == "healthy") & rel.between(0, AFTER_MONTHS)]

    def read(g):
        m = pd.DataFrame([A.mark(r) for r in g.itertuples()], index=g.index)
        return dict(cases=int(len(g)), deterioration=int((g.verdict == "deterioration").sum()), inconclusive=int((g.verdict == "inconclusive").sum()),
                    expected_leads=None if m.expected_is_primary.dropna().empty else [int(m.expected_is_primary.sum()), int(m.expected_is_primary.count())],
                    reaches_rm=int(g.concern.isin(A.RM).sum()))

    after = {k: read(g.groupby("customer_id").head(1)) for k, g in j[j.scenario_id.str.startswith("T_") & (j.scenario_id != "T_season")].groupby("scenario_id")}
    # feed gap: the first alert whose own 3-month window contains a month that was not received
    fc = cases[cases.customer_id.isin(set(feed))].sort_values(["customer_id", "month", "tier", "alert_id"])
    fc = fc[[gap_in_window(r) for r in fc.itertuples()]].groupby("customer_id").head(1)
    gap_cases = dict(feed_gap_customers=int(len(feed)), with_an_alert_over_the_gap=int(len(fc)), verdicts=fc.verdict.value_counts().to_dict(),
                     incomplete_data_leads=int((fc.primary == "incomplete_data").sum()), reaches_rm=int(fc.concern.isin(A.RM).sum()))

    d = scored[scored.role == "distress"]
    r_ = (d.month.dt.year - d.onset_at.dt.year) * 12 + d.month.dt.month - d.onset_at.dt.month
    distress = {k: dict(cases=int(m.sum()), verdicts=d[m].verdict.value_counts().to_dict(), financial_distress_leads=int((d[m].primary == A.DIST).sum()))
                for k, m in (("before the onset month", r_ < 0), ("onset month or later", r_ >= 0))}

    res = dict(label=config.SYNTHETIC_LABEL, t0_check=f"t0 month equals the first missing month for all {len(feed)} feed-gap customers",
               first_case_before_pattern_start=before, all_patterns_before=[int((patterned.month < patterned.t0_month).sum()), int(len(patterned))],
               feed_gap_first_cases_with_gap_in_window=[int(sum(in_win)), int(len(fg))], after_start=after, feed_gap_over_the_gap=gap_cases,
               distress=distress)
    (A.OUT / "agent_eval_posthoc.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

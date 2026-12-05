"""Phase 4 step 4.5: the investigation of a case, on generator-v3.1 central VALIDATION data. SYNTHETIC DATA ONLY.

  python -m eval.agent_eval_v3 cases      # product code on public data only; writes the case table
  python -m eval.agent_eval_v3 score      # hidden truth joined here, after the fact
  python -m eval.agent_eval_v3 local      # secondary: tool selection by the local model on a small seeded sample

Pre-registration: deliverables/data_intelligence/12_Agent_Evaluation.md. Nothing is fitted or tuned; nothing under washeej/
is changed. The sealed-test sets and other regimes cannot be named.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from eval import benchmark as B
from eval import early_eval as E
from washeej import config

NAMES = tuple(f"team_v41_central_val{i}" for i in (1, 2, 3))
OUT = config.RESULTS / "data_intelligence"
RM = ("monitor", "early_warning", "high_priority")
SEED = 20261127
SINGLE = {"P04", "P05", "P06"}
DECLINE = {f"P{i:02d}" for i in range(1, 13)}
MOVE, OPS, DIST = "migration_to_other_provider", "operational_problem", "financial_distress"

# scenario -> (verdicts counted right, verdicts counted wrong, expected named explanations); section 2 of the pre-registration
EXPECT = {p: ({"deterioration"}, {"contraction", "seasonal"}, {MOVE}) for p in DECLINE}
EXPECT["P07"] = ({"deterioration"}, {"contraction", "seasonal"}, {MOVE, OPS})
EXPECT["P12"] = ({"deterioration", "contraction"}, {"seasonal"}, {MOVE, DIST})
EXPECT |= {
    "P13": ({"contraction"}, {"deterioration", "seasonal"}, {DIST}),
    "R14": ({"contraction", "seasonal"}, {"deterioration"}, set()),
    "A_split": (set(), set(), set()),
    "T_season": ({"seasonal"}, {"deterioration"}, {"seasonal"}),
    "T_contraction": ({"contraction"}, {"deterioration"}, {"business_contraction"}),
    "T_channel": ({"seasonal"}, {"deterioration"}, {"channel_migration"}),
    "T_service": (set(), {"deterioration"}, {OPS}),
    "T_shock": (set(), {"deterioration"}, {"temporary_disruption"}),
    "T_feed": ({"inconclusive"}, {"deterioration"}, {"incomplete_data"}),
}
for _s in ("H00", "T_churn", "T_treasury", "T_restructure", "T_renewal", "T_price", "T_mgmt"):
    EXPECT[_s] = ({"seasonal"}, {"deterioration"}, set())

NEED = {"P01": ["inflow_outflow_compare"], "P02": ["inflow_outflow_compare"], "T_churn": ["inflow_outflow_compare"],
        "P03": ["transfer_destination_check"], "T_treasury": ["transfer_destination_check"],
        **{s: ["product_usage_check"] for s in ("P04", "P05", "P06", "T_restructure", "T_renewal", "T_channel", "A_split")},
        "P07": ["service_quality_check", "product_usage_check"], "P08": ["inflow_outflow_compare", "interactions_check"],
        "P09": ["engagement_check"], "P10": ["transfer_destination_check", "product_usage_check"], "P11": ["inflow_outflow_compare"],
        "P12": ["distress_check", "transfer_destination_check"], "P13": ["distress_check", "inflow_outflow_compare"],
        "T_contraction": ["distress_check", "inflow_outflow_compare"], "T_service": ["service_quality_check"],
        "T_price": ["interactions_check"], "T_mgmt": ["interactions_check"], "T_season": ["baseline_calendar_check"],
        "T_shock": ["persistence_check"]}


# ===================================================================================== cases (public data only)
def case_rows(name: str) -> pd.DataFrame:
    assert name in NAMES
    return rows_for(name)


def rows_for(name: str) -> pd.DataFrame:
    """The case table of any dataset (Phase 8 uses it on development data). Public data only."""
    from washeej.diagnose import STANDARD_UNKNOWNS, diagnose
    from washeej.gate import apply_gate
    from washeej.playbook import actions_for
    from washeej.report import template_report
    from washeej.team.concern import assess
    from washeej.team.context import TeamContext
    from washeej.tools import run_all
    ctx = TeamContext.load(name)
    standard = set(STANDARD_UNKNOWNS) | {"Recent financial statements or management accounts"}
    rows = []
    for a in ctx.alerts:
        ev = run_all(ctx, a)
        dx = diagnose(a, ev)
        g = apply_gate(template_report(a, dx), dx, a)
        s = assess(a, dx, g.final_report)
        ex = sorted(s.explanations, key=lambda e: (-e.score, -e.support))
        rows.append(dict(
            customer_id=a.customer_id, alert_id=a.alert_id, month=pd.Timestamp(a.as_of).to_period("M").to_timestamp(), tier=a.tier,
            verdict=dx.verdict.value, concern=s.concern, primary=s.primary_explanation, breadth=s.breadth, scope=dx.scope,
            explanations=json.dumps({e.name: [i + 1, e.status, e.score] for i, e in enumerate(ex)}),
            gate_passed=g.passed, action_in_playbook=g.final_report.recommended_action_id in actions_for(g.final_report.verdict),
            forbidden=sum("forbidden claim" in f for f in g.failures + s.question_failures),
            questions_checked=s.questions_checked,
            has_for=s.questions["evidence_for"] != "None.", has_against=s.questions["evidence_against"] != "None recorded.",
            case_specific_missing=sum(m not in standard for m in dx.missing_evidence),
            tools_with_evidence=len({e.tool for e in ev})))
    return pd.DataFrame(rows)


def same_as_engine(name: str, mine: pd.DataFrame) -> bool:
    """The case table must be the engine's own output, alert for alert."""
    cols = ["customer_id", "month", "tier", "verdict", "concern", "primary", "breadth"]
    key = ["customer_id", "month", "tier", "verdict", "concern", "primary"]
    a = mine[cols].sort_values(key).reset_index(drop=True)
    b = E.load_scored(name)["cases"][cols].sort_values(key).reset_index(drop=True)
    return a.shape == b.shape and bool((a.astype(str) == b.astype(str)).all().all())


def main_cases() -> None:
    with ProcessPoolExecutor(max_workers=3) as ex:
        parts = dict(zip(NAMES, ex.map(case_rows, NAMES)))
    for n, p in parts.items():
        print(n, "alerts", len(p), "identical to the engine's cases:", same_as_engine(n, p), flush=True)
        assert same_as_engine(n, p)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat([E.prefix(p, n) for n, p in parts.items()], ignore_index=True).to_parquet(OUT / "agent_cases_val.parquet")


# ===================================================================================== score (truth joined here)
def one_case_per_customer(cases: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Decliners and distress: the first alert from onset-9 to onset+2 months. Others: the first alert."""
    j = cases.merge(truth, on="customer_id", how="inner").sort_values(["customer_id", "month", "tier", "alert_id"])
    on = j.onset_at
    rel = (j.month.dt.year - on.dt.year) * 12 + j.month.dt.month - on.dt.month
    windowed = j.role.isin(["decline", "distress"])
    return j[~windowed | rel.between(-9, 2)].groupby("customer_id", sort=False).head(1).reset_index(drop=True)


def expected(scenario: str, secondary: str) -> tuple[set, set, set]:
    """A second pattern widens what is acceptable (it never narrows it); a feed gap in either place counts."""
    right, wrong, ex = (set(x) for x in EXPECT[scenario])
    if secondary and scenario not in DECLINE and scenario not in ("P13", "R14", "A_split") and secondary in EXPECT:
        r2, _, e2 = EXPECT[secondary]
        right, ex = right | r2, ex | e2
    return right, wrong - right, ex


def mark(r) -> dict:
    right, wrong, ex = expected(r.scenario_id, r.scenario_secondary if r.role == "healthy" else "")
    table = json.loads(r.explanations)
    ranks = {e: table[e] for e in ex if e in table}
    best = min(ranks.values(), key=lambda v: v[0]) if ranks else None
    outcome = ("not scored" if not (right or wrong) else "right" if r.verdict in right else
               "abstained" if r.verdict == "inconclusive" else "wrong" if r.verdict in wrong else "other")
    scope_ok = None
    if r.role == "decline" and r.verdict == "deterioration":
        scope_ok = (r.scope == "single_product") if r.scenario_id in SINGLE else r.scope in ("multi_product", "relationship_wide")
    return dict(outcome=outcome, expected_rank=None if best is None else best[0],
                expected_supported=None if not ranks else any(v[1] in ("supported", "possible") and v[2] > 0 for v in ranks.values()),
                expected_is_primary=None if not ex else r.primary in ex, scope_ok=scope_ok)


def share(x: pd.Series) -> dict:
    x = x.dropna()
    lo, hi = B.wilson(int(x.sum()), len(x)) if len(x) else (None, None)
    return dict(k=int(x.sum()), n=int(len(x)), rate=round(float(x.mean()), 4) if len(x) else None, ci95=[lo, hi])


def summarise(d: pd.DataFrame) -> dict:
    grp = lambda g: dict(cases=int(len(g)), verdicts=g.verdict.value_counts().to_dict(), outcome=g.outcome.value_counts().to_dict(),
                         deterioration=share(g.verdict == "deterioration"), expected_primary=share(g.expected_is_primary),
                         reaches_rm=share(g.concern.isin(RM)))
    return dict(
        cases=int(len(d)),
        by_construction=dict(gate_pass=share(d.gate_passed), action_in_playbook=share(d.action_in_playbook),
                             tools_with_evidence_median=float(d.tools_with_evidence.median())),
        by_role={k: grp(g) for k, g in d.groupby("role")},
        by_scenario={k: grp(g) for k, g in d.groupby("scenario_id")},
        feed_gap=grp(d[(d.scenario_secondary == "T_feed") & (d.role == "healthy")]),
        evidence=dict(supporting=share(d.has_for), contradicting=share(d.has_against), both=share(d.has_for & d.has_against),
                      both_when_a_verdict_is_given=share((d.has_for & d.has_against)[d.verdict != "inconclusive"]),
                      case_specific_missing=share(d.case_specific_missing > 0)),
        explanation={k: dict(primary=share(g.expected_is_primary), supported_or_possible=share(g.expected_supported),
                             median_rank=None if g.expected_rank.dropna().empty else float(g.expected_rank.median()))
                     for k, g in d.groupby("role")},
        scope=dict(all=share(d.scope_ok), single_product_pathways=share(d.scope_ok[d.scenario_id.isin(SINGLE)]),
                   wider_pathways=share(d.scope_ok[~d.scenario_id.isin(SINGLE)])),
        questions_checked=share(d.questions_checked), forbidden_claims=int(d.forbidden.sum()))


def load_truth() -> pd.DataFrame:
    out = []
    for n in NAMES:
        t = E._public(n)[0][["customer_id", "scenario_id", "role", "onset_at", "scenario_secondary"]]
        out.append(E.prefix(t, n))
    return pd.concat(out, ignore_index=True)


def main_score() -> None:
    cases, truth = pd.read_parquet(OUT / "agent_cases_val.parquet"), load_truth()
    d = one_case_per_customer(cases, truth)
    d = pd.concat([d, pd.DataFrame([mark(r) for r in d.itertuples()])], axis=1)
    d.to_parquet(OUT / "agent_scored_val.parquet")
    res = dict(label=config.SYNTHETIC_LABEL, customers=int(len(truth)), customers_with_a_case=int(len(d)),
               customers_by_role=truth.role.value_counts().to_dict(), all_cases=summarise(d), reaching_rm=summarise(d[d.concern.isin(RM)]))
    (OUT / "agent_eval_val.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


# ===================================================================================== secondary: local model
def local_sample(per_stratum: int = 2) -> pd.DataFrame:
    d = pd.read_parquet(OUT / "agent_scored_val.parquet")
    d = d[d.scenario_id.isin(NEED)]
    return pd.concat([g.sample(min(per_stratum, len(g)), random_state=SEED) for _, g in d.groupby("scenario_id")], ignore_index=True)


def main_local() -> None:
    from washeej.agent import investigate
    from washeej.llm.backends import backend_from_env
    from washeej.team.context import TeamContext
    sample = local_sample()
    backend = backend_from_env()
    rows, ctxs = [], {}
    for i, r in enumerate(sample.sort_values("customer_id").itertuples(), 1):
        name = r.customer_id.split(":")[0]
        ctx = ctxs.get(name) or ctxs.setdefault(name, TeamContext.load(name))
        alert = ctx.alert(r.alert_id)
        inv = investigate(ctx, alert, mode="local", backend=backend)
        need = NEED[r.scenario_id]
        rows.append(dict(scenario=r.scenario_id, mode=inv.mode, error=inv.llm_error, selected=len(inv.tools_called),
                         invalid_calls=len(inv.invalid_tool_calls), selection_fallback=inv.tool_selection_fallback,
                         relevant_all=set(need) <= set(inv.tools_called), json_valid=all(inv.json_valid) if inv.json_valid else None,
                         first_draft_passed=not inv.first_attempt_failures if inv.attempts else None, gate_passed=inv.gate.passed,
                         verdict_kept=inv.report.verdict == inv.diagnosis.verdict,
                         abstained=inv.report.verdict.value == "inconclusive" and inv.diagnosis.verdict.value != "inconclusive",
                         seconds=round(inv.seconds, 1)))
        pd.DataFrame(rows).to_parquet(OUT / "agent_local_val.parquet")
        print(i, "of", len(sample), r.scenario_id, inv.mode, rows[-1]["selected"], rows[-1]["relevant_all"], inv.gate.passed, flush=True)
    d = pd.DataFrame(rows)
    m = d[d["mode"] == "local"]                                       # seasonal cases close without a model call
    res = dict(label=config.SYNTHETIC_LABEL, model=getattr(backend, "model", None), cases=int(len(d)), modes=d["mode"].value_counts().to_dict(),
               model_cases=int(len(m)), relevant_tools_all_selected=share(m.relevant_all[~m.selection_fallback]),
               selected_no_tool=share(m.selection_fallback), median_tools_selected=float(m.selected.median()) if len(m) else None,
               invalid_tool_calls=int(m.invalid_calls.sum()), json_valid=share(m.json_valid.astype("boolean")),
               first_draft_passed_gate=share(m.first_draft_passed.astype("boolean")), final_gate_passed=share(m.gate_passed),
               verdict_kept=share(m.verdict_kept), abstained_instead=share(m.abstained),
               median_seconds=float(m.seconds.median()) if len(m) else None)
    (OUT / "agent_local_val.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = dict(cases=main_cases, score=main_score, local=main_local)
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=cmds)
    cmds[ap.parse_args().cmd]()

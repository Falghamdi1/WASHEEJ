"""End-to-end demonstration on team-schema data, written to Markdown for the team. SYNTHETIC DATA ONLY.

  python -m eval.team_demo                 # template agent (offline)
  python -m eval.team_demo --llm           # also runs the local open-weight model on scenario B (en + ar)

Runs the REAL pipeline (ingest -> detect -> diagnose -> investigate -> gate -> recommend -> decide -> measure).
It lives in eval/ because, AFTER each run, it reveals the hidden answer key and the generator's trace so the
team can see what was simulated. The pipeline itself never reads them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.agent import investigate
from washeej.context import PRIMARY, SECONDARY
from washeej.playbook import PLAYBOOK
from washeej.team.context import TeamContext
from washeej.team.outcome import outcome_after_monthly
from washeej.team.tools import MEAS_NAME, _trigger
from washeej.workflow import DecisionLog, recommendation_context

OUT = config.ROOT / "deliverables" / "stage2" / "05_End_to_End_Demo_Run.md"
LOG = config.SYNTH / "team_demo_workspace" / "decisions.jsonl"
CTX: dict[str, TeamContext] = {}


def ctx_for(name: str, **kw) -> TeamContext:
    key = name + str(kw)
    if key not in CTX:
        CTX[key] = TeamContext.load(name, **kw)
    return CTX[key]


def truth(name: str) -> pd.DataFrame:
    return pd.read_parquet(config.SYNTH / name / "hidden" / "truth_hidden.parquet").set_index("customer_id")


def trace(name: str, cid: str) -> list[str]:
    p = config.SYNTH / "_workbooks" / f"{name}_sim_trace_hidden.json"
    return json.loads(p.read_text(encoding="utf-8")).get(cid, []) if p.exists() else []


def fmt(x, nd=0):
    return "n/a" if x is None or (isinstance(x, float) and pd.isna(x)) else f"{x:,.{nd}f}"


def monthly_table(ctx, cid, end, cols, n=10) -> str:
    m = ctx.monthly[(ctx.monthly.customer_id == cid) & (ctx.monthly.month <= pd.Timestamp(end))].tail(n).copy()
    m["card_sales"] = m.pos_volume + m.ecom_volume
    head = "| Month | " + " | ".join(cols) + " |\n|---|" + "---:|" * len(cols) + "\n"
    rows = "".join(f"| {r.month:%Y-%m} | " + " | ".join(fmt(getattr(r, c), 2 if c == "utilization" else 0) for c in cols) + " |\n"
                   for r in m.itertuples())
    if ctx.coverage is not None:
        bad = ctx.coverage[(ctx.coverage.customer_id == cid) & (ctx.coverage.status != "received")]
        if len(bad):
            rows += f"\nFeed status: months **not received**: {', '.join(bad.month.dt.strftime('%Y-%m'))} (the extract shows them as zeros).\n"
    return head + rows


def baseline_table(ctx, alert) -> str:
    meas = _trigger(alert)
    p, s = ctx.preds[PRIMARY], ctx.preds[SECONDARY]
    end = pd.Timestamp(alert.as_of).to_period("M").to_timestamp()
    months = pd.date_range(end - pd.DateOffset(months=5), end, freq="MS")
    q = p[(p.customer_id == alert.customer_id) & (p.measure == meas) & p.week_start.isin(months)].set_index("week_start")
    r = s[(s.customer_id == alert.customer_id) & (s.measure == meas) & s.week_start.isin(months)].set_index("week_start")
    out = f"Measure: **{MEAS_NAME.get(meas, meas)}** (`{meas}`)\n\n| Month | Actual | Expected: own level | Expected: level + sector peers | z (sector-adjusted) |\n|---|---:|---:|---:|---:|\n"
    for mth in months:
        if mth in q.index:
            out += (f"| {mth:%Y-%m} | {fmt(q.loc[mth, 'value_sar'])} | {fmt(r.loc[mth, 'expected_sar'] if mth in r.index else None)} | "
                    f"{fmt(q.loc[mth, 'expected_sar'])} | {fmt(q.loc[mth, 'z'], 2)} |\n")
    return out


def explanation(alert, inv) -> str:
    dx, rep = inv.diagnosis, inv.report
    lead = dx.verdict.value if dx.verdict.value != "inconclusive" else max(dx.hypotheses, key=lambda h: h.score).name
    fors = [e for e in dx.evidence if e.available and e.direction == "for" and e.hypothesis == lead]
    against = [e for e in dx.evidence if e.available and ((e.hypothesis == lead and e.direction == "against") or
                                                          (e.hypothesis not in (lead, "none") and e.direction == "for"))]
    changed = "; ".join(f"{MEAS_NAME.get(m.measure, m.measure)} {m.change_pct:+.1f}%" for m in alert.measures if m.change_pct <= -10) or alert.trigger_measure
    return "\n".join([
        f"- **What changed:** {changed} against the sector-adjusted expectation (trigger `{alert.trigger_measure}`).",
        f"- **When:** the 3 months {alert.window.start:%b %Y} to {alert.window.end:%b %Y}; case opened at month end {alert.as_of}.",
        f"- **Why it matters:** WASHEEJ's assessment is **{rep.verdict.value}** ({rep.headline}).",
        "- **Evidence for:** " + (" / ".join(f"{e.text} [{e.evidence_id}]" for e in sorted(fors, key=lambda e: -e.strength)[:3]) or "none"),
        "- **Alternative explanations / evidence against:** " + (" / ".join(f"{e.text} [{e.evidence_id}]" for e in sorted(against, key=lambda e: -e.strength)[:3]) or "none recorded"),
        "- **Missing information:** " + "; ".join(dx.missing_evidence[:4]),
        f"- **Confidence:** {rep.confidence} (rule: {dx.rule}). Scores are evidence balances, not probabilities."])


def case(title, name, cid, pick, expect, md, llm=False, outcome_months_after=None, naive_compare=False, decision=None,
         outcome_measure=None):
    ctx = ctx_for(name)
    alerts = [a for a in ctx.alerts if a.customer_id == cid]
    md.append(f"\n## {title}\n\nDataset `{name}` · customer `{cid}` · {ctx.customer(cid).sector} · {ctx.customer(cid).size_band}\n")
    md.append(f"**Expected behaviour (written before the run):** {expect}\n")
    tr = trace(name, cid)
    md.append("### Step 0. How this company's data was created\n")
    md.append("\n".join(f"{i + 1}. {t[2:] if t[:1].isdigit() else t}" for i, t in enumerate(tr)) if tr else
              "Taken from the team's approved populated workbook. The team's generator script was not supplied, so the "
              "generation steps cannot be replayed; the workbook README says: customers, scenario per customer, 24 months of "
              "normal behaviour with sector seasonality, scenario signals pressed in before the onset, related events, labels "
              "by rule, noise.")
    md.append("\n\n### Step 1. Ingestion and validation\n")
    rep = json.loads((config.SYNTH / name / "meta" / "validation_report.json").read_text(encoding="utf-8"))
    md.append(f"Validation status **{rep['status']}**: {rep['n_checks']} checks, {rep['failures']} failures, {rep['warnings']} documented warnings. "
              f"Recent monthly rows for this customer (SYNTHETIC, SAR):\n\n")
    cols = ["inflow_amount", "outflow_amount", "own_transfer_out_other_banks", "payroll_employees", "card_sales", "pos_volume",
            "ecom_volume", "avg_balance", "dpd_days", "digital_logins"]
    a0 = pick(alerts) if alerts else None
    md.append(monthly_table(ctx, cid, a0.as_of if a0 else ctx.monthly.month.max(), cols))
    if naive_compare:
        naive = ctx_for(name, ignore_coverage=True)
        na = [a for a in naive.alerts if a.customer_id == cid]
        md.append("\n### Steps 2-3. Detection with and without feed-coverage awareness\n")
        md.append(f"- **WASHEEJ (coverage-aware):** months not received are unknown, not zero. Cases for this customer: "
                  f"{len(alerts)} {('(' + ', '.join(f'{a.alert_id} {a.as_of} {a.trigger_measure}' for a in alerts) + ')') if alerts else ''}.\n")
        vs = [(a, investigate(naive, a, mode="template")) for a in na]
        md.append(f"- **Same data, trusting the reported zeros:** {len(na)} case(s): " +
                  "; ".join(f"{a.alert_id} {a.as_of} `{a.trigger_measure}` -> **{i.report.verdict.value}**" for a, i in vs) + "\n")
        md.append("\nThis is why the coverage table matters: without it, a feed gap looks exactly like a customer leaving. "
                  "Any later case for this customer is unrelated to the gap and is not walked through here.\n")
        _reveal(name, cid, md)
        return
    if not alerts:
        md.append("\nNo case was opened for this customer.\n")
        _reveal(name, cid, md)
        return
    a = a0
    inv = investigate(ctx, a, mode="template")
    md.append(f"\n### Step 2. Detection: baseline and change\n\nCase **{a.alert_id}** opened {a.as_of} · tier **{a.tier}** · detector `{a.detector}` · "
              f"corroborated by {', '.join(a.corroborated_by) or 'n/a'} · Hijri events in window: {', '.join(a.calendar_overlap) or 'none'}.\n\n")
    md.append(baseline_table(ctx, a))
    if len(alerts) > 1:
        md.append("\nAll cases for this customer: " + "; ".join(f"{x.alert_id} {x.as_of} {x.tier} `{x.trigger_measure}`" for x in alerts) + "\n")
    dx = inv.diagnosis
    md.append("\n### Step 3. Diagnosis and gating\n\n| Hypothesis | Evidence for | Evidence against | Score | Label |\n|---|---:|---:|---:|---|\n")
    md.append("".join(f"| {h.name} | {h.support:.2f} | {h.against:.2f} | {h.score:.2f} | {h.label} |\n" for h in dx.hypotheses))
    md.append(f"\nVerdict **{dx.verdict.value}**, confidence {dx.confidence}, scope {dx.scope}, persistence {dx.persistence}. Rule: {dx.rule}.\n")
    md.append("\n### Step 4. AI investigation (evidence the agent reads)\n\n| ID | Tool | Supports | Direction | Strength | Evidence |\n|---|---|---|---|---:|---|\n")
    md.append("".join(f"| {e.evidence_id} | {e.tool} | {e.hypothesis} | {e.direction if e.available else 'missing'} | {e.strength:.2f} | {e.text} |\n"
                      for e in dx.evidence))
    md.append(f"\nTemplate report: gate **{'PASSED' if inv.gate.passed else 'BLOCKED'}**.\n\n" +
              "\n".join(f"- [{s.kind}] {s.text} {' '.join(s.evidence_ids)}" for s in inv.report.statements) + "\n")
    if llm:
        for lang in ("en", "ar"):
            li = investigate(ctx, a, mode="local", language=lang)
            md.append(f"\n**Local open-weight model ({li.model or 'n/a'}, {lang}) — mode {li.mode}:** tools called "
                      f"{', '.join(li.tools_called) or 'none (fell back to all evidence)'}; attempts {li.attempts}; gate "
                      f"**{'PASSED' if li.gate.passed else 'BLOCKED -> downgraded to INCONCLUSIVE'}**"
                      f"{(' (' + li.llm_error + ')') if li.llm_error else ''}; {li.seconds:.0f}s.\n\n> {li.report.headline}\n\n" +
                      "\n".join(f"> - [{s.kind}] {s.text} {' '.join(s.evidence_ids)}" for s in li.report.statements) + "\n")
            if li.first_attempt_failures:
                md.append("\nFirst draft gate findings: " + "; ".join(li.first_attempt_failures[:4]) + "\n")
    md.append("\n### Step 5. Explanation\n\n" + explanation(a, inv) + "\n")
    rc = recommendation_context(ctx, a, dx, inv.report)
    md.append(f"\n### Step 6. Recommendation (a person decides)\n\n**{rc.action_id} · {rc.action_title}**\n\n" + "\n".join(f"1. {s}" for s in rc.steps) +
              f"\n\nNever: {'; '.join(rc.never)}.\n\nAffected products: {', '.join(rc.affected_products) or 'none recorded'}. {rc.eligibility_note}\n")
    md.append(f"\n### Step 7. RM workspace\n\nOpen `streamlit run app/app.py`, choose dataset **{name}**, RM **{ctx.customer(cid).rm_id}**, "
              f"month **{a.as_of}**, case **{a.alert_id}** (see `deliverables/stage2/screens/`).\n")
    md.append("\n### Step 8. Outcome and measurement\n\n")
    if decision:
        log = DecisionLog(LOG)
        d = log.record(inv.report, ctx.customer(cid).rm_id, decision[0], decision[1], note="DEMO ENTRY (synthetic)")
        md.append(f"Demo RM decision recorded: **{d.decision}** ({d.reason}), action {d.final_action_id}, report sha256 {d.report_sha256[:12]}… "
                  f"in `{LOG.relative_to(config.ROOT)}`.\n\n")
    act = None if outcome_months_after is None else (pd.Timestamp(a.as_of) + pd.DateOffset(months=outcome_months_after)).date()
    o = outcome_after_monthly(ctx, a, action_date=act or a.as_of, measure=outcome_measure)
    om = outcome_measure or _trigger(a)
    md.append(f"Outcome tracker: status **{o.status}**; {MEAS_NAME.get(om, om)} in the alert window {fmt(o.pre_change_pct, 1)}% vs the "
              f"pre-alert level; {fmt(o.post_change_pct, 1)}% over the {o.follow_up_weeks_available} month(s) after the action. {o.note}\n")
    _reveal(name, cid, md)


def _reveal(name, cid, md):
    t = truth(name).loc[cid]
    md.append(f"\n**Answer key (hidden from the pipeline, revealed only here):** scenario {t.scenario_id} ({t.scenario_name}); onset "
              f"{t.change_onset_month:%Y-%m} ({t.onset_kind})." if pd.notna(t.change_onset_month) else
              f"\n**Answer key (hidden from the pipeline, revealed only here):** scenario {t.scenario_id} ({t.scenario_name}); no onset.")
    md.append("\n")


def first_customer(name, scen, predicate=None):
    tr = truth(name)
    ctx = ctx_for(name)
    for cid in tr[tr.scenario_id == scen].index:
        al = [a for a in ctx.alerts if a.customer_id == cid]
        if predicate is None or predicate(ctx, cid, al):
            return cid
    return tr[tr.scenario_id == scen].index[0]


def verdicts(ctx, al):
    return [investigate(ctx, a, mode="template").report.verdict.value for a in al]


def main(llm: bool):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.unlink(missing_ok=True)
    md = [f"# 05 · End-to-end demonstration run\n\n**{config.SYNTHETIC_LABEL}.** Every figure below is synthetic. Produced by "
          f"`python -m eval.team_demo{' --llm' if llm else ''}` on {pd.Timestamp.now():%Y-%m-%d}. The pipeline runs first; the answer "
          "key and the generator trace are revealed after each case.\n"]
    # A. channel shift (extension S12)
    a_cid = first_customer("team_gen_dev", "S12", lambda c, cid, al: bool(al) and "deterioration" not in verdicts(c, al))
    case("A. POS falls, e-commerce rises at this bank: channel shift, not attrition", "team_gen_dev", a_cid,
         lambda al: al[0], "a watch-level case at most; deterioration ruled down because total card sales held; low priority.", md,
         outcome_measure="card_sales")
    # B. relationship deterioration (approved data, S08)
    b_cid = first_customer("team_v1", "S08", lambda c, cid, al: any(v == "deterioration" for v in verdicts(c, al)))
    ctxb = ctx_for("team_v1")
    case("B. Potential relationship deterioration: payroll and money moving, management changed", "team_v1", b_cid,
         lambda al: next(a for a in al if investigate(ctxb, a, mode="template").report.verdict.value == "deterioration"),
         "an alert-tier case before the onset month with a deterioration verdict, citing payroll headcount and transfers to "
         "own accounts at other banks, and listing what is unknown (ownership verification, the customer's reasons).",
         md, llm=llm, decision=("approve", "evidence_convincing"))
    # C. seasonal (approved data, S10) -- prefer a second-year case where last year is available
    c_cid = first_customer("team_v1", "S10", lambda c, cid, al: any(v == "seasonal" for v in verdicts(c, al)))
    ctxc = ctx_for("team_v1")
    case("C. Normal seasonal change", "team_v1", c_cid,
         lambda al: next((a for a in al if investigate(ctxc, a, mode="template").report.verdict.value == "seasonal"), al[0]),
         "a seasonal verdict that closes without an RM task (seasonal cases are not queued).", md)
    # D. data gap (extension S13)
    d_cid = first_customer("team_gen_dev", "S13")
    case("D. Incomplete data: a feed gap", "team_gen_dev", d_cid, lambda al: al[0],
         "no deterioration case during the gap; the same data read naively (zeros trusted) would open one.", md, naive_compare=True)
    # E. same product signal, different meaning: payroll falls in S01 and S09
    e1 = first_customer("team_v1", "S01")
    e2 = first_customer("team_v1", "S09")
    md.append("\n## E. Same signal, different meaning: payroll headcount falls in both companies\n\n"
              "Company E1 moves payroll away; company E2 is in financial distress. Both lose payroll through the bank. WASHEEJ separates "
              "them on arrears, credit-limit use, transfers to other banks and money in.\n")
    for cid in (e1, e2):
        ctx = ctx_for("team_v1")
        al = [a for a in ctx.alerts if a.customer_id == cid]
        a = al[0] if al else None
        if a is None:
            md.append(f"\n- `{cid}`: no case.\n")
            continue
        inv = investigate(ctx, a, mode="template")
        key = [e for e in inv.diagnosis.evidence if e.tool in ("product_usage_check", "distress_check", "transfer_destination_check")
               and e.direction != "neutral"]
        md.append(f"\n- `{cid}` case {a.alert_id} ({a.as_of}, `{a.trigger_measure}`): **{inv.report.verdict.value}** → "
                  f"{PLAYBOOK[inv.report.recommended_action_id].title}. Key evidence: " + " / ".join(f"{e.text} [{e.evidence_id}, {e.hypothesis} {e.direction}]" for e in key[:3]))
    tr = truth("team_v1")
    md.append(f"\n\nAnswer key: `{e1}` = {tr.loc[e1].scenario_id} ({tr.loc[e1].scenario_name}); `{e2}` = {tr.loc[e2].scenario_id} ({tr.loc[e2].scenario_name}).\n")
    # F. warning then recovery (extension S14): measurement after an RM action
    f_cid = first_customer("team_gen_dev", "S14", lambda c, cid, al: any(v == "deterioration" for v in verdicts(c, al)))
    ctxf = ctx_for("team_gen_dev")
    case("F. Warning, RM action, then recovery (measurement)", "team_gen_dev", f_cid,
         lambda al: next(a for a in al if investigate(ctxf, a, mode="template").report.verdict.value == "deterioration"),
         "a deterioration case, an RM decision recorded in the append-only log, and a later outcome measured as recovered. "
         "The tracker describes what happened; it cannot show the action caused it.", md,
         outcome_months_after=1, decision=("approve", "matches_rm_knowledge"), outcome_measure="payroll_amount")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = re.sub(r"(\|---[^\n]*\|)\n\n(\|)", r"\1\n\2", "\n".join(md))   # keep tables contiguous
    OUT.write_text(text, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    print(main(ap.parse_args().llm))

"""Investigation agent: ONE locally executed open-weight LLM with bounded roles, plus a deterministic
template mode that is the default and the fallback. No proprietary or cloud model API is used.

Division of labour
  * numbers, evidence and the verdict come from deterministic code (tools.py, diagnose.py)
  * step 1 (tool selection): the local model chooses which evidence tools to read (native tool calls)
  * step 2 (report): the model writes the RM-facing explanation as JSON constrained to a schema;
    it may keep the deterministic verdict or abstain (INCONCLUSIVE), never escalate
  * the evidence gate checks the draft; one re-ask with the gate's findings, then downgrade
  * seasonal verdicts close without an LLM call (calendar pre-check)
  * any backend failure (server down, model missing, invalid output) -> template report

Only pseudonymous customer IDs, sector, size band and aggregated evidence values reach the model,
and the model runs inside the approved environment (see washeej/llm/backends.py).
Environment: LLM_MODE=template|local; backend settings in washeej/llm/backends.py.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from washeej.context import DataContext
from washeej.diagnose import DiagnoseConfig, diagnose
from washeej.gate import apply_gate, check
from washeej.playbook import PLAYBOOK, actions_for, default_action
from washeej.report import template_report
from washeej.schemas import Alert, Diagnosis, EvidenceItem, GateResult, Report, Statement, Verdict
from washeej.tools import TOOLS, run_all

TOOL_DESCRIPTIONS = {
    "baseline_calendar_check": "Activity vs the calendar-aware expected range and same-week-last-year; Hijri events in the window.",
    "inflow_outflow_compare": "Money in vs operating payments and payroll, with the customer's typical variation.",
    "transfer_destination_check": "Transfers to the customer's own accounts at other banks vs the prior-year average.",
    "counterparty_check": "Recurring payers absent in the last 4 weeks and the change in payers who still pay.",
    "product_usage_check": "Payroll, POS, financing and trade-finance usage changes.",
    "sector_compare": "Customer change vs the median of sector peers.",
    "persistence_check": "Weeks below the expected range and whether the latest weeks recovered.",
}

RULES = """Rules (an automatic gate rejects any report that breaks one):
1. Copy every number exactly from the `values` of an evidence item that the same statement cites. Never compute, round differently or invent numbers or dates. Fewer numbers is better.
2. Each statement has kind "fact", "assumption" or "unknown". A fact cites at least one evidence_id.
3. Include the strongest evidence AGAINST the verdict as well as evidence for it.
4. verdict must be the diagnosis verdict, or "inconclusive" if you judge the evidence conflicting. No other verdict.
5. Do not invent actions; the next step must fit the allowed playbook action.
6. Never say the customer moved to a competitor, has left, or will leave. Mention another bank only in a fact citing transfer_destination evidence. No probabilities.
7. Never include account numbers, IBANs, transaction or counterparty identifiers.
8. You recommend; a person decides. Nothing is sent to the customer."""

SYSTEM_SELECT = ("You are the investigation agent in WASHEEJ, a decision-support tool for corporate relationship managers. "
                 "All data is SYNTHETIC. A deterministic system flagged a customer whose activity through the bank fell. "
                 "Decide which evidence tools to read to judge between: seasonal effect, business contraction, relationship "
                 "deterioration (activity moving away from the bank), or inconclusive. Call every tool you need, all at once. "
                 "Do not write an answer yet.")

SYSTEM_REPORT = ("You are the investigation agent in WASHEEJ, a decision-support tool for corporate relationship managers. "
                 "All data is SYNTHETIC; customer IDs are pseudonyms. Write a short, auditable investigation report for a human "
                 "reviewer from the evidence provided. Outcomes: seasonal (calendar explains it, no action); contraction (the "
                 "customer's own business shrinks: money in and out fall together); deterioration (business active but activity "
                 "no longer runs through this bank); inconclusive (evidence does not clearly favour one; a respected answer).\n"
                 + RULES + "\nReturn only the JSON object. 3 to 6 statements.")

# Prompt v2 (Phase E4): two causes of blocked drafts were visible on team data: digits of the pseudonymous customer ID
# quoted as figures, and the case itself cited as evidence. v2 hides the ID and adds two rules. v1 is kept for comparison.
RULES_V2 = ("\n9. Cite only evidence_ids that appear in the evidence list you were given. Never cite 'alert', 'diagnosis', 'case' or any "
            "other name. A statement about the case window or the diagnosis scores has kind \"unknown\" or \"assumption\" and carries no evidence_id."
            "\n10. The case brief (window, scores, confidence) is context, not evidence: do not quote numbers from it. Write numbers with "
            "Western digits 0-9 exactly as they appear in the cited evidence, also in Arabic text.")


# Prompt v3 (opt-in, under measurement): v2 plus one rule about ratios, after blocked drafts wrote a ratio as a percentage.
# No digits in the rule, so the model has no figure to copy.
RULE_RATIO = ("\n11. A value whose name contains `ratio` is a multiplier, not a percentage: never multiply it by one hundred and "
              "never write it with a percent sign. Give the two amounts it compares instead. A value that is already a "
              "percentage stays as it is.")


def prompt_version() -> str:
    return os.environ.get("WASHEEJ_PROMPT_VERSION", "2")      # v2 default since Phase E4 (no customer ID, two citation rules); "1" reproduces earlier runs


def system_report(version: str | None = None) -> str:
    v = version or prompt_version()
    if v not in ("2", "3"):
        return SYSTEM_REPORT
    rules = RULES_V2 + (RULE_RATIO if v == "3" else "")
    return SYSTEM_REPORT.replace("\nReturn only the JSON object.", rules + "\nReturn only the JSON object.")


SELECT_MAX_TOKENS, REPORT_MAX_TOKENS = 512, 1500   # runaway guards for small models (non-thinking)
THINK_SELECT_MAX_TOKENS, THINK_REPORT_MAX_TOKENS = 3072, 4096   # thinking mode: budget includes reasoning tokens


def report_schema(verdict: Verdict) -> dict:
    """The model does not pick the playbook action: it follows deterministically from verdict and scope."""
    return {"type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": sorted({verdict.value, "inconclusive"})},
                "headline": {"type": "string"},
                "statements": {"type": "array", "minItems": 3, "maxItems": 7, "items": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}, "kind": {"type": "string", "enum": ["fact", "assumption", "unknown"]},
                                   "evidence_ids": {"type": "array", "items": {"type": "string"}}},
                    "required": ["text", "kind", "evidence_ids"]}},
                "next_investigation": {"type": "string"}},
            "required": ["verdict", "headline", "statements", "next_investigation"]}


def tool_defs(descriptions: dict | None = None) -> list[dict]:
    return [{"name": n, "description": d, "parameters": {"type": "object", "properties": {}, "required": []}}
            for n, d in (descriptions or TOOL_DESCRIPTIONS).items()]


def evidence_json(items: list[EvidenceItem]) -> str:
    return json.dumps([{"evidence_id": e.evidence_id, "supports": e.hypothesis, "direction": e.direction,
                        "strength": e.strength, "available": e.available, "values": e.values, "text": e.text} for e in items],
                      ensure_ascii=False)


def case_brief(alert: Alert, dx: Diagnosis, sector: str, size: str) -> dict:
    return {"data": "SYNTHETIC",
            "alert": {"customer": alert.customer_id if prompt_version() == "1" else "pseudonymised", "sector": sector, "size_band": size, "tier": alert.tier,
                      "window": [str(alert.window.start), str(alert.window.end)], "trigger": alert.trigger_measure,
                      "hijri_events_in_window": alert.calendar_overlap, "history_weeks": alert.history_weeks},
            "diagnosis": {"verdict": dx.verdict.value, "confidence": dx.confidence, "scope": dx.scope,
                          "persistence": dx.persistence,
                          "scores": {h.name: {"score": h.score, "for": h.support, "against": h.against} for h in dx.hypotheses},
                          "missing_evidence": dx.missing_evidence},
            "playbook_action": {"if_verdict_kept": PLAYBOOK[default_action(dx.verdict, dx.scope)].title,
                                "if_inconclusive": PLAYBOOK["PB-INC-01"].title}}


@dataclass
class Investigation:
    alert: Alert
    diagnosis: Diagnosis
    gate: GateResult
    mode: str                      # "template", "local", "template_fallback", "seasonal_precheck"
    model: str | None = None
    tools_called: list[str] = field(default_factory=list)
    invalid_tool_calls: list[str] = field(default_factory=list)
    tool_selection_fallback: bool = False
    attempts: int = 0
    json_valid: list[bool] = field(default_factory=list)
    first_attempt_failures: list[str] = field(default_factory=list)
    llm_error: str | None = None
    seconds: float = 0.0
    output_tokens: int = 0
    tokens_per_s: list[float] = field(default_factory=list)
    raw_outputs: list[str] = field(default_factory=list, repr=False)

    @property
    def report(self) -> Report:
        return self.gate.final_report


def _check_with_abstain(rep: Report, dx: Diagnosis, alert: Alert, cfg: DiagnoseConfig) -> list[str]:
    """Gate check; an abstention (inconclusive where the diagnosis gave a verdict) is permitted."""
    if rep.verdict == Verdict.INCONCLUSIVE and dx.verdict != Verdict.INCONCLUSIVE:
        dx = dx.model_copy(update={"verdict": Verdict.INCONCLUSIVE, "confidence": "n/a"})
    return check(rep, dx, alert, cfg)


def _parse_report(text: str, alert: Alert, dx: Diagnosis) -> Report:
    sub = json.loads(text)
    verdict = Verdict(sub["verdict"])
    return Report(alert_id=alert.alert_id, customer_id=alert.customer_id, verdict=verdict,
                  confidence=dx.confidence if verdict == dx.verdict else "n/a", headline=str(sub["headline"])[:200],
                  statements=[Statement(text=str(s["text"]), kind=s["kind"], evidence_ids=[str(x) for x in s.get("evidence_ids", [])])
                              for s in sub["statements"]],
                  missing_evidence=dx.missing_evidence, recommended_action_id=default_action(verdict, dx.scope),
                  next_investigation=str(sub["next_investigation"]), generated_by="llm")


def local_investigate(alert: Alert, dx: Diagnosis, evidence: list[EvidenceItem], sector: str, size: str, backend,
                      cfg: DiagnoseConfig = DiagnoseConfig(), language: str = "en", tool_descriptions: dict | None = None,
                      grain: str = "week") -> Investigation:
    descriptions = tool_descriptions or TOOL_DESCRIPTIONS
    inv = Investigation(alert, dx, GateResult(passed=False, failures=[], final_report=template_report(alert, dx)), "local",
                        model=getattr(backend, "model", None))
    by_tool: dict[str, list[EvidenceItem]] = {}
    for e in evidence:
        by_tool.setdefault(e.tool, []).append(e)
    brief = case_brief(alert, dx, sector, size)
    if grain != "week":     # monthly data: say so, so the model does not describe months as weeks
        brief["alert"]["data_grain"] = grain
        brief["alert"]["history_months"] = brief["alert"].pop("history_weeks")

    def account(res):
        inv.seconds += res.seconds
        inv.output_tokens += res.output_tokens
        if res.tokens_per_s:
            inv.tokens_per_s.append(res.tokens_per_s)

    # --- step 1: tool selection (bounded: one call, the model may request several tools) -------
    res = backend.chat([{"role": "system", "content": SYSTEM_SELECT},
                        {"role": "user", "content": json.dumps(brief, ensure_ascii=False)}], tools=tool_defs(descriptions),
                       max_tokens=THINK_SELECT_MAX_TOKENS if getattr(backend, "think", False) else SELECT_MAX_TOKENS)
    account(res)
    for c in res.tool_calls:
        if c.name in descriptions and c.name not in inv.tools_called:
            inv.tools_called.append(c.name)
        elif c.name not in descriptions:
            inv.invalid_tool_calls.append(c.name)
    selected = inv.tools_called
    if not selected:                      # model did not use tools: give it all evidence, record the failure
        inv.tool_selection_fallback = True
        selected = list(descriptions)
    read = [e for t in selected for e in by_tool.get(t, [])]

    # --- step 2: schema-constrained report, gate, one re-ask --------------------------------------
    lang_rule = ("Write headline, statement texts and next_investigation in Arabic (Modern Standard Arabic). Keep evidence_ids "
                 "and verdict exactly as given." if language == "ar" else "Write in plain English.")
    user = (f"Case:\n{json.dumps(brief, ensure_ascii=False)}\n\nEvidence you read:\n{evidence_json(read)}\n\n{lang_rule}\n"
            "Return the report JSON.")
    messages = [{"role": "system", "content": system_report()}, {"role": "user", "content": user}]
    schema = report_schema(dx.verdict)
    rep = None
    for attempt in (1, 2):
        inv.attempts = attempt
        res = backend.chat(messages, schema=schema,
                           max_tokens=THINK_REPORT_MAX_TOKENS if getattr(backend, "think", False) else REPORT_MAX_TOKENS)
        account(res)
        inv.raw_outputs.append(res.content)
        try:
            rep = _parse_report(res.content, alert, dx)
            inv.json_valid.append(True)
            failures = _check_with_abstain(rep, dx, alert, cfg)
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
            inv.json_valid.append(False)
            failures = [f"output is not a valid report JSON ({type(e).__name__})"]
        if attempt == 1:
            inv.first_attempt_failures = failures
        if not failures:
            inv.gate = GateResult(passed=True, failures=[], final_report=rep)
            return inv
        messages += [{"role": "assistant", "content": res.content},
                     {"role": "user", "content": "The evidence gate rejected the report. Fix every point and return the corrected "
                                                 "JSON only:\n- " + "\n- ".join(failures)}]
    # two failures: downgrade (if the output never parsed, gate a stub so the downgrade path is uniform)
    if rep is None:
        rep = template_report(alert, dx).model_copy(update={"recommended_action_id": "INVALID"})
    g = apply_gate(rep, dx, alert, cfg)
    g.failures = failures
    inv.gate = g
    return inv


def investigate(ctx: DataContext, alert: Alert, mode: str | None = None, backend=None,
                cfg: DiagnoseConfig = DiagnoseConfig(), language: str = "en") -> Investigation:
    mode = mode or os.environ.get("LLM_MODE", "template")
    evidence = run_all(ctx, alert)
    dx = diagnose(alert, evidence, cfg)

    def template(m, err=None):
        return Investigation(alert, dx, apply_gate(template_report(alert, dx), dx, alert, cfg), m, llm_error=err)

    if mode != "local":
        return template("template")
    if dx.verdict == Verdict.SEASONAL:
        return template("seasonal_precheck")
    try:
        if backend is None:
            from washeej.llm.backends import backend_from_env
            backend = backend_from_env()
        cust = ctx.customer(alert.customer_id)
        return local_investigate(alert, dx, evidence, str(cust.sector), str(cust.size_band), backend, cfg, language,
                                 tool_descriptions=getattr(ctx, "tool_descriptions", None), grain=getattr(ctx, "grain", "week"))
    except Exception as e:  # inference server down, model missing, refused endpoint -> deterministic fallback
        return template("template_fallback", f"{type(e).__name__}: {str(e)[:200]}")

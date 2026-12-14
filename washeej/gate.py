"""Deterministic evidence gate. No AI. A report reaches a relationship manager only if it passes.

Checks
 1. every number in the headline and statements appears in the values of the cited evidence
    (headline: any evidence of this diagnosis); ISO dates likewise
 2. every `fact` cites at least one evidence ID that exists
 3. verdict and confidence equal the deterministic diagnosis, and the diagnosis itself obeys tau/delta
 4. recommended_action_id is a playbook action for that verdict
 5. no raw identifiers (account, transaction, counterparty IDs, IBANs) in any text
 6. no forbidden claims (competitor named as fact, confirmed attrition, probabilities); a `fact` that
    mentions another bank must cite transfer-destination evidence
 7. report belongs to the alert's customer
 8. no statement is repeated
With WASHEEJ_AGENT_S4 containing G (Program Stage 4 Part G, off by default) the stricter rules in washeej/gate_s4.py are
added; they only add failures, and with the switch off the result is exactly the start-commit gate's.
On failure the report is replaced by an INCONCLUSIVE report that lists the gate failure.
"""
from __future__ import annotations

import re

from washeej import s4
from washeej.diagnose import DiagnoseConfig
from washeej.playbook import actions_for
from washeej.schemas import Alert, Diagnosis, GateResult, Report, Statement, Verdict

_ID_TOKEN = re.compile(r"\b(?:[A-Z]{3}-(?:\d+|ERR)|PB-[A-Z]{3}-\d{2}|AL-\d{5}|C-\d{4})\b")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUM = re.compile(r"(?<![A-Za-z0-9_.])-?\d[\d,]*(?:\.\d+)?")   # ASCII-only lookbehind: catches "و15" in Arabic
_RAW_IDS = [re.compile(p) for p in (r"\bA-\d{4}-\d{2}\b", r"\bT\d{4}-\d{7}", r"\b[PS]-\d{4}-\d{3}\b", r"\bOWN-\d{4}\b",
                                     r"\bSA\d{2}[A-Z0-9]{18,22}\b", r"\bF-\d{4}-")]
_FORBIDDEN = ["competitor", "rival", "has left the bank", "left the bank", "is leaving", "confirmed attrition", "churn",
              "will leave", "will switch", "probability", "guaranteed",
              "منافس", "احتمال", "غادر البنك", "سيغادر", "مؤكد"]
# direction words for percentage claims (sign check): a stated rise must not cite a negative change, and vice versa
_UP = re.compile(r"\b(rose|rise|rises|risen|increase[ds]?|grew|grow|grown|higher)\b|ارتفع|ارتفعت|زاد|زادت|نما|نمت", re.I)
_DOWN = re.compile(r"\b(fell|fall|falls|fallen|drop(?:ped|s)?|declin\w*|decrease[ds]?|lower|shr[ai]nk\w*)\b|انخفض|انخفضت|تراجع|تراجعت|هبط|هبطت", re.I)
_PCT = re.compile(r"(?<![A-Za-z0-9_.])(-?\d[\d,]*(?:\.\d+)?)\s*%|%\s*(-?\d[\d,]*(?:\.\d+)?)")
_OTHER_BANK = re.compile(r"\b(another|other) bank|بنك آخر|بنوك أخرى", re.I)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")


def normalise_digits(text: str) -> str:
    """Arabic-Indic and Persian digits, Arabic decimal and thousands separators -> ASCII, so the gate
    checks Arabic reports exactly like English ones."""
    return text.translate(_AR_DIGITS)


def _numbers(text: str) -> list[float]:
    text = _ID_TOKEN.sub(" ", _DATE.sub(" ", normalise_digits(text)))
    out = []
    for tok in _NUM.findall(text):
        try:
            out.append(float(tok.replace(",", "")))
        except ValueError:
            pass
    return out


def _values(evs) -> tuple[list[float], set[str]]:
    nums, strs = [], set()
    for e in evs:
        for v in e.values.values():
            if isinstance(v, bool) or v is None:
                continue
            if isinstance(v, (int, float)):
                nums.append(float(v))
            else:
                strs.add(str(v))
                nums += [float(x.replace(",", "")) for x in _NUM.findall(_DATE.sub(" ", str(v)))]
    return nums, strs


def _matches(x: float, vals: list[float]) -> bool:
    return any(abs(abs(x) - abs(v)) <= max(0.051, 0.005 * abs(v)) for v in vals)


def _direction_conflicts(text: str, nums: list[float]) -> list[float]:
    """Percentages stated with a direction word right before them ("fell 38%", "rose by 25%") whose cited
    values all have the opposite sign. Only the ~30 characters before each number are read, so a
    direction word elsewhere in the sentence does not count."""
    bad = []
    for m in _PCT.finditer(text):
        a, b = m.groups()
        before = text[max(0, m.start() - 30):m.start()]
        up, down = bool(_UP.search(before)), bool(_DOWN.search(before))
        if up == down:                  # no direction word next to this number, or both
            continue
        x = abs(float((a or b).replace(",", "")))
        signs = {v > 0 for v in nums if abs(abs(v) - x) <= max(0.051, 0.005 * abs(v)) and v != 0}
        if (signs == {False} and up) or (signs == {True} and down):
            bad.append(x)
    return bad


def _check_text(text: str, evs, label: str, failures: list[str], alert_dates: frozenset = frozenset()) -> None:
    text = normalise_digits(text)
    nums, strs = _values(evs)
    conflicts = _direction_conflicts(text, nums)
    for x in conflicts:
        failures.append(f"{label}: {x:g}% is stated in the opposite direction to the cited evidence")
    for d in _DATE.findall(text):
        if d not in alert_dates and not any(d in s for s in strs):
            failures.append(f"{label}: date {d} not found in cited evidence")
    for x in _numbers(text):
        if not _matches(x, nums):
            failures.append(f"{label}: number {x:g} not found in cited evidence")
    for p in _RAW_IDS:
        if p.search(text):
            failures.append(f"{label}: contains a raw identifier")
    low = text.lower()
    for f in _FORBIDDEN:
        if f in low:
            failures.append(f"{label}: forbidden claim '{f}'")
    if s4.on("G"):                                     # Stage 4 Part G: G1 direction, G2 measure (adds failures only)
        from washeej import gate_s4
        failures.extend(f"{label}: {m}" for m in gate_s4.text_failures(text, evs, conflicts))


def check(report: Report, dx: Diagnosis, alert: Alert, cfg: DiagnoseConfig = DiagnoseConfig()) -> list[str]:
    failures: list[str] = []
    ev = {e.evidence_id: e for e in dx.evidence}
    if report.customer_id != alert.customer_id or report.alert_id != alert.alert_id:
        failures.append("report does not belong to this alert")
    # the alert window and as-of dates come from the detector (deterministic), so they are traceable too
    ad = frozenset(str(x) for x in (alert.window.start, alert.window.end, alert.as_of))
    _check_text(report.headline, list(ev.values()), "headline", failures, ad)
    transfer_support = any(e.tool == "transfer_destination_check" and e.direction == "for" and e.available for e in dx.evidence)
    for label, text in (("headline", report.headline), ("next investigation", report.next_investigation)):
        if _OTHER_BANK.search(text) and not transfer_support:
            failures.append(f"{label}: mentions another bank without transfer-destination evidence")
    seen: dict[str, int] = {}
    for i, s in enumerate(report.statements):
        key = " ".join(normalise_digits(s.text).casefold().split()).rstrip(" .")
        if key in seen:
            failures.append(f"statement {i}: repeats statement {seen[key]}")
        seen.setdefault(key, i)
        unknown = [x for x in s.evidence_ids if x not in ev]
        if unknown:
            failures.append(f"statement {i}: cites unknown evidence {unknown}")
        if s.kind == "fact" and not [x for x in s.evidence_ids if x in ev]:
            failures.append(f"statement {i}: fact without evidence")
        cited = [ev[x] for x in s.evidence_ids if x in ev]
        _check_text(s.text, cited, f"statement {i}", failures, ad)
        if s.kind != "unknown" and _OTHER_BANK.search(s.text) and not any(e.tool == "transfer_destination_check" for e in cited):
            failures.append(f"statement {i}: mentions another bank without transfer-destination evidence")
    for i, t in enumerate([report.next_investigation] + list(report.missing_evidence)):
        _check_text(t, list(ev.values()), f"free text {i}", failures, ad)
    if s4.on("E"):                                     # Stage 4 Part E: no claim from unreliable or tool-error items
        from washeej.evidence_types import NOT_CLAIMABLE, types_for
        bad = {e.evidence_id for e, t in zip(dx.evidence, types_for(dx.evidence)) if t in NOT_CLAIMABLE and t != "missing"}
        for i, s in enumerate(report.statements):
            if s.kind != "unknown" and bad & set(s.evidence_ids):
                failures.append(f"statement {i}: E claim: cites evidence that is unreliable or from a tool error "
                                f"{sorted(bad & set(s.evidence_ids))}")
    if s4.on("G"):                                     # Stage 4 Part G: G3 near-repeat, G4 verdict (adds failures only)
        from washeej import gate_s4
        failures.extend(gate_s4.report_failures(report))
    # verdict consistency
    if report.verdict != dx.verdict:
        failures.append(f"verdict {report.verdict.value} differs from the deterministic diagnosis ({dx.verdict.value})")
    if report.confidence != dx.confidence:
        failures.append("confidence differs from the deterministic diagnosis")
    ranked = sorted(dx.hypotheses, key=lambda h: h.score, reverse=True)
    tau, delta = cfg.thresholds(alert)
    ok_rule = ranked[0].score >= tau and ranked[0].score - ranked[1].score >= delta - 1e-9
    if dx.verdict != Verdict.INCONCLUSIVE and (not ok_rule or dx.verdict.value != ranked[0].name):
        failures.append("diagnosis verdict violates the tau/delta rule")
    if report.recommended_action_id not in actions_for(report.verdict):
        failures.append(f"action {report.recommended_action_id} is not in the playbook for {report.verdict.value}")
    if not report.synthetic_data or not report.human_review_required:
        failures.append("synthetic-data and human-review flags must stay set")
    return failures


def apply_gate(report: Report, dx: Diagnosis, alert: Alert, cfg: DiagnoseConfig = DiagnoseConfig()) -> GateResult:
    failures = check(report, dx, alert, cfg)
    if not failures:
        return GateResult(passed=True, failures=[], final_report=report)
    safe = Report(alert_id=alert.alert_id, customer_id=alert.customer_id, verdict=Verdict.INCONCLUSIVE, confidence="n/a",
                  headline="Inconclusive: the draft report was blocked by the evidence gate",
                  statements=[Statement(text="The draft explanation contained claims that could not be traced to evidence, "
                                             "so it was withheld. The underlying evidence remains available for review.", kind="unknown")],
                  missing_evidence=["A report that passes the evidence gate"] + [m for m in dx.missing_evidence if not _numbers(m)],
                  recommended_action_id="PB-INC-01", next_investigation="Review the evidence items directly and re-run the investigation",
                  generated_by=report.generated_by)
    return GateResult(passed=False, failures=failures, final_report=safe, downgraded=True)

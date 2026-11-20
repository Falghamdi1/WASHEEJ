"""Localization: every text the engine writes has an Arabic rendering, and rendering never changes a number. SYNTHETIC DATA.

The engine writes evidence, reports, the ten questions, playbook steps and live events in English (the evidence gate checks
those English texts). washeej/i18n.py renders them in Arabic for display; the API sends {english: arabic} as `_i18n`.
  * coverage: over a full simulation, every engine-written text in every API payload the UI and the RM report read has an
    Arabic rendering, and that rendering has no English words left (identifiers and references excepted);
  * fidelity: the Arabic carries exactly the same numbers as the English, so no figure is created, dropped or changed;
  * the English texts themselves are unchanged (the gate and the case-report fingerprint still see the same text).
"""
import re

import pytest

from washeej import config, i18n

pytestmark = pytest.mark.skipif(not (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists(),
                                reason="team_v1 not loaded (python -m washeej.team.load)")

NUM = re.compile(r"\d+(?:[.,]\d+)*")


def nums(s: str) -> list[float]:
    """The figures in a text, as values (a date's "01" and "1" are the same figure)."""
    return sorted(float(n.replace(",", "")) for n in NUM.findall(s))
# Latin tokens allowed in Arabic text: evidence and case references, the STC brand, Ollama, the dataset's own "مدد/WPS",
# scenario codes (S01) and the ISO months the engine cites.
ALLOWED_LATIN = re.compile(r"^(?:[A-Z]{2,4}|EV|ALM|STC|WPS|Ollama|S\d+)$")
# Payload fields that hold engine-written English (sentences, labels, steps, rules). Codes and identifiers are not in here:
# the client shows those through its own value labels (web/src/plain.ts).
TEXT_KEYS = {"text", "message", "headline", "next_investigation", "title", "action_title", "steps", "never", "first_step",
             "missing_evidence", "missing", "rule", "level_rule", "diagnosis_rule", "concern_label", "label", "suppression_reason",
             "eligibility_note", "note", "what_changed", "when_started", "products_affected", "how_unusual", "evidence_for",
             "evidence_against", "alternatives_considered", "missing_information", "why_this_level", "next_step", "measure_label",
             "rules", "expected", "not_covered", "sent", "never_sent", "reason", "independent_holdout"}


def test_examples_render_in_arabic_with_the_same_numbers():
    cases = {
        "Money in is steady (-2.1%) against its recent level.": "الأموال الواردة مستقرة (-2.1%) مقارنة بمستواها الأخير.",
        "Possible relationship deterioration (several products)": "تراجع محتمل في العلاقة (عدة منتجات)",
        "Keep the customer on the watch list": "إبقاء العميل على قائمة المتابعة",
    }
    for en, ar in cases.items():
        assert i18n.tr(en) == ar
    s = ("Transfers to the customer's own accounts at other banks average SAR 4,392 a month, 8.49 times the usual SAR 517 "
         "(6.1% of usual monthly money in). [TRA-1] / 1 of 1 interactions in the last 120 days mention an external offer or "
         "moving business (EV-000436). [INT-1]")
    a = i18n.tr(s)
    assert a != s and nums(a) == nums(s) and "[TRA-1]" in a and "EV-000436" in a


def test_composite_answers_split_only_where_every_part_translates():
    s = ("Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros; "
         "The customer's activity at other banks (not visible to this bank)")
    a = i18n.tr(s)
    assert a.count("؛") == 2 and not re.search(r"[A-Za-z]{3,}", a)
    assert i18n.tr("Operational / service problems: not supported") == "مشكلات تشغيلية أو خدمية: غير مدعوم"


def test_unknown_text_is_returned_unchanged_and_reported():
    s = "A sentence the catalog has never seen 12345."
    assert i18n.tr(s) == s and s in i18n.missing() and not i18n.has(s)


def test_a_template_never_leaves_an_untranslated_slot():
    # the slot holds an unknown phrase, so the template must not apply (no half-English output)
    assert not i18n.has("Money in is steady (-2.1%) against its brand new level.")
    assert not i18n.has("Signal: something_unknown (detector xyz)")


@pytest.fixture(scope="module")
def payloads(tmp_path_factory):
    from fastapi.testclient import TestClient
    from washeej.api import server
    from washeej.workflow import DecisionLog
    server.SIM.load("team_v1")
    server.SIM.decisions = DecisionLog(tmp_path_factory.mktemp("i18n") / "decisions.jsonl")
    c = TestClient(server.app)
    c.post("/api/sim/control", json={"action": "load", "dataset": "team_v1"})
    c.post("/api/sim/control", json={"action": "run_all"})
    out = [c.get(p).json() for p in ("/api/meta", "/api/overview", "/api/cases", "/api/runtime", "/api/evaluation")]
    rows = out[2]["cases"]
    for r in rows:
        out.append(c.get(f"/api/cases/{r['case_id']}").json())
        out.append(c.get(f"/api/cases/{r['case_id']}/report").json())
    out.append(dict(events=[ev.to_json() for ev in server.SIM.engine.events], _i18n=dict(ar=i18n.collect(
        dict(events=[ev.to_json() for ev in server.SIM.engine.events])))))
    return out


def _texts(x, key=None):
    if isinstance(x, dict):
        for k, v in x.items():
            if k != "_i18n" and k not in i18n.SKIP_KEYS:
                yield from _texts(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from _texts(v, key)
    elif isinstance(x, str) and key in TEXT_KEYS and re.search(r"[A-Za-z]{2}", x) and not re.fullmatch(r"[A-Z]{2,4}-\d+", x):
        yield key, x


def test_every_engine_text_in_every_payload_has_an_arabic_rendering(payloads):
    seen, missing = set(), []
    for p in payloads:
        amap = p.get("_i18n", {}).get("ar", {})
        for k, t in _texts(p):
            seen.add(t)
            if t not in amap:
                missing.append((k, t[:160]))
    assert len(seen) > 1000
    assert not missing, missing[:20]


def test_arabic_renderings_keep_every_number_and_leave_no_english_words(payloads):
    bad_num, bad_latin = [], []
    for p in payloads:
        for en, ar in p.get("_i18n", {}).get("ar", {}).items():
            if nums(en) != nums(ar):
                bad_num.append((en[:120], ar[:120]))
            left = [w for w in re.findall(r"[A-Za-z][A-Za-z_]+", ar) if not ALLOWED_LATIN.match(w)]
            if left:
                bad_latin.append((left[:4], en[:120]))
    assert not bad_num, bad_num[:10]
    assert not bad_latin, bad_latin[:10]


def test_the_english_record_is_unchanged(payloads):
    # the API still serves the engine's English texts; Arabic only rides alongside
    rep = next(p for p in payloads if "fingerprint" in p)
    assert re.search(r"[A-Za-z]", rep["summary"]["headline"]) and "_i18n" in rep

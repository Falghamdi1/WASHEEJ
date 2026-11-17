"""Phase 4 tests for the LOCAL investigation agent, with a scripted mock backend (no network, no model)."""
import json

import pytest

from tests.test_diagnosis_gate import B_CONTRACTION, C_DETERIORATION, _alert
from washeej.agent import investigate, local_investigate
from washeej.diagnose import DiagnoseConfig, diagnose
from washeej.gate import check
from washeej.llm.backends import BackendError, ChatResult, OllamaBackend, OpenAICompatBackend, ToolCall
from washeej.schemas import Report, Statement, Verdict


class MockBackend:
    model = "mock-local"

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def chat(self, messages, tools=None, schema=None, max_tokens=None):
        self.calls.append(dict(messages=list(messages), tools=tools, schema=schema))
        if not self.script:
            raise AssertionError("mock ran out of scripted turns")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, list):            # tool selection
            return ChatResult(content="", tool_calls=[ToolCall(n, {}) for n in step], output_tokens=10, seconds=0.1)
        return ChatResult(content=step if isinstance(step, str) else json.dumps(step, ensure_ascii=False),
                          output_tokens=100, seconds=0.5, tokens_per_s=50.0)


GOOD_DET = {"verdict": "deterioration", "headline": "Possible relationship deterioration",
            "statements": [{"text": "Collections fell 38% while operating payments changed only 2.1%.", "kind": "fact", "evidence_ids": ["INF-1"]},
                           {"text": "Weekly transfers to the customer's own accounts at other banks average SAR 42,000.", "kind": "fact",
                            "evidence_ids": ["TRA-1"]},
                           {"text": "Payments held up, which argues against a shrinking business.", "kind": "fact", "evidence_ids": ["INF-2"]},
                           {"text": "The reason for the shift is not known.", "kind": "unknown", "evidence_ids": []}],
            "recommended_action_id": "PB-DET-01", "next_investigation": "RM review call after an internal service check."}
BAD_NUM = dict(GOOD_DET, statements=[{"text": "Collections fell 55%.", "kind": "fact", "evidence_ids": ["INF-1"]}])


def _run(script, evidence=C_DETERIORATION, language="en"):
    a = _alert()
    dx = diagnose(a, evidence)
    be = MockBackend(script)
    return local_investigate(a, dx, evidence, "logistics", "M", be, DiagnoseConfig(), language), be


def test_selects_tools_reads_only_them_and_passes_gate():
    inv, be = _run([["inflow_outflow_compare", "transfer_destination_check", "made_up_tool"], GOOD_DET])
    assert inv.mode == "local" and inv.gate.passed and inv.attempts == 1 and inv.json_valid == [True]
    assert inv.tools_called == ["inflow_outflow_compare", "transfer_destination_check"]
    assert inv.invalid_tool_calls == ["made_up_tool"]
    report_prompt = be.calls[1]["messages"][-1]["content"]
    assert "INF-1" in report_prompt and "TRA-1" in report_prompt and "BAS-1" not in report_prompt
    assert be.calls[1]["schema"]["properties"]["verdict"]["enum"] == ["deterioration", "inconclusive"]
    sent = json.dumps([c["messages"] for c in be.calls], ensure_ascii=False)
    assert "A-0001-01" not in sent and "SYNTHETIC" in sent


def test_no_tool_calls_falls_back_to_all_evidence():
    inv, be = _run([[], GOOD_DET])
    assert inv.tool_selection_fallback and inv.gate.passed
    assert "BAS-1" in be.calls[1]["messages"][-1]["content"]


def test_gate_feedback_then_fix():
    inv, be = _run([["inflow_outflow_compare"], BAD_NUM, GOOD_DET])
    assert inv.gate.passed and inv.attempts == 2
    assert any("number 55" in f for f in inv.first_attempt_failures)
    assert "number 55" in be.calls[2]["messages"][-1]["content"]


def test_invalid_json_twice_is_downgraded():
    inv, _ = _run([["inflow_outflow_compare"], "not json {", "still not json"])
    assert inv.json_valid == [False, False] and not inv.gate.passed and inv.gate.downgraded
    assert inv.report.verdict == Verdict.INCONCLUSIVE


def test_cannot_escalate_verdict():
    inv, _ = _run([["inflow_outflow_compare"], GOOD_DET, GOOD_DET], evidence=B_CONTRACTION)
    assert not inv.gate.passed and inv.report.verdict == Verdict.INCONCLUSIVE
    assert any("differs from the deterministic diagnosis" in f for f in inv.gate.failures)


def test_abstention_allowed():
    abst = {"verdict": "inconclusive", "headline": "Evidence conflicts",
            "statements": [{"text": "Operating payments held up.", "kind": "fact", "evidence_ids": ["INF-2"]},
                           {"text": "Collections fell 38%.", "kind": "fact", "evidence_ids": ["INF-1"]},
                           {"text": "The reason is not known.", "kind": "unknown", "evidence_ids": []}],
            "next_investigation": "Ask for recent financial statements."}
    inv, _ = _run([[], abst])
    assert inv.gate.passed and inv.report.verdict == Verdict.INCONCLUSIVE


def test_arabic_report_numbers_are_checked():
    ok = dict(GOOD_DET, headline="تراجع محتمل في العلاقة",
              statements=[{"text": "انخفضت التحصيلات بنسبة ٣٨٪ بينما تغيرت المدفوعات التشغيلية ٢٫١٪ فقط.", "kind": "fact", "evidence_ids": ["INF-1"]}],
              next_investigation="مراجعة داخلية لجودة الخدمة قبل الاتصال")
    inv, be = _run([["inflow_outflow_compare"], ok], language="ar")
    assert inv.gate.passed, inv.first_attempt_failures
    assert "Arabic" in be.calls[1]["messages"][-1]["content"]
    bad = dict(ok, statements=[{"text": "انخفضت التحصيلات بنسبة ٥٥٪ و12 أسبوعاً.", "kind": "fact", "evidence_ids": ["INF-1"]}])
    inv2, _ = _run([["inflow_outflow_compare"], bad, bad], language="ar")
    assert not inv2.gate.passed and any("number 55" in f for f in inv2.first_attempt_failures)
    assert any("number 12" in f for f in inv2.first_attempt_failures)


def test_arabic_forbidden_claim_blocked():
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    r = Report(alert_id=a.alert_id, customer_id=a.customer_id, verdict=dx.verdict, confidence=dx.confidence, headline="تراجع",
               statements=[Statement(text="انتقل العميل إلى منافس.", kind="assumption", evidence_ids=["INF-1"])],
               missing_evidence=[], recommended_action_id="PB-DET-01", next_investigation="x", generated_by="llm")
    assert any("منافس" in f for f in check(r, dx, a))


@pytest.mark.parametrize("url", ["https://api.openai.com/v1", "http://example.com:11434", "http://10.0.0.5:11434"])
def test_non_local_endpoints_refused(url, monkeypatch):
    monkeypatch.delenv("WASHEEJ_LLM_ALLOWED_HOSTS", raising=False)
    with pytest.raises(BackendError):
        OllamaBackend(model="qwen3:4b", base_url=url)
    with pytest.raises(BackendError):
        OpenAICompatBackend(model="x", base_url=url)


def test_approved_internal_host_allowed_and_cloud_models_refused(monkeypatch):
    monkeypatch.setenv("WASHEEJ_LLM_ALLOWED_HOSTS", "10.0.0.5")
    OllamaBackend(model="qwen3:4b", base_url="http://10.0.0.5:11434")
    for m in ("gemma4:cloud", "qwen3.5:397b-cloud"):
        with pytest.raises(BackendError):
            OllamaBackend(model=m)


def test_unreachable_server_falls_back_to_template(small_ctx):
    be = OllamaBackend(model="qwen3:4b", base_url="http://127.0.0.1:9", timeout=2)   # nothing listens on port 9
    a = next(x for x in small_ctx.alerts)
    inv = investigate(small_ctx, a, mode="local", backend=be)
    assert inv.mode in ("template_fallback", "seasonal_precheck") and inv.gate.passed
    if inv.mode == "template_fallback":
        assert "unreachable" in inv.llm_error


def test_template_mode_makes_no_model_call(small_ctx):
    be = MockBackend([])
    for a in small_ctx.alerts[:5]:
        inv = investigate(small_ctx, a, mode="template", backend=be)
        assert inv.mode == "template" and inv.gate.passed
    assert be.calls == []

"""Phase E2: the hybrid Arabic note reader (rules first, the local model only where it matters, rules as fallback).
A fake backend stands in for the model: no network, no model."""
import json

import pytest

from washeej.team import arabic_hybrid as H
from washeej.team.arabic import classify


class FakeBackend:
    model = "fake-local"

    def __init__(self, reply=None, boom=False, bad_json=False):
        self.calls, self.reply, self.boom, self.bad_json = [], reply or {}, boom, bad_json

    def chat(self, messages, tools=None, schema=None, max_tokens=None):
        self.calls.append(messages)
        if self.boom:
            raise RuntimeError("model server down")
        class R:
            seconds = 0.01
            content = "not json" if self.bad_json else json.dumps({"intent": "inquiry", "sentiment": "neutral", "other_bank_reference": False} | self.reply)
        return R()


ROUTINE = "العميل يسأل عن خطوات إضافة مفوض جديد على الحساب الجاري."
EXIT = "بنوي ننقل حساباتنا لبنك آخر الشهر الجاي"
SERVICE = "فشل رفع ملف المدفوعات الجماعية ثلاث مرات والعميل متضايق."


def test_default_reader_is_the_rule_classifier(monkeypatch):
    monkeypatch.delenv("WASHEEJ_ARABIC_READER", raising=False)
    assert H.get_reader() is classify


def test_notes_the_rules_cannot_place_go_to_the_model_and_its_reading_is_used():
    be = FakeBackend({"intent": "external_offer", "sentiment": "negative", "other_bank_reference": True})
    r = H.HybridReader(be)
    out = r.read("المدير المالي يلمّح إلى أن شركة ثانية قدمت لهم شروطاً أفضل بكثير")     # rules find no cue
    assert len(be.calls) == 1 and out["intent"] == "external_offer" and out["source"] == "model"


def test_a_risk_reading_by_the_rules_is_double_checked_by_the_model_which_can_clear_it():
    be = FakeBackend({"intent": "inquiry"})
    out = H.HybridReader(be).read(EXIT)
    assert classify(EXIT)["intent"] == "exit_signal" and len(be.calls) == 1
    assert out["intent"] == "inquiry" and out["source"] == "model"


def test_notes_with_clear_non_risk_cues_are_not_sent_to_the_model():
    be = FakeBackend()
    out = H.HybridReader(be).read(SERVICE)
    assert be.calls == [] and out["source"] == "rules" and out["intent"] == "service_failure"


def test_model_failure_or_bad_output_falls_back_to_the_rules():
    for be in (FakeBackend(boom=True), FakeBackend(bad_json=True)):
        out = H.HybridReader(be).read(EXIT)
        assert out["source"] == "rules_fallback" and out["intent"] == classify(EXIT)["intent"]


def test_results_are_cached_per_text():
    be = FakeBackend()
    r = H.HybridReader(be)
    r.read(ROUTINE); r.read(ROUTINE); r.read(ROUTINE)
    assert len(be.calls) == 1 and r.stats()["model_calls"] == 1 and r.stats()["cache_hits"] == 2


def test_only_the_note_text_is_sent_to_the_model():
    be = FakeBackend()
    H.HybridReader(be).read(ROUTINE)
    roles = [(m["role"], m["content"]) for m in be.calls[0]]
    assert [r for r, _ in roles] == ["system", "user"] and roles[1][1] == ROUTINE


def test_reader_output_has_the_same_fields_as_the_rules():
    be = FakeBackend()
    out = H.HybridReader(be).read(ROUTINE)
    assert {"intent", "sentiment", "other_bank_reference", "cues"} <= set(out)
    assert set(classify(ROUTINE)) <= set(out)


def test_disk_cache_roundtrip(tmp_path):
    be = FakeBackend()
    r = H.HybridReader(be, cache_path=tmp_path / "c.json")
    r.read(ROUTINE); r.save()
    be2 = FakeBackend()
    r2 = H.HybridReader(be2, cache_path=tmp_path / "c.json")
    assert r2.read(ROUTINE)["intent"] == "inquiry" and be2.calls == []

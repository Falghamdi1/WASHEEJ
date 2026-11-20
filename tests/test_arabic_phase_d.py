"""Phase D: two general gaps in the rule-based Arabic classifier. SYNTHETIC text.

  1. a denial AFTER the cue ("he denied it", "no intention") was not recognised, so a reported question about moving
     payroll to another bank, answered "no", was read as an exit signal;
  2. cutting costs or staff ("تخفض ... التكاليف") matched the fee-negotiation cue "خفض".
True risk phrases must still be recognised, and the 48-phrase validation set must not get worse.
"""
import pandas as pd
import pytest

from washeej import config
from washeej.team.arabic import classify


@pytest.mark.parametrize("text", [
    "سألنا إن كانوا ينوون نقل الرواتب لبنك آخر فنفى ذلك وأكد استمرارهم معنا",
    "المدير المالي نفى أي نية لنقل الحساب إلى بنك آخر وقال إنهم مستمرون معنا",
    "العميل لا ينوي الانتقال إلى منافس ولا يوجد أي عرض يهمه",
])
def test_a_denied_move_is_not_an_exit_signal_or_other_bank_reference(text):
    r = classify(text)
    assert r["intent"] not in ("exit_signal", "external_offer") and r["other_bank_reference"] is False


@pytest.mark.parametrize("text", [
    "الإدارة تعيد هيكلة الأقسام وتخفض عدد الموظفين لتقليل التكاليف، ولا تغيير في البنوك.",
    "الشركة قررت خفض النفقات وإنهاء عقود بعض العمالة المؤقتة",
])
def test_cutting_costs_is_not_fee_negotiation(text):
    assert classify(text)["intent"] != "price_negotiation"


@pytest.mark.parametrize("text,intent", [
    ("المدير المالي ذكر أن بنكاً آخر عرض عليهم صرف الرواتب بلا رسوم", "external_offer"),
    ("يطلب خفض رسوم الحوالات لأنها أعلى من المتوسط", "price_negotiation"),
    ("العميل يطلب تخفيض رسوم نقاط البيع وإلا سينقل الأجهزة", "price_negotiation"),
    ("بنوي ننقل حساباتنا لبنك آخر الشهر الجاي", "exit_signal"),
    ("ذكر أن لديهم عرضاً أرخص من بنك ثانٍ ويريد المطابقة", "external_offer"),
])
def test_true_risk_phrases_are_still_recognised(text, intent):
    assert classify(text)["intent"] == intent


def test_validation_set_does_not_get_worse():
    v = pd.read_csv(config.ROOT / "eval" / "arabic" / "arabic_validation_v1.csv")
    v["other_bank_reference"] = v.other_bank_reference.astype(str).str.lower() == "true"
    pred = v.text.map(classify)
    assert (pred.map(lambda d: d["intent"]) == v.intent).mean() >= 0.958 - 1e-9
    assert (pred.map(lambda d: d["sentiment"]) == v.sentiment).mean() >= 1.0 - 1e-9
    assert (pred.map(lambda d: d["other_bank_reference"]) == v.other_bank_reference).mean() >= 1.0 - 1e-9

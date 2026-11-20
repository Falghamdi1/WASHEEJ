"""Arabic text handling for customer interactions. SYNTHETIC DATA.

Principles
  * the original text is never changed or translated; `normalise()` produces a separate matching form
  * classification is deterministic (lexicon + negation rules) so it is reproducible offline; the local
    open-weight model can be run on the same validation set for comparison (eval/arabic_eval.py)
  * outputs are categories with the cue words that triggered them, so an RM can see WHY
  * a reference to another bank is a flag, never a conclusion that the customer is leaving

Intents (one primary, priority order):
  exit_signal           wants to close / move accounts / clearance letter / settle early to leave
  external_offer        mentions an offer, price or rate from another bank or provider
  price_negotiation     asks to lower fees or rates, says fees are high
  service_failure       outage, failed or delayed transaction, unanswered request
  complaint             general dissatisfaction
  distress              own business under pressure: sales down, late receivables, rescheduling
  management_change     new CFO/CEO, signatories changed
  statement_request     long statements, product and fee listings (can precede a move; ambiguous)
  seasonal_explanation  customer explains a dip as seasonal / temporary
  expansion_positive    growth, new branch, contract award, satisfaction
  inquiry               neutral question or routine request
"""
from __future__ import annotations

import re
import unicodedata

_DIAC = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalise(text: str) -> str:
    """Matching form only: NFKC, no diacritics or tatweel, unified alef/yaa/taa marbuta, ASCII digits, lower-case Latin."""
    t = unicodedata.normalize("NFKC", str(text or ""))
    t = _DIAC.sub("", t).replace("ـ", "")
    t = re.sub("[إأآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return t.translate(_AR_DIGITS).lower()


def _n(words):
    return [normalise(w) for w in words]


OTHER_BANK = _n(["بنك آخر", "بنك اخر", "بنك ثاني", "بنك ثاني", "البنك الثاني", "بنوك أخرى", "بنك منافس", "منافس", "مزود آخر",
                 "مزوّد آخر", "مزود ثاني", "جهة أخرى", "بنك ثانٍ", "عند غيركم", "بنك غيركم", "البنوك الأخرى", "بنوك ثانية", "بنكاً آخر", "بنكا آخر", "other bank",
                 "another bank", "competitor"])
LEX = {
    "exit_signal": _n(["نقل حساب", "ينقل حساب", "سينقل", "بننقل", "نبي ننقل", "نقل الرواتب", "بدأ بنقل", "إغلاق الحساب", "اغلاق حساب",
                       "يقفل الحساب", "بنقفل", "خطاب مخالصة", "مخالصة", "سداد التمويل كامل", "السداد المبكر", "نسدد التمويل",
                       "تغيير البنك", "نغير البنك", "نترك البنك", "نطلع من البنك", "ننقل", "نقفل حساب", "نقفل الحساب", "نحول المبلغ",
                       "close the account", "move our accounts", "moving our accounts"]),
    "external_offer": _n(["عرض", "عروض", "عائد", "هامش", "أقل", "أعلى", "أرخص", "تسوية في نفس اليوم", "مجانا", "مجاناً", "offer"]),
    "price_negotiation": _n(["رسوم", "تخفيض", "خفض", "أسعار", "سعر", "مرتفعة", "مرتفع", "غالية", "غالي", "هامش", "mdr", "عائد", "fees"]),
    "service_failure": _n(["تعطل", "عطل", "تأخر", "تاخر", "تأخرت", "رفضت", "رُفضت", "فشل", "خطأ تقني", "لا يعمل", "ما يشتغل", "واقف",
                           "عدم الرد", "ما أحد رد", "ما أحد يرد", "ما يردون", "لا أحد يرد", "بدون أي تحديث", "بدون تحديث", "down", "error", "failed"]),
    "complaint": _n(["شكوى", "شكاوى", "شكاوي", "غاضب", "زعلان", "مستاء", "غير راض", "غير راضي", "سيئة", "سيء", "ما عاد", "مو راضي", "يفكر جدياً",
                     "يفكر جديا", "complaint"]),
    "distress": _n(["انخفاض في المبيعات", "انخفاض المبيعات", "تراجع المبيعات", "انخفضت", "تأخر في التحصيل", "تأخر مستحقات", "تأخر مستحقاته", "إعادة جدولة",
                    "اعادة جدوله", "ضائقة", "صعوبات مالية", "سيولة ضعيفة", "ما قدرنا نسدد", "تعثر"]),
    "management_change": _n(["مدير مالي جديد", "المدير المالي الجديد", "رئيس تنفيذي", "تعيين", "المفوضين", "تغيير إداري", "الإدارة الجديدة"]),
    "statement_request": _n(["كشف حساب", "كشوف حساب", "كشوف", "قائمة بكل المنتجات", "شهادة رصيد", "statement"]),
    "seasonal_explanation": _n(["موسمي", "موسم", "كالمعتاد", "كل صيف", "الانخفاض مؤقت", "بعد العيد", "رمضان", "الصيف", "يرجع طبيعي",
                                "العودة للمستوى الطبيعي"]),
    "expansion_positive": _n(["راض", "راضٍ", "راضي", "ممتاز", "شكرا", "شكراً", "التوسع", "فرع جديد", "ترسية", "مشروع جديد", "زيادة الحاجة",
                              "مستقرة", "سريع", "سرعة تنفيذ", "اهتمام", "اهتمامه"]),
}
STRONG_NEG = _n(["لا توجد", "لا يوجد", "لم يذكر", "ما ذكر", "بدون", "ليس", "ولا"])     # long range (40 chars)
WEAK_NEG = _n(["لا ", "لم ", "لن ", "ما ", "مو ", "غير "])                            # must sit right before the cue
# A denial anywhere in the sentence cancels a reported intention to move ("asked whether they would move payroll, he denied it").
# Phase D: before this, only a negation placed BEFORE the cue was recognised.
DENIAL = _n(["نفى", "نفي", "ينفي", "نفت", "نفوا", "ينفون", "لا نية", "لا نيه", "ولا نية", "ولا نيه", "ما عندنا نية", "ما عندنا نيه", "لا ينوي",
             "لا ينوون", "لا تنوي", "لا ينوى", "لا يخطط", "لا يخططون", "لا يفكر في الانتقال", "لا يفكرون في الانتقال", "أكد استمرار", "اكد استمرار",
             "يؤكد استمرار", "مستمرون معنا", "مستمرين معنا", "باقون معنا", "سيبقون معنا", "سيبقى معنا"])
# Cutting costs, staff or spending is not asking the bank for lower fees: 'خفض/تخفيض' only counts next to a fee or price word.
FEE_CONTEXT = _n(["رسوم", "سعر", "أسعار", "اسعار", "عائد", "هامش", "عمولة", "عمولات", "mdr", "fees", "تسعير"])
PRIORITY = ["exit_signal", "external_offer", "distress", "service_failure", "price_negotiation", "complaint", "management_change",
            "statement_request", "seasonal_explanation", "expansion_positive"]
NEG_INTENTS = {"exit_signal", "external_offer", "service_failure", "price_negotiation", "complaint", "distress"}


def _hits(t: str, words: list[str]) -> list[str]:
    out = []
    for w in words:
        i = t.find(w) if w else -1
        if i < 0:
            continue
        nxt = t[i + len(w):i + len(w) + 1]
        if w == normalise("منافس") and nxt == "ه":      # 'منافسة' = a tender, not a competitor
            continue
        out.append(w)
    return out


def _negated(t: str, cue: str) -> bool:
    """Negated reference, e.g. 'لا توجد مؤشرات على تعامل مع بنك آخر' (long range) or 'ما عندنا مشكلة' (adjacent).
    'إذا ما' (if not) is a condition, not a negation."""
    i = t.find(cue)
    long_w, short_w = t[max(0, i - 40):i], t[max(0, i - 6):i]
    if "اذا ما" in t[max(0, i - 40):i] and not any(n in long_w for n in STRONG_NEG):
        return False
    return any(n in long_w for n in STRONG_NEG) or any(short_w.endswith(n) or n in short_w for n in WEAK_NEG)


def classify(text: str) -> dict:
    t = normalise(text)
    cues = {k: [w for w in _hits(t, v) if not _negated(t, w)] for k, v in LEX.items()}
    ob = [w for w in _hits(t, OTHER_BANK) if not _negated(t, w)]
    if any(d in t for d in DENIAL):          # the move or offer was denied: no exit signal, no other-bank flag
        cues["exit_signal"], cues["external_offer"], ob = [], [], []
    if cues["price_negotiation"] and not any(f in t for f in FEE_CONTEXT):
        cues["price_negotiation"] = [w for w in cues["price_negotiation"] if w not in _n(["خفض", "تخفيض"])]
    # an offer only counts as external when another bank/provider is referenced
    if not ob:
        cues["external_offer"] = []
    # 'رسوم' inside an inquiry about fees is not a negotiation unless there is a comparison/ask to lower
    if cues["price_negotiation"] and not any(w in t for w in _n(["تخفيض", "خفض", "مرتفع", "غالي", "اعلى من السوق", "أعلى من السوق",
                                                                    "مطابقته", "رفع عائد", "مراجعة العائد", "زادت", "زاد", "يقارن"])):
        cues["price_negotiation"] = []
    if cues["seasonal_explanation"] and not any(w in t for w in _n(["انخفاض", "نشاط", "يقل", "تراجع", "المبيعات"])):
        cues["seasonal_explanation"] = []
    intent = next((k for k in PRIORITY if cues[k]), "inquiry")
    question = "؟" in text or normalise(text).startswith("هل") or " هل " in t
    if intent in NEG_INTENTS and not (intent == "external_offer" and question):
        sentiment = "negative"
    elif intent == "expansion_positive":
        sentiment = "positive"
    else:
        sentiment = "neutral"
    return {"intent": intent, "sentiment": sentiment, "other_bank_reference": bool(ob),
            "cues": sorted({w for v in cues.values() for w in v} | set(ob))}


# ------------------------------------------------------------------------------------------ local LLM
LLM_SCHEMA = {"type": "object", "properties": {
    "intent": {"type": "string", "enum": ["exit_signal", "external_offer", "price_negotiation", "service_failure", "complaint", "distress",
                                          "management_change", "statement_request", "seasonal_explanation", "expansion_positive", "inquiry"]},
    "sentiment": {"type": "string", "enum": ["negative", "neutral", "positive"]},
    "other_bank_reference": {"type": "boolean"}}, "required": ["intent", "sentiment", "other_bank_reference"]}

LLM_SYSTEM = ("You classify one Arabic message or note from a corporate banking customer interaction. Data is SYNTHETIC. "
              "Return JSON only. intent (pick the single most important): exit_signal = wants to close or move accounts, payroll or "
              "financing away, or requests a clearance letter to settle early; external_offer = cites an offer, rate or price from "
              "another bank or provider; price_negotiation = asks to lower fees or rates; service_failure = outage, failed or delayed "
              "transaction, unanswered request; complaint = other dissatisfaction; distress = the customer's own business is under "
              "financial pressure; management_change = new executives or signatories; statement_request = long statements or "
              "product/fee lists; seasonal_explanation = the customer explains a dip as seasonal or temporary; expansion_positive = "
              "growth, satisfaction, contract award; inquiry = neutral question or routine request. other_bank_reference = true "
              "only if another bank or provider is referenced and not negated.")


def llm_classify(text: str, backend) -> dict:
    import json
    res = backend.chat([{"role": "system", "content": LLM_SYSTEM}, {"role": "user", "content": text}], schema=LLM_SCHEMA, max_tokens=200)
    d = json.loads(res.content)
    return {"intent": d["intent"], "sentiment": d["sentiment"], "other_bank_reference": bool(d["other_bank_reference"]),
            "seconds": res.seconds}


# ------------------------------------------------------------------------------------------------ renewal notes (detection loop, iteration 2)
RENEW_CUES = _n(["جدد", "تجديد", "تمديد"])                     # renewed / renewal / extension (diacritics are removed by normalise)
FACILITY_WORDS = _n(["التسهيل", "تسهيل", "تسهيلات", "التمويل", "تمويل", "الائتماني", "الحد التمويلي", "الخط الائتماني"])
RENEW_NEGATORS = _n(["لن ", "لا ", "لم ", "ما ", "رفض", "يرفض", "عدم", "بدون", "بلا", "مو "])


def mentions_renewal(text: str) -> bool:
    """True if the note records that a facility was renewed or extended: a renewal word next to a facility word, not negated
    ('will not renew', 'refused the renewal', 'no intention to renew'). General Arabic; deterministic."""
    t = normalise(text)
    if not t or not any(f in t for f in FACILITY_WORDS):
        return False
    for cue in RENEW_CUES:
        start = 0
        while True:
            i = t.find(cue, start)
            if i < 0:
                break
            before = t[max(0, i - 14):i]
            if not any(n in before for n in RENEW_NEGATORS):
                return True
            start = i + 1
    return False

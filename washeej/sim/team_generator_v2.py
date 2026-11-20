"""Synthetic generator v2 for the team's approved workbook schema. SYNTHETIC DATA; every company is fictional.

  python -m washeej.sim.team_generator_v2 team_v2_dev --seed 2001
  python -m washeej.sim.team_generator_v2 team_v2_dev --seed 2001 --explain CL-20007

Why v2 exists (Phase C; the measured v1 weaknesses are in deliverables/phase_c/01_Realism.md)
  * v1 noise was 5-8x calmer than every real monthly series available (median monthly log-change spread 0.10 against
    0.56-0.78 in the Berka and UCI panels), had no big single-month drops, and never closed a product for an ordinary reason;
  * about 43% of v1 customers were declining and every scenario had the same strength and shape;
  * customer ids were ordered by scenario.

What v2 changes (v1 is untouched; tests/test_generator_v2.py hashes it)
  Realism   per-customer volatility (lognormal, sector and size multipliers), AR(1) noise, one-month shocks that revert,
            drifting balances, heterogeneous failure rates, integer headcount that wanders, benign dpd and utilisation
            spikes, benign product closures and openings, multi-bank customers with high steady transfers,
            ids shuffled so they say nothing about the scenario.
  Calendar  Ramadan and Eid (as v1), plus Hajj month, back-to-school, quarter-end invoicing, summer lull, year-end,
            quarterly VAT and an annual Zakat outflow, Eid and year-end payroll bonus. These are GENERATOR ASSUMPTIONS.
  Declines  S01-S08 as v1 plus S15 (distress + leakage) and S16 (payroll move + price pressure), each with a strength
            (subtle, medium, strong), a ramp of 2-6 months and jitter; subtle versions are partial moves, not exits.
  Harmless  L01-L11 plus S10/S12/S13: lumpy project payments, a one-off inflow, growth that settles, a surge that
  look-     normalises, cost-cutting layoffs, a treasury sweep change, late government payments, a dormant product
  alikes    closing, a very noisy customer, resolved complaints, a temporary disruption, amplified seasonality,
            channel shift, a feed gap.
  Mix       declining share is a parameter (default 8%, the Berka base rate; an assumption, not an STC Bank figure).
  Text      Arabic interaction texts composed from many sentences, openers and closers, with benign look-alikes of the
            risk phrases (an unrelated mention of another bank, a negated intention to move, an annual audit statement).
  Noise     two regimes: "moderate" (median monthly log-change spread about 0.20) and "high" (about 0.35). The real
            panels are not corporate bank inflows, so neither level is claimed to be right for STC Bank; evaluation
            reports both.

Hidden truth: the standard hidden files plus hidden/v2_extra_hidden.parquet (strength, ramp, mechanism, group).
Detection, diagnosis and agent code never import this module or read that file.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from washeej import config
from washeej.calendar import _hijri
from washeej.sim import team_generator as TG        # shared constants and the workbook writer; v1 is not modified

MONTHS = TG.MONTHS
T = len(MONTHS)
DECLINE_IDS = ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16")
DECLINE_WEIGHT = {**{s: 1.0 for s in DECLINE_IDS}, "S15": 0.7, "S16": 0.7}
LOOKALIKE_IDS = ("S10", "S12", "S13", "L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10", "L11")
LOOKALIKE_WEIGHT = {**{s: 1.0 for s in LOOKALIKE_IDS}, "S10": 1.6}
MECHANISM = {
    "S01": "payroll migration", "S02": "liquidity leakage", "S03": "collections diversion", "S04": "refinancing",
    "S05": "service dissatisfaction", "S06": "price sensitivity", "S07": "silent withdrawal", "S08": "management change",
    "S09": "financial distress", "S10": "amplified seasonality", "S11": "stable", "S12": "channel shift", "S13": "feed gap",
    "S14": "warning then recovery", "S15": "distress plus leakage", "S16": "payroll move plus price pressure",
    "L01": "lumpy project payments", "L02": "one-off inflow", "L03": "growth then settles", "L04": "surge then normalises",
    "L05": "cost-cutting layoffs", "L06": "treasury sweep change", "L07": "late government payment",
    "L08": "dormant product closed", "L09": "very noisy customer", "L10": "resolved complaints", "L11": "temporary disruption",
    "L12": "facility closed and reopened (renewal)", "L13": "change of main payer", "L14": "payroll frequency change",
    "L15": "supplier change",
    "L16": "healthy contraction (shrinking firm, no distress)", "L17": "payroll split across banks",
}
LOOKALIKE_EXT = ("L12", "L13", "L14", "L15")
LOOKALIKE_STRESS = ("L16", "L17")          # early-detection experiment E2; only with V2Config.stress


def _lookalike_weights(cfg) -> dict:
    return {**LOOKALIKE_WEIGHT, **({s: 1.0 for s in LOOKALIKE_EXT} if cfg.extended_lookalikes else {}),
            **({s: 2.0 for s in LOOKALIKE_STRESS} if cfg.stress else {})}
NOISE_SIGMA = {"moderate": 0.17, "high": 0.30}      # median stationary sd of log money-in; log-change spread is about 1.2x this
SECTOR_VOL = {"مقاولات": 1.8, "عقار": 1.3, "لوجستيات": 1.25, "تجارة جملة": 1.25, "تقنية": 1.1, "أغذية ومطاعم": 1.0,
              "تجزئة": 0.9, "صناعة": 0.9, "صحة": 0.8}
SEG_VOL = (1.3, 1.1, 0.9, 0.7)
PRODUCT_AR = {"CASA": "حساب جارٍ", "PAYROLL": "الرواتب (مدد/WPS)", "POS": "نقاط البيع", "ECOM": "بوابة الدفع الإلكتروني",
              "WCF": "تمويل رأس مال عامل", "CARD": "بطاقة شركات"}


@dataclass(frozen=True)
class V2Config:
    n_customers: int = 1000
    decline_share: float = 0.08        # ASSUMPTION: Berka base rate of declining accounts (docs/VALIDATION.md); not an STC Bank figure
    distress_share: float = 0.02       # S09
    recovery_share: float = 0.01       # S14
    lookalike_share: float = 0.30      # S10, S12, S13 and L01-L11, split by LOOKALIKE_WEIGHT
    noise_regime: str = "moderate"     # "moderate" or "high"
    multibank_share: float = 0.15
    p_benign_card_closure: float = 0.07
    p_benign_ecom_opening: float = 0.08
    p_benign_dpd: float = 0.05
    p_background_event: float = 0.22
    # Detection loop: four more harmless look-alikes (facility renewal, payer change, payroll-frequency change, supplier
    # change). Off by default so every earlier dataset stays reproducible byte for byte.
    extended_lookalikes: bool = False
    # Early-detection experiments E1 and E2 (deliverables/early_detection_impl/00_Protocol.md). Off by default, and when off
    # no random number is drawn differently, so every earlier dataset stays reproducible byte for byte.
    #   E1  every customer that is not declining also writes risk, price and complaint notes at stated base rates, using the
    #       same texts as the declining customers (a note carries no wording advantage);
    #   E2  two more harmless look-alikes: L16 a shrinking business without distress, L17 payroll split across banks.
    stress: bool = False


# ============================================================================================ calendar
def _calendar() -> dict:
    ram, post, hajj, eid = [], [], [], []
    for m in MONTHS:
        days = pd.date_range(m, m + pd.offsets.MonthEnd(0))
        h = [_hijri(d.year, d.month, d.day) for d in days]
        ram.append(sum(x == 9 for x, _ in h) / len(h))
        post.append(sum(x == 10 and dd > 5 for x, dd in h) / len(h))
        hajj.append(sum(x == 12 for x, _ in h) / len(h))
        eid.append(float(any(x == 10 and dd == 1 for x, dd in h)))
    mm = np.array([m.month for m in MONTHS])
    return dict(ram=np.array(ram), post=np.array(post), hajj=np.array(hajj), eid=np.array(eid), month=mm,
                summer=np.isin(mm, (6, 7, 8)).astype(float), qend=np.isin(mm, (3, 6, 9, 12)).astype(float),
                school=np.isin(mm, (8, 9)).astype(float), dec=(mm == 12).astype(float),
                vat=np.isin(mm, (1, 4, 7, 10)).astype(float), zakat=(mm == 4).astype(float))


CAL = _calendar()


def _seasonal(sector: str, amp: float) -> np.ndarray:
    f = np.ones(T)
    if sector in ("تجزئة", "أغذية ومطاعم"):
        f *= 1 + amp * (0.18 * CAL["ram"] - 0.16 * CAL["post"])
    if sector == "تجزئة":
        f *= 1 + 0.08 * amp * CAL["school"]
    if sector == "أغذية ومطاعم":
        f *= 1 + 0.06 * amp * CAL["hajj"]
    if sector == "مقاولات":
        f *= (1 - 0.12 * amp * CAL["summer"]) * (1 + 0.06 * amp * CAL["qend"])
    if sector == "لوجستيات":
        f *= 1 + 0.05 * CAL["dec"] + 0.08 * amp * CAL["hajj"]
    if sector in ("صناعة", "تجارة جملة"):
        f *= (1 + 0.05 * CAL["dec"]) * (1 - 0.04 * amp * CAL["ram"])
    if sector == "صحة":
        f *= 1 - 0.05 * amp * CAL["summer"]
    if sector == "عقار":
        f *= 1 + 0.06 * amp * CAL["qend"]
    return f


# ============================================================================================ Arabic text
# Sentences are written for this generator, separately from the team workbook's templates, from v1's TEXTS and from
# eval/arabic/arabic_validation_v1.csv. Each kind has several event-type/sentence pairs; composition adds an opener
# and a closer, so the same idea appears in many different wordings. Benign look-alikes of risk phrases are included.
OPEN = ["", "", "", "خلال الزيارة: ", "اتصل المحاسب وقال: ", "ملاحظة مدير العلاقة: ", "عبر مركز الاتصال: ", "في اجتماع المتابعة: "]
CLOSE = ["", "", "", " وتمت المتابعة مع الفريق المعني.", " والعميل ينتظر الرد.", " وسُجلت الملاحظة في النظام.", " (متابعة أولى)", " ولا يوجد موعد محدد."]
TXT: dict[str, list[tuple[str, str]]] = {
    "routine": [("استفسار", "العميل يسأل عن خطوات إضافة مفوض جديد على الحساب الجاري."),
                ("استفسار", "طلب توضيح لمدة تنفيذ الحوالات الدولية يوم الخميس."),
                ("اجتماع", "زيارة دورية لمكتب العميل ولا توجد ملاحظات تُذكر."),
                ("استفسار", "المحاسب يريد معرفة طريقة تحميل كشف الحساب بصيغة إكسل."),
                ("اجتماع", "مراجعة هادئة للباقة الحالية والعميل مرتاح للخدمة."),
                ("استفسار", "سؤال عن حد التحويل اليومي في بوابة الأعمال ومتى يُرفع.")],
    "positive": [("اجتماع", "العميل شاكر على سرعة الرد ويخطط لافتتاح فرع ثانٍ قريباً."),
                 ("ترسية عقد", "رسا على الشركة عقد توريد جديد لمدة سنتين ومتوقع زيادة في المبالغ الواردة."),
                 ("اجتماع", "العميل أبدى رضاه عن التطبيق الجديد وطلب تدريب لفريقه المالي."),
                 ("ترسية عقد", "فازت الشركة بمناقصة جزئية وتحتاج رفع سقف خطاب الضمان.")],
    "minor_complaint": [("شكوى", "تأخر وصول رمز التحقق عند الدخول صباح اليوم وانحل بعد دقائق."),
                        ("شكوى", "ملاحظة على بطء الصفحة وقت الذروة، ولم يتأثر أي تنفيذ."),
                        ("شكوى", "العميل ما استلم الإشعار على الجوال لكن العملية تمت بنجاح.")],
    "benign_other_bank": [("اجتماع", "العميل يتعامل مع بنك آخر في التمويل فقط ومرتاح لوضع الحسابات عندنا."),
                          ("اجتماع", "ذكر أن لديهم حساباً قديماً في بنك ثانٍ للقروض ولا نية لأي تغيير."),
                          ("استفسار", "المحاسب يسأل إن كان بالإمكان ربط حسابهم في البنك الآخر بالتقارير الموحدة.")],
    "negation": [("اجتماع", "سألنا إن كانوا ينوون نقل الرواتب لبنك آخر فنفى ذلك وأكد استمرارهم معنا."),
                 ("اجتماع", "العميل قال إنه لا يفكر في الانتقال ولا يوجد أي عرض منافس يهمه.")],
    "audit_statement": [("طلب كشف حساب طويل", "طلب كشف حساب مختوم لآخر سنة لغرض مراجعة المدقق الخارجي."),
                        ("طلب كشف حساب طويل", "المدقق يحتاج كشوف ثلاث سنوات مع تفاصيل الرسوم لإقفال الحسابات.")],
    "expansion": [("اجتماع", "الشركة تدرس التوسع في منطقة جديدة وتطلب مقترحاً للباقة المناسبة."),
                  ("استفسار", "العميل مهتم بخدمة تحصيل الفواتير الإلكترونية لعملائه.")],
    "payroll_offer": [("ذكر عرض منافس", "المدير المالي ذكر أن بنكاً آخر عرض عليهم صرف الرواتب بلا رسوم وجربوا تحويل مجموعة موظفين."),
                      ("ذكر عرض منافس", "قالوا عندهم عرض رواتب من بنك ثاني وأرخص ويبون يقارنون."),
                      ("اجتماع", "الشؤون المالية تنقل جزءاً من ملف الرواتب تجريبياً لجهة أخرى وتنتظر النتيجة.")],
    "deposit_rate": [("تفاوض على الأسعار", "العميل يطلب عائد أعلى على الودائع لأن السوق يعطي أكثر."),
                     ("تفاوض على الأسعار", "طلب مراجعة عائد المرابحة قبل نهاية الشهر وإلا سيحول جزءاً من السيولة."),
                     ("تفاوض على الأسعار", "مقارنة عوائد الودائع مع عرض وصلهم من مصرف آخر.")],
    "statement": [("طلب كشف حساب طويل", "طلب كشوف الحساب لآخر ١٨ شهراً مع تفاصيل الرسوم بدون سبب واضح."),
                  ("طلب كشف حساب طويل", "ألحّ العميل على كشف مختوم لسنتين ولم يذكر الغرض.")],
    "mdr": [("تفاوض على الأسعار", "التاجر يشتكي من نسبة رسوم نقاط البيع ويقول إن مزوداً ثانياً يعطيه أقل وتسوية أسرع."),
            ("تفاوض على الأسعار", "يريد تخفيض رسوم الأجهزة وإلا سيجرب مزوداً آخر في فروعه.")],
    "credit_inquiry": [("استعلام ائتماني من بنك آخر", "ظهر في سمة استعلام ائتماني جديد على الشركة من جهة تمويل ثانية."),
                       ("استعلام ائتماني من بنك آخر", "تنبيه من الاستعلام الائتماني: طلب تمويل قدّمته الشركة لدى مصرف آخر.")],
    "clearance": [("طلب خطاب مخالصة", "طلب خطاب مخالصة لسداد التمويل كاملاً قبل موعده."),
                  ("طلب خطاب مخالصة", "العميل سدد المتبقي من التسهيل ويريد المخالصة اليوم.")],
    "service_fail": [("تعطل خدمة", "فشل رفع ملف المدفوعات الجماعية ثلاث مرات والعميل متضايق."),
                     ("شكوى", "حوالة المورد تأخرت أسبوعاً ولا أحد يعطيهم جواباً."),
                     ("شكوى", "العميل يقول إن نفس المشكلة تتكرر كل شهر ولا يوجد حل."),
                     ("تعطل خدمة", "البوابة توقفت وقت صرف الرواتب واضطروا يأجلون الصرف.")],
    "price": [("تفاوض على الأسعار", "يطلب خفض رسوم الحوالات لأنها أعلى من المتوسط."),
              ("ذكر عرض منافس", "أرسل العميل عرضاً مكتوباً من بنك آخر ويريد أن نطابقه."),
              ("تفاوض على الأسعار", "رسوم الخدمة مرتفعة بحسب رأيه ويلمّح لمقارنتنا بغيرنا.")],
    "users_removed": [("إلغاء مستخدم", "طلب إلغاء صلاحيات مستخدمَين من البوابة بلا تبرير."),
                      ("إلغاء مستخدم", "العميل أوقف أحد المستخدمين النشطين وخفّض الصلاحيات.")],
    "mgmt": [("تغيير إداري", "تم تعيين مدير مالي جديد قادم من شركة منافسة في السوق."),
             ("تغيير المفوضين", "تحديث المفوضين بالتوقيع بعد تغيير في مجلس الإدارة."),
             ("تغيير إداري", "رئيس مجلس الإدارة الجديد يطلب مراجعة جميع العلاقات المصرفية.")],
    "distress": [("استفسار", "يسأل العميل عن تأجيل قسطين بسبب تأخر مستحقاته من المشاريع."),
                 ("اجتماع", "المبيعات نازلة هذا الربع والشركة تقلل المصاريف وما عندهم تعامل مع بنك آخر."),
                 ("استفسار", "طلب جدولة جزء من التمويل لأن السيولة ضعيفة هذه الفترة.")],
    "seasonal": [("اجتماع", "العميل قال إن الانخفاض موسمي بعد رمضان والعيد كالعادة ويرجع الشهر القادم."),
                 ("اجتماع", "الركود الصيفي معتاد عندهم كل سنة والطلبات تعود في سبتمبر.")],
    "ecom": [("استفسار", "يريد ربط المتجر الإلكتروني ببوابة الدفع وزيادة الحد اليومي."),
             ("اجتماع", "الشركة تنقل مبيعاتها للمتجر الإلكتروني وتقلل المحلات.")],
    "recovery_meeting": [("اجتماع", "اجتماع مع مدير العلاقة لمراجعة باقة الرواتب، والعميل وافق على البقاء.")],
    "late_gov": [("استفسار", "العميل ينتظر صرف مستحقات من جهة حكومية تأخرت عن موعدها بأسابيع."),
                 ("اجتماع", "المقاول يقول إن المستخلص لم يُصرف بعد والتأخير من الجهة المالكة للمشروع.")],
    "costcut": [("اجتماع", "الإدارة تعيد هيكلة الأقسام وتخفض عدد الموظفين لتقليل التكاليف، ولا تغيير في البنوك."),
                ("اجتماع", "قررت الشركة إنهاء عقود بعض العمالة المؤقتة بعد انتهاء المشروع.")],
    "treasury": [("استفسار", "المدير المالي يوضح أن التحويلات لحسابهم الآخر هي سياسة خزينة جديدة لتوزيع السيولة."),
                 ("اجتماع", "ناقشنا ترتيب الأرصدة بين الحسابات وهم يفضلون الاحتفاظ بجزء عند البنك الآخر.")],
    "disruption": [("اجتماع", "توقف المصنع مؤقتاً للصيانة وتأخرت الشحنات، والعودة المتوقعة الشهر القادم."),
                   ("استفسار", "تعطلت عمليات التوريد بسبب إغلاق الطريق وسيعوضون خلال أسابيع.")],
    "project_gap": [("استفسار", "بين مشروعين حالياً وينتظرون ترسية جديدة، والمبالغ الواردة متقطعة.")],
    "facility_renewal": [("اجتماع", "العميل جدّد التسهيل بشروط جديدة وأُغلق العقد القديم، والتوقيع تم هذا الأسبوع."),
                         ("استفسار", "سؤال عن موعد تفعيل التسهيل المجدد بعد إغلاق العقد السابق.")],
    "payer_change": [("استفسار", "أحد العملاء الرئيسيين غيّر جهة السداد ونتولى مطابقة الفواتير مع الشركة الجديدة."),
                     ("اجتماع", "العميل يوضح أن مشتري كبير انتقل لشركة شقيقة وسيتأخر ورود دفعاتهم قليلاً.")],
    "payroll_freq": [("استفسار", "الشركة تغيّر دورة صرف الرواتب من نصف شهرية إلى شهرية ابتداءً من هذا الشهر."),
                     ("استفسار", "سؤال عن جدولة ملف الرواتب بعد توحيد الدورة، ولا تغيير في عدد الموظفين.")],
    "supplier_change": [("اجتماع", "الشركة تنقل جزءاً من مشترياتها إلى مورد جديد وتؤجل بعض الدفعات هذا الشهر."),
                        ("استفسار", "العميل يسأل عن ترتيب دفعة مقدمة لمورد جديد بعد تغيير المورد الرئيسي.")],
}
NEGATIVE = {"service_fail", "price", "mdr", "payroll_offer", "deposit_rate", "clearance", "distress", "minor_complaint", "late_gov"}
POSITIVE = {"positive", "recovery_meeting", "expansion"}
CHANNELS = ["مركز الاتصال", "التطبيق", "بوابة الأعمال", "البريد", "اجتماع مدير العلاقة", "مصدر خارجي"]


def compose(kind: str, rng: np.random.Generator) -> tuple[str, str]:
    etype, s = TXT[kind][rng.integers(len(TXT[kind]))]
    return etype, f"{OPEN[rng.integers(len(OPEN))]}{s}{CLOSE[rng.integers(len(CLOSE))]}"


# ============================================================================================ one customer
@dataclass
class Cust:
    cid: str
    scenario: str
    group: str
    sector: str
    seg: int
    onset: int | None
    m: float = 0.0
    strength: str = ""
    ramp: int = 0
    rows: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)
    flags: dict = field(default_factory=dict)


def _strength(rng) -> tuple[str, float]:
    k = rng.choice(["subtle", "medium", "strong"], p=[0.30, 0.30, 0.40])
    lo, hi = {"subtle": (0.35, 0.55), "medium": (0.55, 0.80), "strong": (0.80, 1.0)}[k]
    return str(k), float(rng.uniform(lo, hi))


def _simulate(c: Cust, rng: np.random.Generator, cfg: V2Config) -> None:
    s, seg, sector = c.scenario, c.seg, c.sector
    (e_lo, e_hi), inflow_med, users0 = TG.SEG[seg]
    emp = int(rng.integers(e_lo, e_hi + 1))
    base = inflow_med * float(rng.lognormal(0, 0.45))
    o, m, L = c.onset, c.m, max(c.ramp, 2)
    kk = np.arange(T) - (o if o is not None else 10_000)
    forced_pay = s in ("S01", "S08", "S14", "S16", "L05", "L14", "L16", "L17")
    has_pos = s in ("S03", "S12") or (sector in ("تجزئة", "أغذية ومطاعم", "صحة") and rng.random() < 0.8) or rng.random() < 0.1
    has_ecom = s == "S12" or (has_pos and rng.random() < 0.35) or (sector == "تقنية" and rng.random() < 0.6)
    has_pay = forced_pay or rng.random() < 0.85
    has_wcf = s in ("S04", "S09", "S15", "L12") or rng.random() < 0.45
    has_card = s == "L08" or rng.random() < 0.4
    multibank = bool(rng.random() < cfg.multibank_share)
    c.flags["multibank"] = multibank

    def ramp(start, end):
        r = np.clip((kk - start + 1) / (end - start + 1), 0, 1)
        j = rng.normal(0, 0.05, T) * ((r > 0) & (r < 1))
        return np.clip(r + j, 0, 1)

    # ------------------------------------------------------------------ baseline behaviour with realistic noise
    sigma = min(NOISE_SIGMA[cfg.noise_regime] * float(rng.lognormal(0, 0.45)) * SECTOR_VOL[sector] * SEG_VOL[seg], 0.65)
    if s == "L09":
        sigma = min(sigma * 1.8, 0.8)
    phi = float(rng.uniform(0.15, 0.55))
    e = np.zeros(T)
    e[0] = rng.normal(0, sigma)
    for t in range(1, T):
        e[t] = phi * e[t - 1] + np.sqrt(1 - phi * phi) * sigma * rng.normal()
    shock = np.where(rng.random(T) < 0.04, rng.normal(0, 0.35, T), 0.0)
    amp = float(rng.lognormal(0, 0.35)) * (float(rng.uniform(1.6, 2.4)) if s == "S10" else 1.0)
    trend = np.exp(np.cumsum(rng.normal(float(rng.normal(0.003, 0.004)), 0.012, T)))
    inflow = base * _seasonal(sector, amp) * trend * np.exp(e + shock)
    if s == "L01":
        inflow *= rng.gamma(3.0, 1 / 3.0, T)
    pos_share = rng.uniform(0.3, 0.7) if has_pos else 0.0
    eco_share = rng.uniform(0.05, 0.2) if has_ecom else 0.0
    pos = inflow * pos_share * np.exp(rng.normal(0, 0.06, T))
    eco = inflow * eco_share * np.exp(rng.normal(0, 0.10, T))
    if not has_ecom and rng.random() < cfg.p_benign_ecom_opening and s not in ("S12",):     # an ordinary new e-commerce product
        t0 = int(rng.integers(5, 18))
        has_ecom = True
        eco_share = rng.uniform(0.03, 0.10)
        eco = inflow * eco_share * np.clip((np.arange(T) - t0 + 1) / 3, 0, 1)
        c.flags["ecom_opening"] = t0
    terms = np.full(T, max(1, int(round(emp / 12))) if has_pos else 0, dtype=float)
    if has_pos:
        terms = np.maximum(terms + np.where(rng.random(T) < 0.05, rng.choice([-1, 1], T), 0).cumsum(), 1)
    headcount = np.round(emp * rng.uniform(0.85, 1.0) * np.exp(np.cumsum(rng.normal(0, 0.012, T)))) if has_pay else np.zeros(T)
    pe = headcount.astype(float)
    salary = rng.uniform(5_000, 11_000) * np.exp(np.arange(T) * 0.0015)
    own_share = float(np.clip(rng.lognormal(np.log(0.015), 0.7), 0.002, 0.12)) * (4.0 if multibank else 1.0)
    own = inflow * own_share * np.exp(rng.normal(0, 0.4, T))
    limit = base * rng.uniform(1.0, 2.0) if has_wcf else 0.0
    util = np.clip(rng.uniform(0.35, 0.7) + np.cumsum(rng.normal(0, 0.02, T)) * 0.5 + rng.normal(0, 0.05, T), 0, 0.99) if has_wcf else np.zeros(T)
    if has_wcf and rng.random() < 0.03 * T / 12:
        util[int(rng.integers(0, T))] = 0.93                          # a one-month draw on the limit
    dpd = np.zeros(T)
    if has_wcf and rng.random() < cfg.p_benign_dpd:                     # one late payment, cleared the next month
        dpd[int(rng.integers(2, T - 1))] = float(rng.integers(5, 26))
    users = np.full(T, float(users0))
    for t in range(1, T):
        users[t] = max(1.0, users[t - 1] + (rng.choice([-1, 1]) if rng.random() < 0.03 else 0))
    logins = users * rng.uniform(10, 20) * np.exp(rng.normal(0, 0.15, T))
    lam = float(rng.gamma(2.0, 0.5)) + 0.2
    failed = rng.poisson(lam, T).astype(float)
    if rng.random() < 0.10:
        failed[int(rng.integers(0, T))] += rng.poisson(4)
    bal_ratio = rng.uniform(0.3, 0.6)
    bal_noise = np.exp(np.cumsum(rng.normal(0, 0.05, T)) * 0.6 + rng.normal(0, 0.12, T))
    bal_mult = np.ones(T)
    act = np.ones(T)
    pay_mult, out_mult = np.ones(T), np.ones(T)      # only the extended look-alikes change these
    closures, ev_plan, reopens = [], [], []
    c.trace.append(f"2 profile: sector {sector}, segment {TG.SEG_AR[seg]}, {emp} employees, usual money in about SAR {base:,.0f}; "
                   f"noise sigma {sigma:.2f} (regime {cfg.noise_regime}), AR phi {phi:.2f}{', multi-bank' if multibank else ''}")

    # ------------------------------------------------------------------ scenario
    def ev(kind, t, p):
        ev_plan.append((kind, t, float(np.clip(p, 0, 1))))
    a_final = float(np.clip(1 - m, 0.03, 1.0)) if c.group == "decline" else 1.0
    if s == "S01":
        pe *= 1 - m * ramp(-L, 0)
        if m >= 0.8:
            closures.append(("PAYROLL", o + 1))
        ev("payroll_offer", o - 2, 0.45 + 0.4 * m)
    elif s == "S02":
        own += inflow * (0.08 + 0.30 * m) * ramp(-(L - 1), 0)
        bal_mult *= 1 - (0.25 + 0.45 * m) * ramp(-L, 0)
        ev("deposit_rate", o - 2, 0.6); ev("statement", o - 1, 0.5)
    elif s == "S03":
        f = 1 - m * ramp(-L, 0)
        inflow = inflow - (pos + eco) * (1 - f)
        pos, eco, terms = pos * f, eco * f, np.round(terms * f)
        if m >= 0.9:
            closures.append(("POS", o))
        ev("mdr", o - 2, 0.6)
    elif s == "S04":
        util = util * (1 - (0.5 + 0.5 * m) * ramp(-2, 0))
        if m >= 0.65:
            closures.append(("WCF", o))
        ev("credit_inquiry", o - 1, 0.5 + 0.3 * m); ev("clearance", o, 0.9 if m >= 0.65 else 0.3)
    elif s == "S05":
        failed = failed + (1 + 3 * m) * ramp(-5, -4)
        act = np.where(kk >= 2, a_final, np.where(kk >= 0, (1 + a_final) / 2, 1.0))
        for k_, p_ in ((4, 1.0), (3, 0.9), (2, 0.9), (1, 0.7)):
            ev("service_fail", o - k_, p_ * (0.6 + 0.4 * m))
    elif s == "S06":
        act = np.where(kk >= 2, a_final, np.where(kk >= 0, (1 + a_final) / 2, 1.0))
        ev("price", o - 2, 0.55 + 0.45 * m); ev("price", o - 1, 0.5 + 0.3 * m)
    elif s == "S07":
        K = L + 1
        act = np.where(kk >= 2, a_final, np.clip(1 - (1 - a_final) / (K + 2) * (kk + K), a_final, 1.0))
        logins = logins * np.where(kk >= -K, np.clip(1 - 0.9 * m / (K + 2) * (kk + K), 0.05, 1.0), 1.0)
        if m >= 0.55:
            users = np.where(kk >= -2, np.ceil(users / 2), users)
        ev("users_removed", o - 2, 0.5 + 0.4 * m)
    elif s == "S08":
        pe *= 1 - m * ramp(-L, 0)
        own += inflow * 0.12 * m * ramp(-L, 0)
        act = np.where(kk >= 0, 1 - 0.5 * m, 1.0)
        if m >= 0.8:
            closures.append(("PAYROLL", o + 1))
        ev("mgmt", o - 4, 1.0); ev("mgmt", o - 3, 0.8); ev("statement", o - 1, 0.6)
    elif s == "S15":
        inflow = inflow * (1 - 0.4 * m * ramp(-L - 1, 1))
        own += inflow * (0.1 + 0.2 * m) * ramp(-L, 0)
        if m >= 0.55:
            dpd = np.maximum(dpd, np.where(kk >= -2, np.clip(30 + 25 * (kk + 2), 0, 120), 0).astype(float))
        ev("distress", o - 1, 0.9); ev("deposit_rate", o - 2, 0.6); ev("statement", o - 1, 0.5)
    elif s == "S16":
        pe *= 1 - m * ramp(-L, 0)
        act = np.where(kk >= 0, 1 - 0.3 * m, 1.0)
        ev("payroll_offer", o - 2, 0.6); ev("price", o - 1, 0.8); ev("price", o - 2, 0.5)
    elif s == "S09":
        f = 1 - 0.5 * m * ramp(-4, 1)
        inflow, pos, eco = inflow * f, pos * f, eco * f
        pe *= 1 - 0.3 * m * ramp(-3, 1)
        dpd = np.where(kk >= -2, np.clip(30 + 25 * (kk + 2), 0, 120), 0).astype(float)
        util = np.where(kk >= -3, np.clip(util + 0.1 * (kk + 4), 0, 0.99), util)
        ev("distress", o - 1, 0.9); ev("distress", o + 1, 0.6)
    elif s == "S12":
        shift = ramp(-2, 0) * m
        total = pos + eco
        pos = pos * (1 - shift); eco = total - pos
        terms = np.round(terms * (1 - 0.5 * shift))
        ev("ecom", o - 2, 1.0)
    elif s == "S14":
        dip = ramp(-3, -1) * (1 - ramp(1, 3))
        pe *= 1 - m * 0.45 * dip; own += inflow * 0.15 * dip
        ev("payroll_offer", o - 2, 0.7); ev("recovery_meeting", o + 1, 1.0)
    elif s == "S10":
        dips = [i for i in range(T) if _seasonal(sector, amp)[i] < 0.92]
        if dips:
            ev("seasonal", dips[-1], 0.8)
    elif s == "L01":
        for _ in range(int(rng.integers(1, 3))):
            g0, gl = int(rng.integers(6, 20)), int(rng.integers(2, 4))
            inflow[g0:g0 + gl] *= rng.uniform(0.3, 0.5)
            if g0 + gl < T:
                inflow[g0 + gl] *= rng.uniform(1.6, 2.2)
            ev("project_gap", g0, 0.6)
        ev("positive", o, 0.4)
    elif s == "L02":
        inflow[o] *= rng.uniform(3, 6)
        ev("positive", o, 0.5)
    elif s == "L03":
        inflow = inflow * (1 + rng.uniform(0.25, 0.5) * ramp(0, 5)); ev("expansion", o, 0.5)
    elif s == "L04":
        surge = rng.uniform(0.3, 0.6) * (ramp(0, 1) * (1 - ramp(4, 5)))
        inflow = inflow * (1 + surge); pos = pos * (1 + surge)
        ev("positive", o, 0.5)
    elif s == "L05":
        pe *= 1 - rng.uniform(0.25, 0.45) * ramp(0, 3)
        bal_mult *= 1 + 0.1 * ramp(0, 3)
        ev("costcut", o, 0.8)
    elif s == "L06":
        own += inflow * rng.uniform(0.03, 0.06) * ramp(0, 1)
        bal_mult *= 1 - rng.uniform(0.10, 0.20) * ramp(0, 1)
        ev("treasury", o, 0.6)
    elif s == "L07":
        gl = int(rng.integers(2, 4))
        inflow[o:o + gl] *= rng.uniform(0.3, 0.5)
        if o + gl < T:
            inflow[o + gl] *= rng.uniform(1.7, 2.3)
        ev("late_gov", o, 0.8)
    elif s == "L08":
        closures.append(("CARD", o))
    elif s == "L10":
        failed = failed + np.where((kk >= 0) & (kk < 3), rng.uniform(2, 4), 0.0)
        ev("service_fail", o, 0.9); ev("service_fail", o + 1, 0.7)
    elif s == "L11":
        inflow = inflow * (1 - rng.uniform(0.3, 0.55) * (ramp(0, 0) * (1 - ramp(2, 2))))
        ev("disruption", o, 0.8)
    elif s == "L12":                                  # a facility is closed and a renewed one opened: financing blips, relationship intact
        util[o] = 0.0
        closures.append(("WCF", o)); reopens.append(("WCF", o + 1))
        ev("facility_renewal", o, 0.8)
    elif s == "L13":                                  # main payer changes: money in dips for 2-3 months, then returns
        gl = int(rng.integers(2, 4))
        inflow[o:o + gl] *= rng.uniform(0.55, 0.75)
        inflow[o + gl:] *= rng.uniform(1.0, 1.12)
        ev("payer_change", o, 0.7)
    elif s == "L14":                                  # payroll every two weeks becomes monthly: the amount swings, headcount does not
        pay_mult[o:o + 4] = [1.5, 0.5, 1.5, 0.5]
        ev("payroll_freq", o, 0.8)
    elif s == "L15":                                  # supplier change: payments dip and rebound, money in unchanged
        out_mult[o:o + 2] *= rng.uniform(0.6, 0.75)
        out_mult[o + 2] *= 1.15
        ev("supplier_change", o, 0.6)
    elif s == "L16":                                  # a shrinking business, no distress: everything falls together, staff are cut
        f = 1 - rng.uniform(0.30, 0.55) * ramp(0, 4)
        inflow = inflow * f; pos = pos * f; eco = eco * f
        if rng.random() < 0.7:
            pe *= 1 - rng.uniform(0.15, 0.35) * ramp(0, 4)
        bal_mult *= f
        ev("costcut", o + 1, 0.5); ev("project_gap", o + 1, 0.3)
    elif s == "L17":                                  # payroll split across banks: headcount and payroll fall, money in does not
        pe *= 1 - rng.uniform(0.20, 0.40) * ramp(0, 1)
        ev("payroll_offer", o, 0.4)
    if s in ("S05", "S06", "S07") and m >= 0.8:
        closures += [(p, o + 2) for p, h in (("PAYROLL", has_pay), ("POS", has_pos), ("WCF", has_wcf)) if h]
    if o is not None:
        c.trace.append(f"3 scenario {s} {MECHANISM[s]}{f' ({c.strength}, strength {m:.2f}, ramp {c.ramp} months)' if c.strength else ''}; onset month index {o}")
    # an ordinary customer may also close a product for ordinary reasons
    if has_card and s != "L08" and rng.random() < cfg.p_benign_card_closure:
        t0 = int(rng.integers(4, 21))
        closures.append(("CARD", t0))
        c.flags["benign_closure"] = t0
    if has_wcf and s not in ("S04", "S09", "S15") and util.max() < 0.12 and rng.random() < 0.3:
        closures.append(("WCF", int(rng.integers(4, 21))))
        c.flags["benign_closure"] = c.flags.get("benign_closure", 0) or 1

    # ------------------------------------------------------------------ derive the monthly table
    inflow = np.maximum(inflow * act, 0)
    pos, eco, own, pe = pos * act, eco * act, own * act, pe * np.where(act < 0.1, 0, 1)
    pe = np.round(np.maximum(pe, 0))
    bal = pd.Series(inflow).rolling(3, min_periods=1).mean().to_numpy() * bal_ratio * bal_noise * bal_mult * act
    loan = limit * util * np.where(act < 0.1, 0, 1)
    util = np.where(loan > 0, util, 0.0)
    vat = 1 + 0.04 * CAL["vat"] * (rng.random() < 0.8) + 0.06 * CAL["zakat"] * (seg >= 2)
    prev = np.r_[inflow[0], inflow[:-1]]
    ratio = rng.uniform(0.85, 0.98) * np.exp(np.cumsum(rng.normal(0, 0.01, T)) + rng.normal(0, 0.04, T))
    outflow = ((0.6 * inflow + 0.4 * prev) * ratio * vat * np.exp(rng.normal(0, 0.05, T)) + own) * out_mult
    mo = pd.DataFrame(dict(
        client_id=c.cid, snapshot_month=MONTHS, avg_balance=bal, eom_balance=bal * np.exp(rng.normal(0, 0.10, T)),
        inflow_count=np.maximum(inflow / 7_500, 0), inflow_amount=inflow, outflow_count=np.maximum(outflow / 9_000, 0),
        outflow_amount=outflow, self_transfer_out_amount=own, payroll_employees=pe,
        payroll_amount=pe * salary * (1 + 0.12 * CAL["eid"] + 0.06 * CAL["dec"]) * np.exp(rng.normal(0, 0.01, T)) * pay_mult,
        pos_volume=pos, ecom_volume=eco, active_pos_terminals=np.where(act < 0.1, 0, terms), loan_outstanding=loan,
        utilization_pct=util, dpd_days=dpd, active_products=0, digital_logins=logins * np.where(act < 0.1, 0.02, 1),
        active_users=np.where(act < 0.1, 0, users), failed_txn_count=failed, bank_revenue=inflow * 0.004 + loan * 0.006 / 12))
    for col in mo.columns[2:]:
        if col != "utilization_pct":
            mo[col] = np.round(mo[col]).astype(int)
    mo["utilization_pct"] = mo.utilization_pct.round(3)

    # ------------------------------------------------------------------ products
    onboard = c.rows["customer"]["onboarding_date"]
    held = [("CASA",)] + [(p,) for p, h in (("PAYROLL", has_pay), ("POS", has_pos), ("ECOM", has_ecom), ("WCF", has_wcf), ("CARD", has_card)) if h]
    close_at = {}
    for p, t in closures:
        close_at.setdefault(p, t)
    prods = []
    for (code,) in held:
        od = min(onboard + pd.Timedelta(days=int(rng.integers(0, 400))), pd.Timestamp("2024-10-01"))
        if code == "ECOM" and "ecom_opening" in c.flags:
            od = MONTHS[c.flags["ecom_opening"]] + pd.Timedelta(days=int(rng.integers(0, 20)))
        t = close_at.get(code)
        if t is not None and t < T:
            prods.append(dict(client_id=c.cid, product_type=PRODUCT_AR[code], open_date=od, status="مغلق",
                              close_date=MONTHS[t] + pd.Timedelta(days=int(rng.integers(0, 27))), close_reason="طلب العميل"))
        else:
            prods.append(dict(client_id=c.cid, product_type=PRODUCT_AR[code], open_date=od, status="نشط", close_date=pd.NaT, close_reason=None))
    for code, t in reopens:                           # a renewed product: a second, active row opened after the closure
        if t < T:
            prods.append(dict(client_id=c.cid, product_type=PRODUCT_AR[code], open_date=MONTHS[t] + pd.Timedelta(days=int(rng.integers(0, 20))),
                              status="نشط", close_date=pd.NaT, close_reason=None))
    c.rows["products"] = prods
    mend = MONTHS + pd.offsets.MonthEnd(0)
    mo["active_products"] = [sum(1 for p in prods if p["open_date"] <= x and (pd.isna(p["close_date"]) or p["close_date"] > x)) for x in mend]

    # ------------------------------------------------------------------ coverage and feed gap
    status = np.array(["received"] * T, dtype=object)
    if s == "S13":
        gl = int(rng.integers(1, 4))
        status[o:o + gl] = "missing"
        flows = [x for x in mo.columns[2:] if x not in ("active_products",)]
        mo.loc[o:o + gl - 1, flows] = 0
    c.rows["coverage"] = pd.DataFrame(dict(client_id=c.cid, month=MONTHS, status=status))
    c.rows["monthly"] = mo

    # ------------------------------------------------------------------ interactions
    evs = []
    for t in range(T):
        if rng.random() < cfg.p_background_event:
            kind = rng.choice(["routine"] * 6 + ["positive", "minor_complaint", "benign_other_bank", "negation", "audit_statement", "expansion"])
            evs.append((str(kind), t))
    for kind, t, p in ev_plan:
        if 0 <= t < T and rng.random() < p:
            evs.append((kind, t))
    if cfg.stress and c.group != "decline":          # E1: base rates of risk, price and complaint notes in customers that are not declining
        r2 = np.random.default_rng(int(rng.integers(0, 2 ** 31 - 1)))
        u = r2.random((T, 5))
        for t in range(T):
            if u[t, 0] < 0.010:
                evs.append(("price", t))             # fee or price negotiation, or an outside offer: about 12% a year
            if u[t, 1] < 0.004:
                evs.append(("deposit_rate", t))      # about 5% a year
            if u[t, 2] < 0.002:
                evs.append(("payroll_offer", t))     # a mention of moving some payroll to another party: about 2.4% a year
            if u[t, 3] < 0.012:
                evs.append(("service_fail", t))      # a single service complaint: about 14% a year
            if u[t, 4] < 0.005 and t + 1 < T:
                evs += [("service_fail", t), ("service_fail", t + 1)]      # a cluster of two: about 6% a year
    rows = []
    for kind, t in evs:
        etype, text = compose(kind, rng)
        neg = kind in NEGATIVE
        rows.append(dict(client_id=c.cid, event_date=MONTHS[t] + pd.Timedelta(days=int(rng.integers(0, 27))),
                         channel=CHANNELS[5 if etype in ("استعلام ائتماني من بنك آخر", "تغيير إداري") else (4 if etype == "اجتماع" else int(rng.integers(0, 4)))],
                         event_type=etype, text=text, ai_sentiment="سلبي" if neg else ("إيجابي" if kind in POSITIVE else "محايد"),
                         status="مفتوح" if kind in ("service_fail",) and rng.random() < (0.5 if c.group == "decline" else 0.15) else "محلول",
                         resolution_days=int(rng.integers(0, 15)) if rng.random() > 0.02 else None))
    c.rows["events"] = rows
    c.trace.append(f"4 events: {len(rows)} interactions ({len(ev_plan)} planned for the scenario)")

    # ------------------------------------------------------------------ labels (team README rule)
    root = {"S01": "عرض منافس", "S02": "عرض منافس", "S03": "أسعار ورسوم", "S04": "عرض منافس", "S05": "جودة الخدمة", "S06": "أسعار ورسوم",
            "S07": "نقص منتج", "S08": "تغيير إداري", "S15": "ضائقة مالية", "S16": "أسعار ورسوم"}
    dtype = {"S01": "رواتب", "S02": "سيولة", "S03": "تحصيل", "S04": "تمويل"}
    sev_state = lambda sc: ("تراجع جزئي" if c.strength == "subtle" else ("تراجع حاد" if c.strength == "medium" else
                            ("خروج كامل" if sc in ("S05", "S06", "S07") else "تراجع حاد")))
    lab = []
    for t in range(T - 3):
        if c.group == "decline" and t >= o:
            break
        pos_ = int(c.group == "decline" and o - 3 <= t < o)
        lab.append(dict(client_id=c.cid, as_of_month=MONTHS[t], relationship_state=sev_state(s) if pos_ else "مستقر",
                        decline_next_90d=pos_, decline_type=dtype.get(s, "شامل") if pos_ else "لا ينطبق",
                        decline_start_month=MONTHS[o] if o is not None else pd.NaT,
                        root_cause=root.get(s, "لا ينطبق") if pos_ else ("ضائقة مالية" if s == "S09" and t >= o else
                                                                         ("موسمي" if s == "S10" and _seasonal(sector, amp)[t] < 0.92 else "لا ينطبق")),
                        scenario_id=s))
    c.rows["labels"] = pd.DataFrame(lab)
    c.trace.append(f"5 labels: {len(lab)} label months, {sum(x['decline_next_90d'] for x in lab)} positive (hidden from detection)")
    c.flags["sigma"] = sigma


# ============================================================================================ population
def _split(total: int, weights: dict[str, float]) -> dict[str, int]:
    """Split an exact total over weighted scenario ids (largest remainder)."""
    w = sum(weights.values())
    raw = {k: total * v / w for k, v in weights.items()}
    out = {k: int(np.floor(v)) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: -(raw[k] - out[k]))[: total - sum(out.values())]:
        out[k] += 1
    return out


def _allocate(cfg: V2Config) -> list[tuple[str, str]]:
    """Exact (scenario, group) list for n customers: group totals are rounded first, then split inside each group."""
    n = cfg.n_customers
    n_dec, n_dis, n_rec, n_look = (int(round(x * n)) for x in (cfg.decline_share, cfg.distress_share, cfg.recovery_share, cfg.lookalike_share))
    out = [(s, "decline") for s, k in _split(n_dec, DECLINE_WEIGHT).items() for _ in range(k)]
    out += [("S09", "distress")] * n_dis + [("S14", "recovery")] * n_rec
    out += [(s, "lookalike") for s, k in _split(n_look, _lookalike_weights(cfg)).items() for _ in range(k)]
    out += [("S11", "normal")] * (n - len(out))
    return out


def simulate(seed: int, cfg: V2Config = V2Config()) -> dict:
    master = np.random.default_rng(seed)
    alloc = _allocate(cfg)
    order = master.permutation(len(alloc))
    alloc = [alloc[i] for i in order]                    # ids say nothing about the scenario
    base_id = 20000 + (seed % 100) * 1000 if cfg.n_customers <= 1000 else 100000
    custs = []
    for k, (scen, group) in enumerate(alloc):
        rng = np.random.default_rng([seed, k])
        sector = TG.SECTORS_AR[rng.integers(len(TG.SECTORS_AR))]
        if scen == "S10":
            sector = ["تجزئة", "أغذية ومطاعم", "مقاولات"][rng.integers(3)]
        if scen in ("S03", "S12"):
            sector = ["تجزئة", "أغذية ومطاعم", "صحة"][rng.integers(3)]
        if scen in ("L01", "L07"):
            sector = ["مقاولات", "مقاولات", "صحة"][rng.integers(3)]
        seg = int(rng.choice(4, p=[0.25, 0.4, 0.25, 0.1]))
        onset = None if scen == "S11" else int(rng.integers(12, 21))
        if scen in ("S11",):
            onset = None
        m, strength, ramp = 0.0, "", 0
        if group == "decline":
            strength, m = _strength(rng)
            ramp = int(rng.integers(2, 7))
        elif group in ("distress", "recovery"):
            m = float(rng.uniform(0.5, 1.0)); ramp = int(rng.integers(2, 6))
        else:
            m = float(rng.uniform(0.4, 0.9)); ramp = int(rng.integers(2, 6))
        c = Cust(f"CL-{base_id + k + 1:05d}", scen, group, sector, seg, onset, m, strength, ramp)
        c.rows["customer"] = dict(
            client_id=c.cid, company_name=f"{TG.NAME_A[rng.integers(3)]} {TG.NAME_B[rng.integers(len(TG.NAME_B))]} {TG.NAME_C[sector]}",
            sector=sector, segment=TG.SEG_AR[seg], onboarding_date=pd.Timestamp("2016-01-01") + pd.Timedelta(days=int(rng.integers(0, 3100))),
            annual_revenue_band=TG.BAND_AR[seg], employees_count=0, service_model="مدير علاقة مخصص" if seg >= 2 or rng.random() < 0.3 else "رقمي ذاتي",
            rm_id=f"RM-{int(rng.integers(1, 9)):03d}", stc_group_customer=bool(rng.random() < 0.15), other_banks_count=int(rng.integers(0, 4)))
        _simulate(c, rng, cfg)
        c.rows["customer"]["employees_count"] = int(max(c.rows["monthly"].payroll_employees.max(), 1) if c.rows["monthly"].payroll_employees.max() else
                                                      rng.integers(*TG.SEG[seg][0]))
        if c.flags.get("multibank"):
            c.rows["customer"]["other_banks_count"] = int(rng.integers(2, 5))
        custs.append(c)
    cu = pd.DataFrame([c.rows["customer"] for c in custs])
    pr = pd.DataFrame([p for c in custs for p in c.rows["products"]])
    pr.insert(0, "product_id", [f"PR-{i + 1:06d}" for i in range(len(pr))])
    mo = pd.concat([c.rows["monthly"] for c in custs], ignore_index=True)
    ev = pd.DataFrame([e for c in custs for e in c.rows["events"]]).sort_values("event_date").reset_index(drop=True)
    ev.insert(0, "event_id", [f"EV-{i + 1:06d}" for i in range(len(ev))])
    lb = pd.concat([c.rows["labels"] for c in custs], ignore_index=True)
    cov = pd.concat([c.rows["coverage"] for c in custs], ignore_index=True)
    extra = pd.DataFrame([dict(client_id=c.cid, scenario_id=c.scenario, group=c.group, mechanism=MECHANISM[c.scenario], strength=c.strength,
                               strength_value=round(c.m, 3) if c.group in ("decline", "distress", "recovery") else None,
                               ramp_months=c.ramp if c.group == "decline" else None,
                               onset=MONTHS[c.onset] if c.onset is not None else pd.NaT, sector=c.sector, segment=c.seg,
                               noise_sigma=round(c.flags["sigma"], 3), multibank=bool(c.flags.get("multibank")),
                               benign_closure=bool(c.flags.get("benign_closure")), noise_regime=cfg.noise_regime) for c in custs])
    return dict(customers=cu, products=pr, monthly=mo, events=ev, labels=lb, coverage=cov, extra=extra,
                trace={c.cid: c.trace for c in custs}, config=cfg, seed=seed)


def generate_v2(name: str, seed: int, cfg: V2Config = V2Config(), out_dir: Path | None = None) -> dict:
    t = simulate(seed, cfg)
    out = Path(out_dir or config.SYNTH / "_workbooks" / "v2")
    out.mkdir(parents=True, exist_ok=True)
    xlsx = out / f"{name}.xlsx"
    TG._write_xlsx(xlsx, t["customers"], t["products"], t["monthly"], t["events"], t["labels"], t["coverage"], seed)
    (out / f"{name}_sim_trace_hidden.json").write_text(json.dumps(t["trace"], ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{name}_v2_config.json").write_text(json.dumps(dict(seed=seed, **t["config"].__dict__), indent=1), encoding="utf-8")
    return dict(xlsx=xlsx, extra=t["extra"], customers=len(t["customers"]), seed=seed, config=cfg)


def build_dataset(name: str, gen: dict, out_dir: Path | None = None) -> dict:
    """Standard loader (public tables, hidden labels, validation), then the v2 hidden extras next to the other hidden files."""
    from washeej.team.load import build
    out = Path(out_dir or config.SYNTH / name)
    manifest = build(name, gen["xlsx"], out_dir=out)
    gen["extra"].rename(columns={"client_id": "customer_id"}).to_parquet(out / "hidden" / "v2_extra_hidden.parquet", index=False)
    return manifest


def explain(workbook_dir: Path, name: str, cid: str) -> str:
    p = Path(workbook_dir) / f"{name}_sim_trace_hidden.json"
    return "\n".join(json.loads(p.read_text(encoding="utf-8"))[cid])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--decline-share", type=float, default=0.08)
    ap.add_argument("--noise", choices=sorted(NOISE_SIGMA), default="moderate")
    ap.add_argument("--extended", action="store_true", help="add the four extended healthy look-alikes L12-L15")
    ap.add_argument("--stress", action="store_true", help="early-detection experiments E1 and E2: base-rate notes and look-alikes L16-L17")
    ap.add_argument("--explain", default=None)
    a = ap.parse_args()
    if a.explain:
        print(explain(config.SYNTH / "_workbooks" / "v2", a.name, a.explain))
    else:
        cfg = V2Config(n_customers=a.n, decline_share=a.decline_share, noise_regime=a.noise, extended_lookalikes=a.extended, stress=a.stress)
        g = generate_v2(a.name, a.seed, cfg)
        m = build_dataset(a.name, g)
        print(json.dumps(dict(dataset=a.name, seed=a.seed, customers=g["customers"], status=m["status"], rows=m["rows"]), indent=1))

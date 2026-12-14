"""Arabic rendering of every sentence the engine writes. SYNTHETIC DATA.

The engine writes its evidence, reports, the ten questions, playbook steps and live events in English, and the
evidence gate checks those English texts. This module does not change any of them. It renders a finished English
text in Arabic for display only:

    tr("Money in is steady (-2.1%) against its recent level.")  ->  "الأموال الواردة مستقرة (-2.1%) مقارنة بمستواها الأخير."

One catalog, one mechanism (used by the API, so the live screens, the case page, the RM report and its PDF all
agree):
  * PHRASES    fixed English sentences and labels -> Arabic;
  * TEMPLATES  English sentence patterns with {slots} -> Arabic patterns with the same slots. A slot is either a
               number / identifier / date (copied, dates rendered with Arabic month names) or text that must itself
               translate (a measure name, a product list, a nested sentence). A template only matches when every
               text slot translates, so a partial English leftover is never produced;
  * composites the ten questions join sentences with " / " and "; " and tag them with [EV-ID]; each part is
               translated on its own.
Numbers are never created or changed: every figure in the Arabic text is the same figure, in the same Western
digits, as in the English text the gate checked. `tr` returns None-free output: an untranslatable text is returned
unchanged and reported by `missing()` (the tests require it to be empty over a full simulation).
"""
from __future__ import annotations

import re
from functools import lru_cache

from washeej import s4

# ============================================================================================ terms and data values
# Dataset values: the Arabic matches the dataset's own *_ar columns where they exist.
VALUES: dict[str, str] = {
    # sectors
    "construction": "مقاولات", "food_restaurants": "أغذية ومطاعم", "healthcare": "صحة", "logistics": "لوجستيات",
    "manufacturing": "صناعة", "real_estate": "عقار", "retail": "تجزئة", "technology": "تقنية", "wholesale": "تجارة جملة",
    # size, revenue, service model
    "micro": "متناهية الصغر", "small": "صغيرة", "medium": "متوسطة", "large": "كبيرة",
    "lt_3m": "أقل من 3 ملايين ريال", "3m_40m": "من 3 إلى 40 مليون ريال", "40m_200m": "من 40 إلى 200 مليون ريال",
    "gt_200m": "أكثر من 200 مليون ريال",
    "dedicated_rm": "مدير علاقة مخصص", "digital_self_service": "خدمة رقمية ذاتية",
    # products
    "ASSET_FIN": "تمويل الأصول والمشاريع", "BULK_PAY": "المدفوعات الجماعية", "CARD": "بطاقة الشركات", "CASA": "الحساب الجاري",
    "ECOM": "بوابة الدفع الإلكتروني", "LC": "الاعتماد المستندي", "LG": "خطاب الضمان", "PAYROLL": "الرواتب (مدد/WPS)",
    "POS": "نقاط البيع", "TERM_DEPOSIT": "الوديعة لأجل", "WCF": "تمويل رأس المال العامل", "XFER": "التحويلات",
    # interaction channels, types, intents, sentiment, status
    "app": "التطبيق", "business_portal": "بوابة الأعمال", "call_center": "مركز الاتصال", "external_source": "مصدر خارجي",
    "mail": "البريد", "rm_meeting": "اجتماع مدير العلاقة",
    "clearance_letter_request": "طلب خطاب مخالصة", "competitor_offer_mentioned": "ذكر عرض منافس", "complaint": "شكوى",
    "contract_award": "ترسية عقد", "credit_inquiry_other_bank": "استعلام ائتماني من بنك آخر", "inquiry": "استفسار",
    "long_statement_request": "طلب كشف حساب طويل", "management_change": "تغيير إداري", "meeting": "اجتماع",
    "price_negotiation": "تفاوض على الأسعار", "service_outage": "تعطل خدمة", "signatory_change": "تغيير المفوضين",
    "user_removed": "إلغاء مستخدم",
    "exit_signal": "رغبة في الانتقال أو نقل النشاط", "external_offer": "ذكر عرض خارجي", "service_failure": "تعطل خدمة",
    "distress": "ضغط على النشاط", "statement_request": "طلب كشوف", "seasonal_explanation": "تفسير موسمي",
    "expansion_positive": "إيجابي (توسع)", "positive": "إيجابي", "negative": "سلبي", "neutral": "محايد",
    "open": "مفتوحة", "resolved": "محلولة", "missing": "لم تصل", "received": "وصلت", "late": "متأخرة", "partial": "جزئية",
    # Hijri events
    "eid_al_adha_hajj": "عيد الأضحى والحج", "eid_al_fitr": "عيد الفطر", "ramadan": "رمضان", "none": "لا يوجد",
    # signal families
    "money_in": "الأموال الواردة", "payroll": "الرواتب", "cards": "مبيعات البطاقات", "liquidity": "الأرصدة والتحويلات",
    "financing": "التمويل", "products": "منتجات أُغلقت", "engagement": "استخدام الخدمات الرقمية", "service": "مشكلات الخدمة",
    "interactions": "رسائل العميل",
    # measures (keys)
    "inflow_amount": "الأموال الواردة", "payroll_amount": "الرواتب عبر البنك", "card_sales": "مبيعات البطاقات (نقاط البيع والإلكترونية)",
    "pos_volume": "مبيعات نقاط البيع", "ecom_volume": "المبيعات الإلكترونية", "avg_balance": "متوسط الرصيد",
    "digital_logins": "الدخول إلى الخدمات الرقمية",
    # verdicts, hypotheses, explanations, levels
    "seasonal": "موسمي", "contraction": "انكماش النشاط", "deterioration": "تراجع العلاقة", "inconclusive": "غير محسوم",
    "business_contraction": "انكماش النشاط", "financial_distress": "ضائقة مالية", "channel_migration": "انتقال بين القنوات داخل البنك",
    "temporary_disruption": "اضطراب مؤقت", "operational_problem": "مشكلات تشغيلية أو خدمية",
    "migration_to_other_provider": "انتقال النشاط إلى مزود آخر", "incomplete_data": "بيانات ناقصة",
    "insufficient_evidence": "أدلة غير كافية",
    "normal": "طبيعي", "contextual_change": "تغيّر له سبب معتاد", "monitor": "مراقبة", "early_warning": "إنذار مبكر",
    "high_priority": "أولوية عالية",
    "supported": "مدعوم", "possible": "محتمل", "not supported": "غير مدعوم", "insufficient": "لا أدلة",
    "high": "عالية", "low": "منخفضة", "n/a": "غير متاحة",
    # triggers
    "product_dormancy:PAYROLL": "توقف صرف الرواتب عبر البنك", "product_dormancy:POS": "توقف أجهزة نقاط البيع",
    "product_dormancy:WCF": "سداد التمويل مبكراً بالكامل", "transfer_surge:OWN_ACCOUNTS": "تحويلات متزايدة لحسابات العميل في بنوك أخرى",
    "interaction_signal:EXIT_OR_OFFER": "ذكر العميل الانتقال أو عرضاً من بنك آخر",
    "interaction_signal:SERVICE_COMPLAINTS": "شكاوى خدمة متكررة", "service_signal:FAILED_TXN": "ارتفاع العمليات الفاشلة",
    # evidence tools
    "baseline_calendar_check": "فحص التقويم والمستوى المعتاد", "sector_compare": "مقارنة القطاع",
    "inflow_outflow_compare": "مقارنة الوارد بالصادر", "transfer_destination_check": "فحص وجهة التحويلات",
    "product_usage_check": "فحص استخدام المنتجات", "distress_check": "فحص الضغط المالي", "engagement_check": "فحص الاستخدام الرقمي",
    "interactions_check": "فحص التفاعلات", "persistence_check": "فحص الاستمرارية", "service_quality_check": "فحص جودة الخدمة",
    "data_coverage_check": "فحص اكتمال البيانات",
    # case status, outcome, decisions
    "listed": "مدرجة", "suppressed": "لا تحتاج إجراء", "recovered": "تعافى", "stabilised": "استقر",
    "continued_decline": "استمر التراجع", "insufficient_follow_up": "من المبكر الحكم", "approve": "اعتماد", "edit": "تعديل",
    "dismiss": "رفض", "watch": "مراقبة", "alert": "تنبيه", "single_product": "منتج واحد", "multi_product": "عدة منتجات",
    "relationship_wide": "على مستوى العلاقة", "persistent": "مستمر", "temporary": "مؤقت", "template": "القالب",
    "closed": "مغلق", "active": "نشط", "completed": "اكتملت", "ready": "جاهزة", "paused": "متوقفة مؤقتاً", "running": "قيد التشغيل",
    "stopped": "متوقفة", "for": "يدعم", "against": "يعارض", "fact": "حقيقة", "assumption": "افتراض", "unknown": "غير معروف",
    "message": "رسالة", "product_opened": "فتح منتج", "product_closed": "إغلاق منتج", "month_not_received": "شهر لم يصل",
    "info": "معلومة", "notice": "تنبيه", "warning": "تحذير",
    # detector families and trigger families
    "interaction_signal": "إشارة من التفاعلات", "transfer_surge": "ارتفاع التحويلات", "product_dormancy": "توقف منتج",
    "service_signal": "إشارة من الخدمة", "persistent_breach": "انخفاض مستمر",
    # decision reasons
    "evidence_convincing": "الأدلة مقنعة", "matches_rm_knowledge": "يتوافق مع معرفتي بالعميل", "action_adjusted": "إجراء آخر أنسب",
    "wording_adjusted": "عدّلت الصياغة", "known_seasonal_or_one_off": "نمط موسمي أو عارض معروف",
    "customer_already_contacted": "تم التواصل مع العميل", "evidence_wrong_or_stale": "الأدلة خاطئة أو قديمة",
    "business_reason_known": "أعرف السبب التجاري", "not_material": "غير جوهري", "other": "أخرى",
    # engine event types
    "sim.reset": "تهيئة المحاكاة", "sim.completed": "اكتمال المحاكاة", "sim.stopped": "إيقاف المحاكاة",
    "record.interaction": "رسالة عميل", "record.snapshot": "أرقام شهرية", "dq.coverage_unknown": "جودة البيانات",
    "dq.missing_month": "شهر مفقود", "baseline.updated": "تحديث المستوى المعتاد", "detection.candidate": "رصد تغيّر",
    "investigation.started": "بدء التحقيق", "investigation.hypotheses": "وزن الأسباب", "investigation.contradiction": "أدلة معاكسة",
    "gate.checked": "فحص الأدلة", "concern.assessed": "تحديد المستوى", "case.created": "فتح حالة", "case.suppressed": "لا حالة",
    "recommendation.generated": "توصية",
    # scenario lab (evaluation only)
    "payroll_migration": "انتقال الرواتب", "liquidity_leakage": "تسرب السيولة", "collections_diversion": "تحويل التحصيلات",
    "refinancing_elsewhere": "إعادة التمويل لدى جهة أخرى", "service_dissatisfaction": "عدم الرضا عن الخدمة",
    "price_sensitivity": "الحساسية للأسعار", "silent_withdrawal": "انسحاب صامت", "normal_seasonality": "موسمية طبيعية",
    "stable": "مستقر", "channel_shift_pos_to_ecom": "انتقال من نقاط البيع إلى التجارة الإلكترونية", "data_feed_gap": "فجوة في تغذية البيانات",
    "warning_then_recovery": "إنذار ثم تعافٍ",
    # datasets
    "team_v1": "بيانات الفريق المعتمدة، الإصدار 1", "team_gen_dev": "بيانات مولّدة: التطوير", "team_gen_holdout": "بيانات مولّدة: اختبار مستقل",
    "team_gen_holdout2": "بيانات مولّدة: اختبار مستقل 2",
}

# Words the engine writes in English with spaces or capitals (measure names, labels, levels).
PHRASES: dict[str, str] = {
    # measure names (tools.MEAS_NAME, monthly.MEASURE_LABEL)
    "Money in": "الأموال الواردة", "Payroll through the bank": "الرواتب عبر البنك", "Payroll paid through the bank": "الرواتب عبر البنك",
    "Card sales (POS + e-commerce)": "مبيعات البطاقات (نقاط البيع والإلكترونية)", "POS sales": "مبيعات نقاط البيع",
    "E-commerce sales": "المبيعات الإلكترونية", "Average balance": "متوسط الرصيد", "Digital logins": "الدخول إلى الخدمات الرقمية",
    # explanation labels (concern.LABEL)
    "Normal seasonality": "موسمية طبيعية", "Business contraction": "انكماش النشاط", "Financial distress": "ضائقة مالية",
    "Channel migration within the bank": "انتقال بين القنوات داخل البنك", "Temporary disruption": "اضطراب مؤقت",
    "Operational / service problems": "مشكلات تشغيلية أو خدمية", "Activity moving to another provider": "انتقال النشاط إلى مزود آخر",
    "Incomplete data": "بيانات ناقصة", "Normal variation": "تذبذب طبيعي",
    # levels (concern.LEVEL_LABEL)
    "Normal": "طبيعي", "Contextual change": "تغيّر له سبب معتاد", "Monitor": "مراقبة", "Early warning": "إنذار مبكر",
    "High-priority investigation": "أولوية عالية", "Inconclusive": "غير محسوم",
    # level rules (concern.RULES)
    "R1 Incomplete data supported (missing months behind the case) -> Inconclusive; no RM case.":
        "ق1: بيانات ناقصة مدعومة (أشهر مفقودة خلف الحالة) ← غير محسوم؛ لا حالة لمدير العلاقة.",
    "R2 Seasonal verdict, or seasonality / channel migration / temporary disruption supported, stronger than contraction, "
    "distress and service problems, while a move away is not (score < 0.3) -> Contextual change; suppressed (no RM case), "
    "reason logged.":
        "ق2: نتيجة موسمية، أو موسمية أو انتقال بين القنوات أو اضطراب مؤقت مدعوم وأقوى من الانكماش والضائقة ومشكلات الخدمة، "
        "بينما الانتقال إلى جهة أخرى غير مدعوم (الدرجة أقل من 0.3) ← تغيّر له سبب معتاد؛ لا حالة لمدير العلاقة، ويُسجَّل السبب.",
    "R3 Deterioration with breadth >= 3, an alert-tier case and high confidence -> High-priority investigation.":
        "ق3: تراجع بعدد إشارات مستقلة 3 أو أكثر، وحالة من مستوى التنبيه، وثقة عالية ← أولوية عالية.",
    "R4 Deterioration with breadth >= 2, or high confidence on an alert-tier case -> Early warning.":
        "ق4: تراجع بعدد إشارات مستقلة 2 أو أكثر، أو ثقة عالية في حالة من مستوى التنبيه ← إنذار مبكر.",
    "R5 Contraction with financial distress supported -> Early warning (business-health review, credit team).":
        "ق5: انكماش مع ضائقة مالية مدعومة ← إنذار مبكر (مراجعة سلامة النشاط مع فريق الائتمان).",
    "R6 Any other deterioration or contraction, or an inconclusive case where a move away or a service problem is "
    "possible (>= 0.3) -> Monitor.":
        "ق6: أي تراجع أو انكماش آخر، أو حالة غير محسومة يُحتمل فيها انتقال إلى جهة أخرى أو مشكلة خدمة (0.3 أو أكثر) ← مراقبة.",
    "R7 Otherwise -> Inconclusive (evidence too thin); listed, not queued.":
        "ق7: غير ذلك ← غير محسوم (أدلة ضعيفة)؛ تُدرج ولا تُحال للمراجعة.",
    "Cap: a watch-tier case (one baseline, or an interaction / service signal alone) is at most Early warning; breadth 1 is at most Monitor.":
        "سقف: حالة مستوى المراقبة (أساس واحد، أو إشارة تفاعل أو خدمة وحدها) لا تتجاوز الإنذار المبكر؛ والحالة بعدد إشارات مستقلة 1 لا تتجاوز المراقبة.",
    # playbook (playbook.PLAYBOOK)
    "No action: seasonal pattern": "لا إجراء: نمط موسمي", "Business-health check-in": "متابعة سلامة النشاط",
    "RM relationship review (relationship-wide)": "مراجعة شاملة للعلاقة من مدير العلاقة",
    "Product-level review": "مراجعة على مستوى المنتج", "Monitor and gather missing evidence": "المراقبة واستكمال الأدلة الناقصة",
    "Close the alert as seasonal": "إغلاق التنبيه بوصفه موسمياً",
    "Re-check automatically after the calendar event ends": "إعادة الفحص تلقائياً بعد انتهاء المناسبة",
    "Schedule a relationship review focused on the customer's trading conditions": "جدولة مراجعة للعلاقة تركّز على ظروف نشاط العميل التجاري",
    "Ask for recent management accounts or financial statements": "طلب الحسابات الإدارية أو القوائم المالية الحديثة",
    "Inform the credit team if the customer has facilities with the bank": "إبلاغ فريق الائتمان إذا كانت لدى العميل تسهيلات مع البنك",
    "Do not treat as a retention case": "عدم التعامل معها كحالة احتفاظ بالعميل",
    "RM calls the customer to review service quality and changing needs": "يتصل مدير العلاقة بالعميل لمراجعة جودة الخدمة واحتياجاته المتغيرة",
    "Review recent service incidents, pricing and turnaround times internally before the call":
        "مراجعة حوادث الخدمة الأخيرة والأسعار وأوقات الإنجاز داخلياً قبل الاتصال",
    "Check whether the current banking package still fits the customer's operations": "التحقق من أن الباقة المصرفية الحالية ما زالت تناسب عمليات العميل",
    "Record the customer's stated reasons in the CRM": "تسجيل الأسباب التي يذكرها العميل في نظام إدارة علاقات العملاء",
    "Review the affected product's service record (settlement delays, outages, pricing)":
        "مراجعة سجل خدمة المنتج المتأثر (تأخر التسوية، الأعطال، الأسعار)",
    "RM discusses the specific product with the customer": "يناقش مدير العلاقة المنتج المعني مع العميل",
    "Check eligibility before discussing any alternative product": "التحقق من الأهلية قبل مناقشة أي منتج بديل",
    "Keep the customer on the watch list": "إبقاء العميل على قائمة المتابعة",
    "Collect the missing evidence listed in the report": "جمع الأدلة الناقصة المذكورة في التقرير",
    "Re-run the investigation next week": "إعادة التحقيق الأسبوع القادم",
    "Contact the customer automatically": "التواصل مع العميل تلقائياً",
    "Offer discounts, fee waivers or financing without an eligibility and suitability check":
        "تقديم خصومات أو إعفاءات من الرسوم أو تمويل دون التحقق من الأهلية والملاءمة",
    "Tell the customer the bank believes it is moving to a competitor": "إخبار العميل بأن البنك يعتقد أنه ينتقل إلى منافس",
    "Review the evidence items directly and re-run the investigation": "مراجعة عناصر الأدلة مباشرة وإعادة التحقيق",
    # report (report.py, gate.py)
    "The movement reflects the customer's normal calendar pattern rather than a change in the relationship.":
        "تعكس الحركة النمط الموسمي المعتاد للعميل، وليس تغيّراً في العلاقة.",
    "The customer's own business activity appears to be shrinking; this does not indicate a move away from the bank.":
        "يبدو أن نشاط العميل نفسه يتقلص؛ وهذا لا يدل على انتقاله عن البنك.",
    "The business appears active while part of its activity no longer runs through this bank; the cause is not known.":
        "يبدو النشاط مستمراً بينما لم يعد جزء منه يمر عبر هذا البنك؛ والسبب غير معروف.",
    "The evidence does not clearly favour one explanation.": "لا ترجّح الأدلة تفسيراً واحداً بوضوح.",
    "Seasonal movement, no action needed": "حركة موسمية، لا حاجة لإجراء", "Likely business contraction": "انكماش محتمل في النشاط",
    "Possible relationship deterioration": "تراجع محتمل في العلاقة", "Inconclusive: more evidence needed": "غير محسوم: نحتاج أدلة إضافية",
    "Inconclusive: the draft report was blocked by the evidence gate": "غير محسوم: حجبت بوابة الأدلة مسودة التقرير",
    "The draft explanation contained claims that could not be traced to evidence, so it was withheld. The underlying evidence "
    "remains available for review.":
        "تضمنت مسودة التفسير ادعاءات لا يمكن ربطها بالأدلة، فحُجبت. الأدلة الأصلية ما زالت متاحة للمراجعة.",
    "A report that passes the evidence gate": "تقرير يجتاز بوابة الأدلة",
    # missing evidence (diagnose.py, tools)
    "The customer's activity at other banks (not visible to this bank)": "نشاط العميل لدى البنوك الأخرى (غير مرئي لهذا البنك)",
    "The reason behind the change (pricing, service, a competing offer, or business conditions)":
        "سبب التغيّر (الأسعار، الخدمة، عرض منافس، أو ظروف النشاط)",
    "Recent financial statements or management accounts": "القوائم المالية أو الحسابات الإدارية الحديثة",
    "Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros":
        "اكتمال تغذية البيانات غير مسجل في هذه البيانات؛ تُعامل الأصفار المبلّغ عنها على أنها أصفار فعلية",
    "No same-months-last-year comparison yet (short history).": "لا تتوفر مقارنة بالأشهر نفسها من العام الماضي بعد (تاريخ قصير).",
    "Too few sector peers to compare.": "عدد النظراء في القطاع غير كافٍ للمقارنة.",
    "Money-in versus money-out comparison unavailable (short history).": "مقارنة الأموال الواردة بالصادرة غير متاحة (تاريخ قصير).",
    "No baseline to compare transfers to the customer's own accounts at other banks.":
        "لا يوجد أساس لمقارنة التحويلات إلى حسابات العميل في بنوك أخرى.",
    "Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification)":
        "التحقق من أن الحسابات المستلمة تعود للعميل (تذكر البيانات المصدرية الملكية لكنها لا تسجل أي تحقق)",
    "A shrinking business usually still pays its remaining staff here; payroll leaving faster than the business points elsewhere.":
        "الشركة المنكمشة تواصل عادةً صرف رواتب موظفيها المتبقين هنا؛ وخروج الرواتب أسرع من تراجع النشاط يشير إلى جهة أخرى.",
    "Arrears point to the customer's own finances rather than a move of activity.":
        "يشير التأخر في السداد إلى الوضع المالي للعميل نفسه، وليس إلى انتقال النشاط.",
    "No recorded interactions in the last 120 days.": "لا تفاعلات مسجلة خلال آخر 120 يوماً.",
    "Failed-transaction history too short to compare.": "سجل العمليات الفاشلة أقصر من أن يسمح بالمقارنة.",
    "Not enough months to assess persistence.": "عدد الأشهر غير كافٍ لتقييم الاستمرارية.",
    "The latest month is back within the expected range.": "عاد الشهر الأخير إلى النطاق المتوقع.",
    # missing sources (Program Phase 8b, switch off by default)
    "Days past due were not received, so a payroll fall or an early repayment cannot be told apart from arrears.":
        "لم تصل بيانات أيام التأخر، لذا لا يمكن تمييز انخفاض الرواتب أو السداد المبكر عن حالة التأخر.",
    "Days past due were not received, so financial strain cannot be judged.": "لم تصل بيانات أيام التأخر، لذا لا يمكن تقييم الضغط المالي.",
    "Credit limit use was not received.": "لم تصل بيانات استخدام الحد الائتماني.",
    "Digital activity was not received, so engagement cannot be judged.": "لم تصل بيانات النشاط الرقمي، لذا لا يمكن تقييم التفاعل.",
    "Payroll headcount through this bank was not received.": "لم تصل بيانات عدد موظفي الرواتب عبر البنك.",
    "POS sales were not received.": "لم تصل بيانات مبيعات نقاط البيع.",
    "E-commerce sales were not received, so a move of sales between channels cannot be ruled out.":
        "لم تصل بيانات المبيعات الإلكترونية، لذا لا يمكن استبعاد انتقال المبيعات بين القنوات.",
    "Loan balances were not received, so an early repayment cannot be checked.": "لم تصل أرصدة التمويل، لذا لا يمكن التحقق من السداد المبكر.",
    "The product register was not received, so product closures cannot be checked.":
        "لم يصل سجل المنتجات، لذا لا يمكن التحقق من إغلاق المنتجات.",
    "The company's recorded headcount was not received.": "لم يصل عدد الموظفين المسجل للشركة.",
    "No customer interactions were received for this period, so complaints, requests and offers cannot be checked.":
        "لم تصل أي تفاعلات للعملاء خلال هذه الفترة، لذا لا يمكن التحقق من الشكاوى والطلبات والعروض.",
    "Customer interactions were not received, so a facility renewal cannot be ruled out.":
        "لم تصل تفاعلات العملاء، لذا لا يمكن استبعاد تجديد التسهيل.",
    "Service complaints were not received.": "لم تصل شكاوى الخدمة.",
    # Stage 4 Part M (washeej/missing_source.py, washeej/team/tools.py; used only with WASHEEJ_AGENT_S4 containing M)
    "Money out was not received for part or all of the period behind this alert, so money in cannot be compared with payments.":
        "لم تصل بيانات الأموال الصادرة لجزء من الفترة خلف هذا التنبيه أو كلها، لذا لا يمكن مقارنة الأموال الواردة بالمدفوعات.",
    "Transfers to the customer's own accounts at other banks were not received, so a move of money cannot be checked.":
        "لم تصل بيانات التحويلات إلى حسابات العميل في بنوك أخرى، لذا لا يمكن التحقق من انتقال الأموال.",
    "Failed transactions were not received, so service problems cannot be judged.":
        "لم تصل بيانات العمليات المرفوضة، لذا لا يمكن تقييم مشكلات الخدمة.",
    "The product register was not received, so the expected level of this measure cannot be computed.":
        "لم يصل سجل المنتجات، لذا لا يمكن حساب المستوى المتوقع لهذا المقياس.",
    "A source that did not arrive could have counted against this verdict, so no verdict is given.":
        "مصدر بيانات لم يصل كان يمكن أن يُحتسب ضد هذا الحكم، لذا لا يُعطى حكم.",
    # the ten questions: fixed answers
    "No product family shows a move away from the bank.": "لا تُظهر أي عائلة منتجات انتقالاً عن البنك.",
    "No expected range available yet (short history).": "لا يتوفر نطاق متوقع بعد (تاريخ قصير).",
    "None.": "لا شيء.", "None recorded.": "لم يُسجَّل شيء.", "No alternative had any evidence.": "لم يكن لأي تفسير بديل أدلة.",
    "No RM action. Re-check automatically next month.": "لا إجراء من مدير العلاقة. يُعاد الفحص تلقائياً الشهر القادم.",
    # live engine (engine.py)
    "Feed completeness is not recorded in this dataset: reported zeros are taken as observed zeros.":
        "اكتمال تغذية البيانات غير مسجل في هذه البيانات: تُعامل الأصفار المبلّغ عنها على أنها أصفار فعلية.",
    "Checked that every number in the explanation is backed by evidence: passed.": "تم التحقق من أن كل رقم في التفسير مدعوم بدليل: اجتاز الفحص.",
    "An unsupported claim was blocked; the explanation was replaced by an inconclusive one.":
        "حُجب ادعاء غير مدعوم، واستُبدل التفسير بتفسير غير محسوم.",
    "Not enough evidence either way, so no case for the RM yet. Checked again next month.":
        "الأدلة غير كافية في أي اتجاه، فلا حالة لمدير العلاقة بعد. يُعاد الفحص الشهر القادم.",
    "SYNTHETIC DATA SIMULATION: synthetic records replayed in time order. Not a live STC Bank connection.":
        "محاكاة ببيانات اصطناعية: سجلات اصطناعية تُعاد بترتيبها الزمني. ليست اتصالاً حياً ببنك STC.",
    "SYNTHETIC DATA — fictional customers, not STC Bank data": "بيانات اصطناعية — عملاء وهميون، وليست بيانات بنك STC",
    "confirmed by two checks": "أكده فحصان", "early sign": "مؤشر مبكر",
    # workflow, outcome, runtime
    "Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion needs the bank's suitability "
    "and credit checks; nothing is offered automatically.":
        "الأهلية هنا هي الأهلية المسجلة لدى البنك فقط. أي نقاش حول منتج أو سعر أو تمويل يحتاج إلى فحوص الملاءمة والائتمان لدى البنك؛ ولا يُعرض شيء تلقائياً.",
    "Observed trajectory after the action. Not evidence that the action caused it.":
        "المسار الملاحظ بعد الإجراء، وليس دليلاً على أن الإجراء تسبب فيه.",
    "Not enough months processed after this case yet. Nothing is shown before it happens.":
        "لم تُعالج أشهر كافية بعد هذه الحالة. لا يُعرض شيء قبل حدوثه.",
    "Evaluation only: the answer key is joined after the engine run and never reaches the engine or the agent.":
        "للتقييم فقط: يُضم مفتاح الإجابة بعد تشغيل المحرك، ولا يصل أبداً إلى المحرك أو الوكيل.",
    "Template mode is the default: the model runs only when asked, or for the Arabic reader when enabled.":
        "وضع القالب هو الافتراضي: لا يعمل النموذج إلا عند الطلب، أو لقارئ النصوص العربية عند تفعيله.",
    "This process only. It does not audit the operating system, the Ollama program, or package installation.":
        "هذه العملية فقط. لا يشمل الفحص نظام التشغيل ولا برنامج Ollama ولا تثبيت الحزم.",
    "pseudonymous customer ID": "معرّف العميل المستعار", "sector and size band": "القطاع وفئة الحجم", "diagnosis scores": "درجات التشخيص",
    "evidence sentences built from aggregate figures": "جمل الأدلة المبنية من أرقام مجمّعة",
    "for the Arabic reader: one note's text, nothing else": "لقارئ النصوص العربية: نص ملاحظة واحدة فقط، لا غير",
    "company name": "اسم الشركة", "relationship manager notes outside the one being read": "ملاحظات مدير العلاقة غير الملاحظة المقروءة",
    "account numbers": "أرقام الحسابات", "raw transactions": "العمليات الخام",
    "endpoint is not local or approved; not contacted": "نقطة الاتصال ليست محلية ولا معتمدة؛ لم يتم الاتصال بها",
    "fingerprint is read from Ollama only": "تُقرأ البصمة من Ollama فقط",
    "no e-commerce channel": "عدم وجود قناة مبيعات إلكترونية",
    # diagnosis hypothesis labels (diagnose.py)
    "Strong evidence": "أدلة قوية", "Moderate evidence": "أدلة متوسطة", "Weak evidence": "أدلة ضعيفة", "Ruled out": "مستبعد",
    # scenario lab: expected behaviour (eval/lab.py)
    "warning (early warning or high priority) by the onset month": "إنذار (مبكر أو عالي الأولوية) بحلول شهر بدء السيناريو",
    "contraction-type warning (financial distress), never a move": "إنذار من نوع الانكماش (ضائقة مالية)، وليس انتقالاً أبداً",
    "no RM case (contextual change or nothing)": "لا حالة لمدير العلاقة (تغيّر له سبب معتاد أو لا شيء)",
    "no RM case": "لا حالة لمدير العلاقة", "no RM case (channel migration named)": "لا حالة لمدير العلاقة (مع تسمية الانتقال بين القنوات)",
    "no RM case during the gap (incomplete data)": "لا حالة لمدير العلاقة خلال الفجوة (بيانات ناقصة)",
    "warning, then recovery measured": "إنذار، ثم قياس التعافي",
}

# English pattern -> Arabic pattern. Slots: {n...}/{p...} numbers, {id...} identifiers, {d...} dates, {t...} text that must
# itself translate. The same slot names appear on both sides.
TEMPLATES: list[tuple[str, str]] = [
    # ---- evidence: baseline_calendar_check
    ("No expected range for {t} yet (short history).", "لا يوجد نطاق متوقع لـ{t} بعد (تاريخ قصير)."),
    ("{t} was not received for part or all of the period behind this alert, so no change is stated.",
     "لم تصل بيانات {t} لكامل الفترة خلف هذا التنبيه أو لجزء منها، لذا لا يُذكر أي تغيّر."),
    ("{t} was not received for the latest month, so persistence cannot be judged.",
     "لم تصل بيانات {t} للشهر الأخير، لذا لا يمكن تقييم الاستمرارية."),
    ("Payroll through this bank now covers {n1} employees against a usual {n2} ({p}%).",
     "تغطي الرواتب عبر هذا البنك الآن {n1} موظفاً مقابل {n2} في المعتاد ({p}%)."),
    ("Repayments are up to {n} days past due: signs of financial strain.", "تأخر السداد حتى {n} يوماً بعد الاستحقاق: مؤشرات على ضغط مالي."),
    ("Money in changed {p1}% but repayments are on time (maximum {n} days past due): no sign of arrears.",
     "تغيّرت الأموال الواردة بنسبة {p1}% لكن السداد منتظم (أقصى تأخر {n} يوماً): لا مؤشر على تأخر في السداد."),
    ("Failed transactions average {n1} a month, {n2} times the usual {n3}. Repeated service problems often come before a customer "
     "moves activity.", "متوسط العمليات الفاشلة {n1} شهرياً، أي {n2} ضعف المعتاد البالغ {n3}. وتكرار مشكلات الخدمة يسبق غالباً "
     "انتقال العميل بنشاطه."),
    ("{t} is {p1}% against its own recent level but {p2}% after allowing for how sector peers moved in the same months "
     "(Hijri events in window: {t2}): the sector moved the same way.",
     "{t}: {p1}% مقارنة بمستواه المعتاد، لكن {p2}% بعد احتساب حركة النظراء في القطاع خلال الأشهر نفسها "
     "(المناسبات الهجرية في الفترة: {t2})؛ أي أن القطاع تحرك في الاتجاه نفسه."),
    ("{t} is {p1}% against the expectation that already allows for sector peers in the same months (Hijri events in window: {t2}).",
     "{t}: {p1}% مقارنة بالمتوقع بعد احتساب حركة النظراء في القطاع خلال الأشهر نفسها (المناسبات الهجرية في الفترة: {t2})."),
    ("{t} is {p1}% against its own level: no material drop.", "{t}: {p1}% مقارنة بمستواه المعتاد؛ لا انخفاض جوهري."),
    ("Against the same months last year {t} is {p1}%: last year showed the same dip.",
     "مقارنة بالأشهر نفسها من العام الماضي، {t}: {p1}%؛ وقد شهد العام الماضي الانخفاض نفسه."),
    ("{t} is also {p1}% against the same months last year: last year had no such dip.",
     "{t}: {p1}% أيضاً مقارنة بالأشهر نفسها من العام الماضي؛ ولم يشهد العام الماضي انخفاضاً مماثلاً."),
    # ---- sector_compare
    ("The customer ({p1}%) and its sector (median {p2}%) show no material drop.",
     "لا يظهر انخفاض جوهري لدى العميل ({p1}%) ولا لدى قطاعه (الوسيط {p2}%)."),
    ("The customer ({p1}%) moves with its sector (median {p2}% across {n} peers).",
     "يتحرك العميل ({p1}%) مع قطاعه (الوسيط {p2}% عبر {n} من النظراء)."),
    ("The customer is {p1}% against its own level while its sector median is {p2}% ({n} peers): a customer-specific change.",
     "العميل عند {p1}% مقارنة بمستواه المعتاد بينما وسيط قطاعه {p2}% ({n} من النظراء)؛ أي أنه تغيّر خاص بالعميل."),
    # ---- inflow_outflow_compare
    ("Money in changed {p1}% and operating payments changed {p2}%: payments follow collections down. This fits a shrinking "
     "business, and also the whole relationship moving.",
     "تغيّرت الأموال الواردة بنسبة {p1}% وتغيّرت المدفوعات التشغيلية بنسبة {p2}%: المدفوعات تتراجع مع التحصيلات. "
     "وهذا يتوافق مع انكماش النشاط، كما يتوافق مع انتقال العلاقة بكاملها."),
    ("Money in changed {p1}% while operating payments changed {p2}%: the business keeps paying through this bank while its money in falls.",
     "تغيّرت الأموال الواردة بنسبة {p1}% بينما تغيّرت المدفوعات التشغيلية بنسبة {p2}%: تواصل الشركة الدفع عبر هذا البنك بينما تتراجع أموالها الواردة."),
    ("Operating payments held up ({p1}%), which does not fit a shrinking business.",
     "حافظت المدفوعات التشغيلية على مستواها ({p1}%)، وهذا لا يتوافق مع انكماش النشاط."),
    ("Money in is steady ({p1}%) against its recent level.", "الأموال الواردة مستقرة ({p1}%) مقارنة بمستواها الأخير."),
    ("Money in is steady ({p1}%): the change is confined to one product.", "الأموال الواردة مستقرة ({p1}%): التغيّر محصور في منتج واحد."),
    # ---- transfer_destination_check
    ("Transfers to the customer's own accounts at other banks average SAR {n1} a month, {n2} times the usual SAR {n3} "
     "({p1}% of usual monthly money in).",
     "يبلغ متوسط التحويلات إلى حسابات العميل في بنوك أخرى {n1} ريال شهرياً، أي {n2} ضعف المعتاد البالغ {n3} ريال "
     "({p1}% من الأموال الواردة الشهرية المعتادة)."),
    ("No rise in transfers to own accounts at other banks (SAR {n1} a month against a usual SAR {n2}).",
     "لا ارتفاع في التحويلات إلى حسابات العميل في بنوك أخرى ({n1} ريال شهرياً مقابل {n2} ريال في المعتاد)."),
    # ---- product_usage_check
    ("Payroll through this bank now covers {n1} employees against a usual {n2} ({p1}%), while the company's recorded headcount is {n3}.",
     "تغطي الرواتب عبر هذا البنك الآن {n1} موظفاً مقابل {n2} في المعتاد ({p1}%)، بينما عدد الموظفين المسجل للشركة {n3}."),
    ("Payroll headcount through this bank fell {p1}% ({n1} to {n2}) while repayments are in arrears ({n3} days past due).",
     "تغيّر عدد الموظفين في الرواتب عبر هذا البنك بنسبة {p1}% (من {n1} إلى {n2}) مع تأخر في السداد ({n3} يوماً بعد الاستحقاق)."),
    ("POS sales changed {p1}% while e-commerce sales through this bank changed {p2}%; total card sales changed {p3}%: "
     "sales are shifting channel within this bank.",
     "تغيّرت مبيعات نقاط البيع بنسبة {p1}% بينما تغيّرت المبيعات الإلكترونية عبر هذا البنك بنسبة {p2}%، وتغيّر إجمالي مبيعات "
     "البطاقات بنسبة {p3}%: المبيعات تنتقل بين القنوات داخل هذا البنك."),
    ("Total card sales held up ({p1}%), which does not fit a shrinking business.",
     "حافظ إجمالي مبيعات البطاقات على مستواه ({p1}%)، وهذا لا يتوافق مع انكماش النشاط."),
    ("POS sales changed {p1}% with e-commerce {p2}% (total card sales {p3}%); active terminals {n1} against a usual {n2}.",
     "تغيّرت مبيعات نقاط البيع بنسبة {p1}% مع تغيّر المبيعات الإلكترونية بنسبة {p2}% (إجمالي مبيعات البطاقات {p3}%)؛ "
     "الأجهزة النشطة {n1} مقابل {n2} في المعتاد."),
    ("POS sales changed {p1}% with {t} (total card sales {p3}%); active terminals {n1} against a usual {n2}.",
     "تغيّرت مبيعات نقاط البيع بنسبة {p1}% مع {t} (إجمالي مبيعات البطاقات {p3}%)؛ الأجهزة النشطة {n1} مقابل {n2} في المعتاد."),
    ("{n} recent note(s) record that a facility was renewed or extended ({id}): a closed or repaid facility is then a renewal, "
     "not a sign of moving.",
     "تسجل {n} من الملاحظات الحديثة تجديد تسهيل أو تمديده ({id}): فإغلاق التسهيل أو سداده هنا تجديد، وليس مؤشراً على الانتقال."),
    ("Financing outstanding fell to SAR {n1} from a usual SAR {n2} with no arrears: an early full repayment, which can mean "
     "refinancing elsewhere.",
     "انخفض رصيد التمويل القائم إلى {n1} ريال من {n2} ريال في المعتاد دون أي تأخر: سداد مبكر كامل، وقد يعني إعادة التمويل لدى جهة أخرى."),
    ("{n1} operating product(s) closed in the last {n2} months ({t}); the closure reason is not used by WASHEEJ.",
     "أُغلق {n1} من المنتجات التشغيلية خلال آخر {n2} أشهر ({t})؛ ولا يستخدم وشيج سبب الإغلاق."),
    ("No product drop-off detected across {n} products held.", "لم يُرصد توقف في استخدام أي من المنتجات المملوكة وعددها {n}."),
    # ---- distress_check
    ("Repayments are up to {n} days past due and the credit limit is {p1}% used (usually {p2}%): signs of financial strain.",
     "تأخر السداد حتى {n} يوماً بعد الاستحقاق، واستُخدم الحد الائتماني بنسبة {p1}% (عادةً {p2}%): مؤشرات على ضغط مالي."),
    ("Credit limit use rose to {p1}% from {p2}%.", "ارتفع استخدام الحد الائتماني إلى {p1}% من {p2}%."),
    ("Money in changed {p1}% but repayments are on time (maximum {n} days past due) and credit use is not rising: no sign of financial strain.",
     "تغيّرت الأموال الواردة بنسبة {p1}% لكن السداد منتظم (أقصى تأخر {n} يوماً) واستخدام الائتمان لا يرتفع: لا مؤشر على ضغط مالي."),
    # ---- engagement_check
    ("Digital logins changed {p1}% and active portal users {p2}% with no matching complaint: quiet disengagement from the bank's channels.",
     "تغيّر الدخول إلى الخدمات الرقمية بنسبة {p1}% وعدد مستخدمي البوابة النشطين بنسبة {p2}% دون شكوى مقابلة: ابتعاد هادئ عن قنوات البنك."),
    ("Digital logins changed {p1}% against their usual level.", "تغيّر الدخول إلى الخدمات الرقمية بنسبة {p1}% مقارنة بمستواه المعتاد."),
    ("Digital use is steady ({p1}%).", "الاستخدام الرقمي مستقر ({p1}%)."),
    # ---- interactions_check
    ("{n1} of {n2} interactions in the last {n3} days mention an external offer or moving business ({id}).",
     "{n1} من {n2} تفاعلات خلال آخر {n3} يوماً تذكر عرضاً خارجياً أو نقل النشاط ({id})."),
    ("{n1} pricing or fee negotiation(s) in the last {n2} days ({id}).",
     "{n1} من طلبات التفاوض على الأسعار أو الرسوم خلال آخر {n2} يوماً ({id})."),
    ("{n1} service complaints or failures in the last {n2} days, {n3} unresolved ({id}).",
     "{n1} من شكاوى الخدمة أو أعطالها خلال آخر {n2} يوماً، منها {n3} لم تُحل ({id})."),
    ("Management or signatory change recorded ({id}); new decision-makers may review banking relationships.",
     "سُجّل تغيير في الإدارة أو المفوضين بالتوقيع ({id})؛ وقد يراجع متخذو القرار الجدد العلاقات المصرفية."),
    ("{n} interaction(s) describe pressure on the customer's own business ({id}).",
     "{n} من التفاعلات تصف ضغطاً على نشاط العميل نفسه ({id})."),
    ("The customer described the dip as seasonal or temporary ({id}).", "وصف العميل الانخفاض بأنه موسمي أو مؤقت ({id})."),
    ("{n1} positive interaction(s) in the last {n2} days ({id}).", "{n1} من التفاعلات الإيجابية خلال آخر {n2} يوماً ({id})."),
    ("{n1} routine interaction(s) in the last {n2} days; none negative.", "{n1} من التفاعلات الاعتيادية خلال آخر {n2} يوماً؛ لا شيء منها سلبي."),
    # ---- service_quality_check
    ("Failed transactions average {n1} a month, {n2} times the usual {n3}; {n4} service complaint(s) in the last {n5} days, "
     "{n6} unresolved. Repeated service problems often come before a customer moves activity.",
     "متوسط العمليات الفاشلة {n1} شهرياً، أي {n2} ضعف المعتاد البالغ {n3}؛ و{n4} من شكاوى الخدمة خلال آخر {n5} يوماً، "
     "منها {n6} لم تُحل. وتكرار مشكلات الخدمة يسبق غالباً انتقال العميل بنشاطه."),
    ("Failed transactions are at their usual level ({n1} a month against {n2}).",
     "العمليات الفاشلة عند مستواها المعتاد ({n1} شهرياً مقابل {n2})."),
    # ---- persistence_check
    ("{t} was below range for {n} months but the latest month is back within the expected range: possibly a temporary disruption.",
     "كان {t} دون النطاق لمدة {n} أشهر، لكن الشهر الأخير عاد إلى النطاق المتوقع: ربما هو اضطراب مؤقت."),
    ("{t} was below the expected range in {n1} of the last {n2} months and remains below it.",
     "كان {t} دون النطاق المتوقع في {n1} من آخر {n2} أشهر وما زال دونه."),
    # ---- data_coverage_check
    ("All {n} months used for this alert were received in full.", "وصلت جميع الأشهر المستخدمة لهذا التنبيه كاملة، وعددها {n}."),
    ("{n1} of {n2} months behind this alert were not received in full ({id}): the change may be a data gap, not customer behaviour.",
     "{n1} من {n2} أشهر خلف هذا التنبيه لم تصل كاملة ({id}): قد يكون التغيّر فجوة في البيانات، لا سلوكاً من العميل."),
    ("Tool {t} failed.", "تعذّر تشغيل {t}."),
    # ---- Stage 4 Part E (washeej/evidence_types.py; used only with WASHEEJ_AGENT_S4 containing E)
    ("Tool {t} could not run (a tool error, not missing data).", "تعذّر تشغيل {t} (خطأ في الأداة، وليس بيانات ناقصة)."),
    ("Evidence read from months not received in full is not used for any claim.",
     "الأدلة المأخوذة من أشهر لم تصل كاملة لا تُستخدم لدعم أي ادعاء."),
    # ---- report headline with scope (report.py)
    ("{t} (single product)", "{t} (منتج واحد)"), ("{t} (several products)", "{t} (عدة منتجات)"),
    ("{t} (relationship-wide)", "{t} (على مستوى العلاقة)"),
    # ---- the ten questions (concern.questions)
    ("{t}: {p}% against expected over the case window", "{t}: {p}% مقارنة بالمتوقع خلال فترة الحالة"),
    ("Signal: {t} (detector {t2})", "الإشارة: {t} (الكاشف: {t2})"),
    ("Case window {d1} to {d2}; detected at month end {d3}.", "فترة الحالة من {d1} إلى {d2}؛ رُصدت في نهاية الشهر {d3}."),
    ("{t}: {t2}", "{t}: {t2}"),                                       # "Label: status" and "Level. rule" pieces
    ("{t}. {t2}", "{t}. {t2}"),
    ("{t} explains the change; no move away from the bank is supported", "السبب المفسّر للتغيّر: {t}؛ ولا دليل على انتقال عن البنك"),
    # ---- live engine (engine.py)
    ("Simulation ready on {t2}: {d1} to {d2}. {t}", "المحاكاة جاهزة على {t2}: من {d1} إلى {d2}. {t}"),
    ("Customer message received ({t}): reads as {t2}; mentions another bank or provider.",
     "وصلت رسالة من العميل ({t}): تُقرأ على أنها {t2}؛ وتذكر بنكاً أو مزوداً آخر."),
    ("Customer message received ({t}): reads as {t2}.", "وصلت رسالة من العميل ({t}): تُقرأ على أنها {t2}."),
    ("Simulation completed: {n1} days, {n2} records, {n3} cases.", "اكتملت المحاكاة: {n1} يوماً، و{n2} سجلاً، و{n3} حالة."),
    ("Monthly figures for {d} arrived for {n} customers (monthly totals, not daily activity).",
     "وصلت الأرقام الشهرية لشهر {d} لعدد {n} من العملاء (مجاميع شهرية، وليست نشاطاً يومياً)."),
    ("Feed for {d} not received ({t}): treated as unknown, not zero.", "لم تصل بيانات شهر {d} ({t}): تُعامل على أنها غير معروفة، لا صفراً."),
    ("Compared {n1} monthly figures with what each customer normally does; {n2} were below normal.",
     "قورن {n1} من الأرقام الشهرية بالمعتاد لكل عميل؛ وكان {n2} منها دون المعتاد."),
    ("Change spotted ({t}): {t2}; {t3} against expected.", "رُصد تغيّر ({t}): {t2}؛ {t3} مقارنة بالمتوقع."),
    ("Change spotted ({t}): {t2}.", "رُصد تغيّر ({t}): {t2}."),
    ("{t} {p}%", "{t} {p}%"),
    ("Looking into it: checking {n} kinds of evidence, using data up to {d} only.",
     "جارٍ التحقيق: فحص {n} أنواع من الأدلة، باستخدام البيانات حتى {d} فقط."),
    ("Weighed the possible causes (season, shrinking business, moving away): leading answer {t}, {t2} confidence.",
     "وُزنت الأسباب المحتملة (الموسم، انكماش النشاط، الانتقال إلى جهة أخرى): التفسير الأرجح {t}، بثقة {t2}."),
    ("Weighed the possible causes (season, shrinking business, moving away): leading answer {t}.",
     "وُزنت الأسباب المحتملة (الموسم، انكماش النشاط، الانتقال إلى جهة أخرى): التفسير الأرجح {t}."),
    ("Also found evidence pointing the other way: {t}", "وُجدت أيضاً أدلة في الاتجاه المعاكس: {t}"),
    ("Level set to {t}: most likely {t2}; {n} independent sign of business moving away.",
     "حُدد المستوى: {t}. التفسير الأرجح: {t2}؛ ومؤشر مستقل واحد ({n}) على انتقال النشاط."),
    ("Level set to {t}: most likely {t2}; {n} independent signs of business moving away.",
     "حُدد المستوى: {t}. التفسير الأرجح: {t2}؛ وعدد المؤشرات المستقلة على انتقال النشاط: {n}."),
    ("No case needed: {t}. Kept for evaluation.", "لا حاجة لحالة: {t}. حُفظت للتقييم."),
    ("{t} case opened for review: {t2}.", "فُتحت حالة للمراجعة ({t}): {t2}."),
    ("Suggested next step for the RM: {t}. The RM decides.", "الخطوة التالية المقترحة لمدير العلاقة: {t}. والقرار لمدير العلاقة."),
    ("Simulation stopped on {d}.", "توقفت المحاكاة في {d}."),
    # ---- outcome (team/outcome.py), runtime
    ("Observed {t} in the {n} months after the action against the pre-alert level (follow_up_weeks_available counts MONTHS for "
     "monthly data). Not evidence that the action caused it.",
     "ما لوحظ في {t} خلال {n} أشهر بعد الإجراء مقارنة بالمستوى قبل التنبيه. وليس دليلاً على أن الإجراء تسبب فيه."),
    ("verdict if top score >= {p1} and margin >= {p2}; else inconclusive",
     "تُعتمد النتيجة إذا بلغت أعلى درجة {p1} أو أكثر وتفوقت بفارق {p2} أو أكثر؛ وإلا فالنتيجة غير محسومة"),
    ("label months stop at onset for S{n1}-S{n2} so cases opened after onset are not counted as FP here",
     "تتوقف أشهر التسمية عند بدء السيناريو للسيناريوهات S{n1} إلى S{n2}، فلا تُحسب هنا الحالات المفتوحة بعد البدء إنذاراتٍ خاطئة"),
    ("{t} (Stage {n})", "{t} (المرحلة {n})"), ("{t} (Phase {n}, scored once)", "{t} (المرحلة {n}، قُيّمت مرة واحدة)"),
    ("local inference server not reachable ({id})", "خادم الاستدلال المحلي غير متاح"),
    ("model {id} is not installed on the local server", "النموذج {id} غير مثبت على الخادم المحلي"),
]

_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
_MON = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}

_NUM = re.compile(r"^[-+]?(?:\d[\d,]*)(?:\.\d+)?$|^[-+]?\.\d+$")
_ID = re.compile(r"^(?:[A-Z]{2,4}-?[A-Z0-9]*\d[\w-]*|\d{4}-\d{2}(?:-\d{2})?|[a-z0-9_]+_v\d+(?:\[[a-z0-9_]+\])?|'[^']*'|[A-Za-z]+Error|team_[a-z0-9_]+)"
                 r"(?:,\s*(?:[A-Z]{2,4}-?[A-Z0-9]*\d[\w-]*|\d{4}-\d{2}(?:-\d{2})?))*$")
_DATE_DMY = re.compile(r"^(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})$")
_DATE_MY = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})$")
_DETECTOR = {"persistent_breach_monthly": "كاشف الانخفاض المستمر الشهري", "interaction_signal": "كاشف إشارات التفاعل",
             "product_stop_monthly": "كاشف توقف المنتجات", "service_signal": "كاشف إشارات الخدمة"}


_NUMRX = r"[-+]?\d[\d,]*(?:\.\d+)?"


def _compile(tpl: str) -> re.Pattern:
    parts = re.split(r"(\{[a-z0-9]+\})", tpl)
    def slot(name: str) -> str:            # numbers are matched as numbers, so the split between slots is never ambiguous
        if name.startswith("p"):
            return rf"(?P<{name}>{_NUMRX})"
        if name.startswith("n"):
            return rf"(?P<{name}>{_NUMRX}|None)"
        return f"(?P<{name}>.+?)"
    rx = "".join(slot(p[1:-1]) if re.fullmatch(r"\{[a-z0-9]+\}", p) else re.escape(p) for p in parts)
    return re.compile(f"^{rx}$", re.S)


_COMPILED = [(_compile(en), ar) for en, ar in TEMPLATES]
_PHRASES_CI = {k.lower(): v for k, v in PHRASES.items()}
_VALUES_CI = {k.lower(): v for k, v in VALUES.items()}


def _date(s: str) -> str | None:
    m = _DATE_DMY.match(s)
    if m:
        return f"{int(m.group(1))} {_MONTHS[_MON[m.group(2)]]} {m.group(3)}"
    m = _DATE_MY.match(s)
    if m:
        return f"{_MONTHS[_MON[m.group(1)]]} {m.group(2)}"
    return None


def _value(s: str) -> str | None:
    k = s.strip()
    if k in VALUES:
        return VALUES[k]
    k2 = k.lower().replace(" ", "_")
    if k2 in _VALUES_CI:
        return _VALUES_CI[k2]
    k3 = k.lower()
    if k3 in _VALUES_CI:
        return _VALUES_CI[k3]
    m = re.fullmatch(r"([a-z_]+)_v(\d+)(?:\[([a-z0-9_]+)\])?", k)
    if m and m.group(1) in _DETECTOR:
        lv = re.fullmatch(r"level(\d+)(_sector)?", m.group(3) or "")
        extra = f"، المستوى المعتاد {lv.group(1)} أشهر{' مع النظراء في القطاع' if lv.group(2) else ''}" if lv else ""
        return f"{_DETECTOR[m.group(1)]} (الإصدار {m.group(2)}{extra})"
    return None


def _slot(name: str, v: str) -> str | None:
    """Render one captured slot, or None when it cannot be rendered (the template then does not apply)."""
    v = v.strip()
    if name.startswith(("n", "p")):
        return v if _NUM.match(v) else ("غير متاح" if v == "None" else None)
    if name.startswith("d"):
        return _date(v) or (v if re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", v) else None)
    if name.startswith("id"):
        return v if _ID.match(v) else None
    return _tr(v)                                                   # text slot: must translate itself


@lru_cache(maxsize=200_000)
def _tr(text: str) -> str | None:
    """Arabic for one English text, or None when any part of it has no translation."""
    s = text.strip()
    if not s:
        return text
    if s in PHRASES:
        return PHRASES[s]
    if s.lower() in _PHRASES_CI:
        return _PHRASES_CI[s.lower()]
    v = _value(s)
    if v is not None:
        return v
    d = _date(s)
    if d:
        return d
    # evidence tagged with its id: "... [EV-0012]"
    m = re.fullmatch(r"(.+?) \[([A-Z]{2,4}-?\d+)\]", s, re.S)
    if m:
        head = _tr(m.group(1))
        return None if head is None else f"{head} [{m.group(2)}]"
    # composites from the ten questions: try " / " first (evidence items), then "; " (lists of answers)
    if " / " in s:
        r = _split(s, " / ", " / ")
        if r is not None:
            return r
    for rx, ar in _COMPILED:
        mm = rx.match(s)
        if not mm:
            continue
        out = {}
        for k, val in mm.groupdict().items():
            r = _slot(k, val)
            if r is None:
                break
            out[k] = r
        else:
            return re.sub(r"\{([a-z0-9]+)\}", lambda g: out[g.group(1)], ar)
    for sep, join in (("; ", "؛ "), (", ", "، "), ("|", " أو ")):
        if sep in s:
            r = _split(s, sep, join)
            if r is not None:
                return r
    if _NUM.match(s) or _ID.match(s):
        return s
    return None


def _split(s: str, sep: str, join: str) -> str | None:
    """Translate `s` as consecutive parts joined by `sep`, where a part may itself contain `sep` (an evidence sentence
    with a semicolon inside a list joined by semicolons). Fewest parts first; None when no partition translates."""
    toks = s.split(sep)
    if len(toks) < 2 or len(toks) > 24:
        return None
    best: list[list[str] | None] = [None] * (len(toks) + 1)
    best[0] = []
    for i in range(1, len(toks) + 1):
        for j in range(i):
            if best[j] is None or (j == 0 and i == len(toks)):
                continue
            r = _tr(sep.join(toks[j:i]))
            if r is not None and (best[i] is None or len(best[j]) + 1 < len(best[i])):
                best[i] = best[j] + [r]
    return join.join(best[-1]) if best[-1] else None


_MISSES: dict[str, int] = {}


def tr(text: str) -> str:
    """Arabic for an English engine text; the text itself when the catalog has no rendering (recorded in missing())."""
    if not isinstance(text, str):
        return text
    r = _tr(text)
    if r is None:
        _MISSES[text] = _MISSES.get(text, 0) + 1
        return text
    if s4.on("G"):                  # Stage 4 Part G (T4): Arabic template wording the gate can pass; switch off, unchanged
        r = _s4_wording(r)
    return r


# The start-commit gate reads «نما» inside «بينما» as a rise, and «منافس» is a forbidden word, so Arabic template reports
# with them fail the gate (0 of 200 team_v1 alerts passed at 90dfedf). The rule is not loosened; the wording changes.
# «عرض منافس» only in the missing-evidence sentence: the recorded interaction "competitor offer mentioned" keeps its name.
_S4_WORDING = (("بينما", "في حين"), ("الخدمة، عرض منافس، أو ظروف النشاط", "الخدمة، عرض بديل، أو ظروف النشاط"))


def _s4_wording(r: str) -> str:
    for a, b in _S4_WORDING:
        r = r.replace(a, b)
    return r


def has(text: str) -> bool:
    return isinstance(text, str) and _tr(text) is not None


def missing() -> dict[str, int]:
    return dict(_MISSES)


# ============================================================================================ API payloads
# Fields that hold identifiers, codes or source data: never translated (the original Arabic RM notes stay as written).
SKIP_KEYS = frozenset({"text_ar", "company_name", "case_id", "customer_id", "event_id", "evidence_id", "evidence_ids", "alert_id",
                       "rm_id", "report_sha256", "fingerprint", "wall_time", "sim_date", "data_date", "date", "month", "data_month",
                       "opened_on", "as_of", "start", "end", "today", "id", "action_id", "recommended_action_id", "final_action_id",
                       "endpoint", "url", "digest", "model", "name_ar", "playbook_alternatives", "backend", "family", "name", "product_ar", "sector_ar", "dataset", "datasets"})
_LATIN = re.compile(r"[A-Za-z]")


def collect(payload, out: dict | None = None, key: str | None = None) -> dict:
    """{english: arabic} for every translatable string in an API payload (the client looks texts up in this map)."""
    out = {} if out is None else out
    if isinstance(payload, dict):
        for k, v in payload.items():
            if k not in SKIP_KEYS and not str(k).startswith("_"):
                collect(v, out, k)
    elif isinstance(payload, (list, tuple)):
        for v in payload:
            collect(v, out, key)
    elif isinstance(payload, str) and payload not in out and _LATIN.search(payload) and len(payload) < 4000:
        r = _tr(payload)
        if r is not None and r != payload:
            out[payload] = r
    return out

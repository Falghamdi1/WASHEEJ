# Discovery questions for STC Bank | أسئلة الاستكشاف لبنك STC

**SYNTHETIC DATA ONLY.** WASHEEJ has been built and tested on fictional, generated data only. These questions are what we need to
learn before any pilot could be designed. They ask; they claim nothing. Program Stage 8, B5.

**بيانات اصطناعية فقط.** بُني وَشيج واختُبر على بيانات مولَّدة وهمية فقط. هذه الأسئلة هي ما نحتاج إلى معرفته قبل تصميم أي تجربة،
وهي أسئلة لا ادعاءات.

---

## English

### Data
1. Which corporate activity data exist, and at what grain: transactions, monthly aggregates, balances, payroll files, card and
   point-of-sale sales, product holdings, RM interactions?
2. How far back does consistent history go, and where are the breaks (system changes, mergers, re-segmentation)?
3. Can transfers to a customer's own accounts at other banks be identified, even only as a flag?
4. How are customers grouped into companies and groups, and is the sector recorded for each?
5. Which fields are often missing or late, and how is a missing feed told apart from a true zero?

### Integration
6. Where would WASHEEJ read data from: a data warehouse, a reporting extract, or a scheduled file?
7. Which RM systems hold the case work today (CRM, workflow, email), and should WASHEEJ link to them or stand alone in a pilot?
8. Which identity system should staff sign in with?

### Segments and frequency
9. Which corporate segments matter most for relationship loss: large corporate, mid-market, small business, by sector or region?
10. How often should the view refresh: daily, weekly or monthly? How quickly must an RM see a new case?

### Risk definitions
11. What does the bank call relationship deterioration: a fall in balances, in transaction share, in products, a closed account?
12. Which events already count as a loss, and how are they recorded, if at all?
13. Which calendar effects does the bank already adjust for (Ramadan, Eid, salary days, sector seasons)?

### False-alert tolerance
14. How many cases per RM per week or month are useful before they become noise?
15. Which is worse for the bank: a missed deterioration or a wasted RM review? How would the bank weigh them?

### RM workflow
16. What does an RM do today when they suspect a relationship is weakening? Who else is involved?
17. Which steps need a supervisor's approval?
18. What must never be done automatically (for example contact, pricing offers, limit changes)?

### Hosting and security
19. Where could a pilot run: inside the bank's own environment, on bank-managed cloud, or elsewhere?
20. Can a local open-weight language model run inside the bank, or must the agent use templates only?
21. Which security, data-protection and model-risk reviews would a pilot need, and who owns them?
22. Which data may leave a production system for a pilot, and in what form (pseudonymous, aggregated)?

### Pilot success
23. What would the bank need to see to call a pilot useful: RM feedback, cases confirmed on review, time saved, something else?
24. Who would judge it, and over what period?
25. What would make the bank stop a pilot early?

---

## العربية

### البيانات
1. ما بيانات نشاط الشركات المتاحة، وبأي مستوى من التفصيل: معاملات، أم مجاميع شهرية، أم أرصدة، أم ملفات رواتب، أم مبيعات البطاقات
   ونقاط البيع، أم المنتجات، أم تواصل مدير العلاقة؟
2. إلى أي مدى يمتد التاريخ المتّسق، وأين الانقطاعات (تغيير الأنظمة، الاندماجات، إعادة التقسيم)؟
3. هل يمكن تمييز التحويلات إلى حسابات العميل نفسه في بنوك أخرى، ولو بعلامة فقط؟
4. كيف يُجمَّع العملاء في شركات ومجموعات، وهل يُسجَّل القطاع لكل عميل؟
5. ما الحقول التي تغيب أو تتأخر كثيرًا، وكيف يُفرَّق بين بيانات لم تصل وقيمة صفر حقيقية؟

### الربط
6. من أين سيقرأ وَشيج البيانات: مستودع البيانات، أم مستخرج تقارير، أم ملف مجدول؟
7. ما الأنظمة التي يُدار فيها عمل مدير العلاقة اليوم (إدارة علاقات العملاء، سير العمل، البريد)، وهل يرتبط وَشيج بها في التجربة
   أم يعمل مستقلًا؟
8. بأي نظام هوية يدخل الموظفون؟

### الشرائح والتكرار
9. أي شرائح الشركات أهم عند خسارة العلاقة: الشركات الكبرى، أم المتوسطة، أم الصغيرة، وبحسب القطاع أو المنطقة؟
10. كم مرة يجب أن تتحدّث الصورة: يوميًا، أم أسبوعيًا، أم شهريًا؟ وما أقصى وقت مقبول ليرى مدير العلاقة حالة جديدة؟

### تعريفات المخاطر
11. ماذا يعني البنك بتراجع العلاقة: انخفاض الأرصدة، أم حصة المعاملات، أم المنتجات، أم إغلاق حساب؟
12. ما الأحداث التي تُعدّ خسارة اليوم، وكيف تُسجَّل إن سُجِّلت؟
13. ما آثار التقويم التي يعدّلها البنك اليوم (رمضان، العيد، أيام الرواتب، مواسم القطاعات)؟

### تحمّل التنبيهات الخاطئة
14. كم حالة لكل مدير علاقة في الأسبوع أو الشهر تبقى مفيدة قبل أن تصبح ضجيجًا؟
15. أيهما أسوأ للبنك: تراجع لم يُرصد، أم مراجعة ضائعة من مدير العلاقة؟ وكيف يوازن البنك بينهما؟

### عمل مدير العلاقة
16. ماذا يفعل مدير العلاقة اليوم حين يشكّ في ضعف علاقة؟ ومن غيره يشارك؟
17. ما الخطوات التي تحتاج موافقة المشرف؟
18. ما الذي يجب ألا يحدث آليًا أبدًا (مثل التواصل مع العميل، أو عروض الأسعار، أو تغيير الحدود)؟

### الاستضافة والأمن
19. أين يمكن أن تعمل التجربة: داخل بيئة البنك، أم في سحابة يديرها البنك، أم في مكان آخر؟
20. هل يمكن تشغيل نموذج لغوي مفتوح محليًا داخل البنك، أم يجب أن يعمل الوكيل بالقوالب فقط؟
21. ما مراجعات الأمن وحماية البيانات ومخاطر النماذج التي تحتاجها التجربة، ومن المسؤول عنها؟
22. ما البيانات التي يجوز أن تخرج من أنظمة الإنتاج للتجربة، وبأي شكل (بمعرّفات مستعارة، أو مجمّعة)؟

### نجاح التجربة
23. ماذا يحتاج البنك أن يرى ليعدّ التجربة مفيدة: ملاحظات مديري العلاقات، أم حالات تأكدت بالمراجعة، أم وقت مُوفَّر، أم غير ذلك؟
24. من يحكم على ذلك، وخلال أي مدة؟
25. ما الذي يجعل البنك يوقف التجربة مبكرًا؟

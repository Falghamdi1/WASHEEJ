# Pilot proposal | مقترح تجربة

**This is a proposal, not an agreement. هذا مقترح، وليس اتفاقًا.**

**SYNTHETIC DATA ONLY.** Everything WASHEEJ has shown so far comes from fictional, generated data. Nothing here promises a result,
a date or a cost, and nothing is a compliance claim. Program Stage 8, B6. Every detail below is open to the bank's own rules and
reviews.

**بيانات اصطناعية فقط.** كل ما عرضه وَشيج حتى الآن مأخوذ من بيانات مولَّدة وهمية. لا يعد هذا المقترح بنتيجة ولا بموعد ولا بتكلفة،
ولا يتضمن أي ادعاء بالامتثال. كل تفصيل فيه قابل للتعديل وفق قواعد البنك ومراجعاته.

---

## English

### Purpose
Learn, on the bank's own history and with the bank's own RMs, whether WASHEEJ's cases and explanations help RMs notice and
understand weakening corporate relationships, and at what cost in RM time. The pilot is meant to answer that question honestly,
including if the answer is no.

### Proposed shape
- **Shadow mode.** WASHEEJ runs beside today's process. Its cases go to a small group of RMs and supervisors chosen by the bank;
  nothing it produces reaches a customer, and no existing process changes.
- **Inside the bank.** It runs in an environment the bank controls, on data the bank prepares. Only pseudonymous ids and
  aggregates reach the language model, which runs locally, or the agent uses templates only.
- **A person decides every step.** RMs approve, edit or dismiss each recommendation with a reason; supervisor approval applies
  where the bank requires it. Nothing contacts a customer automatically.
- **One segment first,** chosen by the bank.

### Steps
1. **Discovery:** answer the questions in `05_Discovery_Questions.md` with the bank's data, risk and RM teams.
2. **Data fit:** map the bank's fields to what WASHEEJ reads; report what is missing rather than fill it in.
3. **Back-test on history:** run WASHEEJ on past months and compare its cases with what the bank later knew, using measures agreed
   in advance and written down before anyone looks at results.
4. **Shadow run:** RMs review live cases and record their decisions and reasons.
5. **Joint review:** the bank and the team read the results together and decide whether to stop, change or continue.

### How success is judged
Measures and thresholds are set by the bank before step 3 and are not changed afterwards. Candidates to discuss: how many cases
RMs confirm on review; deteriorations the bank found that WASHEEJ missed; RM time per case; how often the report was clear enough
to act on. None of these is promised.

### Stop conditions (proposed)
The bank can stop at any time. Proposed reasons to stop early: any sign of customer data leaving the agreed environment; cases that
RMs find mostly unhelpful; any report that states a figure not in the evidence.

### What WASHEEJ would need from the bank
A sponsor and a contact in data, risk, security and the RM team; prepared historical and current data for the chosen segment; an
environment to run in; RM and supervisor time for reviews.

### What the team would provide
The software and its documentation; data mapping; the back-test; support during the shadow run; a written report of results,
including what did not work.

---

## العربية

### الهدف
أن نعرف، على تاريخ البنك نفسه ومع مديري علاقاته، هل تساعد حالات وَشيج وتفسيراته مديري العلاقات على ملاحظة ضعف علاقات الشركات
وفهم أسبابه، وما كلفة ذلك من وقتهم. الغرض من التجربة الإجابة عن هذا السؤال بصدق، حتى لو كانت الإجابة لا.

### الشكل المقترح
- **تشغيل موازٍ.** يعمل وَشيج بجانب الإجراءات الحالية. تذهب حالاته إلى مجموعة صغيرة من مديري العلاقات والمشرفين يختارها البنك،
  ولا يصل شيء منه إلى أي عميل، ولا يتغيّر أي إجراء قائم.
- **داخل البنك.** يعمل في بيئة يتحكم فيها البنك، على بيانات يعدّها البنك. لا يصل إلى النموذج اللغوي إلا معرّفات مستعارة وبيانات
  مجمّعة، والنموذج يعمل محليًا، أو يعمل الوكيل بالقوالب فقط.
- **الإنسان يقرّر كل خطوة.** يعتمد مدير العلاقة كل توصية أو يعدّلها أو يرفضها مع ذكر السبب، وتُطلب موافقة المشرف حيث يشترطها
  البنك. لا تواصل آلي مع أي عميل.
- **شريحة واحدة أولًا،** يختارها البنك.

### الخطوات
1. **الاستكشاف:** الإجابة عن الأسئلة في `05_Discovery_Questions.md` مع فرق البيانات والمخاطر ومديري العلاقات في البنك.
2. **ملاءمة البيانات:** ربط حقول البنك بما يقرؤه وَشيج، والإبلاغ عن الناقص بدل تعويضه.
3. **اختبار على التاريخ:** تشغيل وَشيج على أشهر سابقة ومقارنة حالاته بما عرفه البنك لاحقًا، بمقاييس يُتفق عليها وتُكتب قبل الاطلاع
   على أي نتيجة.
4. **تشغيل موازٍ:** يراجع مديرو العلاقات الحالات الحية ويسجّلون قراراتهم وأسبابها.
5. **مراجعة مشتركة:** يقرأ البنك والفريق النتائج معًا، ويقرّرون الإيقاف أو التعديل أو الاستمرار.

### كيف يُحكم على النجاح
يحدّد البنك المقاييس وحدودها قبل الخطوة الثالثة، ولا تتغيّر بعد ذلك. أمثلة للنقاش: عدد الحالات التي يؤكدها مديرو العلاقات بالمراجعة،
وحالات التراجع التي عرفها البنك ولم يرصدها وَشيج، ووقت مدير العلاقة لكل حالة، ومدى وضوح التقرير للتصرف بناءً عليه. لا نعد بأي منها.

### شروط الإيقاف (مقترحة)
يمكن للبنك الإيقاف في أي وقت. أسباب مقترحة للإيقاف المبكر: أي مؤشر على خروج بيانات العملاء من البيئة المتفق عليها، أو حالات يجدها
مديرو العلاقات غير مفيدة في معظمها، أو أي تقرير يذكر رقمًا ليس في الأدلة.

### ما يحتاجه وَشيج من البنك
راعٍ للتجربة، ونقطة تواصل في البيانات والمخاطر والأمن وفريق مديري العلاقات، وبيانات تاريخية وحالية مُعدّة للشريحة المختارة، وبيئة
تشغيل، ووقت من مديري العلاقات والمشرفين للمراجعة.

### ما يقدّمه الفريق
البرنامج ووثائقه، وربط البيانات، والاختبار على التاريخ، والدعم أثناء التشغيل الموازي، وتقريرًا مكتوبًا بالنتائج، بما فيها ما لم ينجح.

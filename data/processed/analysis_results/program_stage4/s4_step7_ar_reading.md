# Stage 4 step 7: twelve Arabic drafts to read (SYNTHETIC DATA — fictional customers, not STC Bank data)

Dataset `team_s4h_central_1`, qwen3:8b, switches off while drafting; chosen by seed 20261214. Gate = the gate the run used.

## ALM-01699 (inconclusive)

**Arabic** (final report (passed the gate))

غير محسوم: نحتاج أدلة إضافية

- البيانات تشير إلى تقلبات في تدفق الأموال، حيث انخفضت مدخلات المال بنسبة -14.0% وانخفضت المدفوعات التشغيلية بنسبة -10.1%، مما يشير إلى تقلص في النشاط التجاري. `INF-1`
- البيانات تشير إلى أن العميل لم يقم بتحويلات كبيرة إلى حسابات أخرى في البنوك، حيث بلغت التحويلات الشهرية إلى حسابات أخرى 145849.0 ريال مقابل 162669.0 ريال في المتوسط. `TRA-1`
- العميل أغلق منتجًا واحدًا (WCF) في الست أشهر الماضية، مما قد يشير إلى تغير في استخدام المنتجات. `PRO-1`
- الاستخدام الرقمي ثابت، حيث ارتفع بنسبة 1.2%، مما يشير إلى استمرار النشاط. `ENG-1`

التحقيق غير واضح، لذا يجب متابعة التحقيق وجمع الأدلة المفقودة.

**English draft of the same case** (final report (passed the gate))

Inconclusive: more evidence needed

- The customer's inflow amount decreased by -18.3% compared to sector expectations, suggesting a potential seasonal or contraction trend. `BAS-1`
- The customer's inflow amount decreased by -11.5% compared to its own level, indicating a potential contraction or deterioration. `SEC-1`
- Money in decreased by -14.0% and operating payments decreased by -10.1%, which supports a contraction trend. `INF-1`
- There is no significant increase in transfers to other banks, suggesting the relationship is not moving to another bank. `TRA-1`
- One operating product (WCF) was closed in the last 6 months, but the closure reason is not available for analysis. `PRO-1`
- Digital logins and active users have remained stable, indicating no significant deterioration in engagement. `ENG-1`

## ALM-01913 (deterioration)

**Arabic** (model's last output (blocked by the gate))

تراجع محتمل في العلاقة (عدة منتجات)

- العمليات النقدية مستقرة (6.2%)، مع تغير محدود في المدفوعات التشغيلية (-0.2%)، مما يشير إلى أن التغير مقتصر على منتج واحد. `INF-1`
- العمليات الائتمانية (POS + التجارة الإلكترونية) كانت أقل من النطاق المتوقع في 2 من آخر 3 أشهر وظلّت كذلك. `PER-1`
- العميل لم يُظهر أي تراجع ملحوظ مقارنة مع قطاعه (7.2% مقابل 27.8%)، مما يشير إلى أن التغير ليس مرتبطًا بالقطاع. `SEC-1`
- هناك تفاعل واحد في آخر 120 يومًا يشير إلى عرض خارجي أو نقل الأعمال (الحدث EV-004762)، مما يدعم تدهور العلاقة. `INT-1`

جمع الأدلة المفقودة، مثل الأسباب الكامنة وراء التغير (الأسعار، الخدمة، عرض منافس، أو الظروف التجارية).

Gate failures: statement 2: 7.2% is stated in the opposite direction to the cited evidence; free text 0: forbidden claim 'منافس'

**English draft of the same case** (final report (passed the gate))

Possible relationship deterioration (several products)

- Card sales (POS + e-commerce) was below the expected range in 2 of the last 3 months and remains below it. `PER-1`
- 1 of 1 interactions in the last 120 days mention an external offer or moving business (EV-004762). `INT-1`
- The customer (7.2%) and its sector (median 27.8%) show no material drop. `SEC-1`
- Money in is steady (6.2%): the change is confined to one product. `INF-1`
- Tool baseline_calendar_check failed. `BAS-ERR`

## ALM-01930 (deterioration)

**Arabic** (final report (passed the gate))

تراجع محتمل في العلاقة (عدة منتجات)

- التدفق النقدي انخفض بنسبة -43.0%، مما يشير إلى تقلبات في نشاط العملاء. `INF-1,DIS-1`
- العملاء لم يشهدوا زيادة في التحويلات إلى حسابات أخرى، مما يشير إلى عدم تغيير في نشاطهم. `TRA-1`
- هناك 2 شكاوى في الخدمة مع 1 غير مُحلّة، مما يشير إلى تدهور في تجربة العملاء. `INT-1`
- الانخفاض في التدفق النقدي لا يرتبط بزيادة في الديون أو تأخير في السداد. ``

استمرار مراقبة التدفق النقدي والشكاوى، مع تقييم الأسباب المحتملة للانخفاض.

**English draft of the same case** (final report (passed the gate))

Possible relationship deterioration (several products)

- The customer's inflow has decreased by -43.0% compared to the previous period, which is a strong indicator of potential business contraction. `INF-1,DIS-1`
- There is no significant increase in transfers to other banks, suggesting the customer is not actively moving their business elsewhere. `TRA-1`
- The customer has experienced a -35.3% change in inflow against its own historical levels, indicating a significant deviation from its usual performance. `SEC-1`
- There are 2 unresolved service complaints, which may indicate dissatisfaction with the service quality. `INT-1`
- The seasonal adjustment suggests that the customer's inflow is -32.1% against sector expectations, which could be due to seasonal factors. `BAS-1`

## ALM-03089 (deterioration)

**Arabic** (final report (passed the gate))

تراجع محتمل في العلاقة (عدة منتجات)

- البيانات تشير إلى تراجع في مبلغ الرواتب المدفوع من خلال البنك بنسبة -25.5% مقارنةً بالمستوى الخاص بالعميل، بينما يبلغ التراجع في القطاع -0.2% (113 شركة). `SEC-1`
- العميل يدفع رواتب 510 موظفًا فقط مقابل 819 موظفًا عادةً (-37.7%)، بينما يبلغ عدد الموظفين المسجلين 757. `PRO-1`
- العميل لديه تفاعل واحد من بين اثنين في آخر 120 يومًا يشير إلى عرض خارجي أو نقل الأعمال (الحدث EV-007765). `INT-1`
- العميل لديه تفاعل واحد يصف ضغطًا على عمله الخاص (الحدث EV-008341). `INT-2`

استمرار مراقبة التحول في الأداء المالي والتحقيق في أسباب التراجع في عدد الموظفين المدفوعين من خلال البنك.

**English draft of the same case** (final report (passed the gate))

Possible relationship deterioration (several products)

- Payroll through the bank is -25.3% against the expectation that already allows for sector peers in the same months. `BAS-1`
- Payroll through this bank now covers 510 employees against a usual 819 (-37.7%), while the company's recorded headcount is 757. `PRO-1`
- 1 of 2 interactions in the last 120 days mention an external offer or moving business. `INT-1`
- A shrinking business usually still pays its remaining staff here; payroll leaving faster than the business points elsewhere. `PRO-2`

## ALM-03254 (contraction)

**Arabic** (model's last output (blocked by the gate))

انكماش محتمل في النشاط (عدة منتجات)

- التدفق النقدي انخفض بنسبة -41.8%، ودفعات التشغيل انخفضت بنسبة -39.3%، مما يشير إلى تقلص في النشاط التجاري. `INF-1`
- التدفق النقدي انخفض بنسبة -42.5% مقارنة بالفترة نفسها من العام الماضي، مما يشير إلى تراجع ملحوظ. `BAS-2`
- العميل انخفض بنسبة -37.7% مقارنة بمستوى نفسه، بينما كان متوسط القطاع عند -0.2%، مما يشير إلى تغير خاص بالعميل. `SEC-1`
- العميل أغلق منتجًا واحدًا (WCF) في الست أشهر الماضية، مما يشير إلى تقلص في النشاط. `PRO-1`

التحقق من صحة التقلص من خلال مراجعة تقارير الأعمال والظروف الاقتصادية التي قد تؤثر على العميل.

Gate failures: statement 2: 0.2% is stated in the opposite direction to the cited evidence

**English draft of the same case** (final report (passed the gate))

Likely business contraction (several products)

- Inflow amounts have decreased by -41.8% and operating payments have decreased by -39.3%, indicating a shrinking business. `INF-1`
- The customer's inflow is -37.8% against sector expectations and -42.5% against the same months last year, showing a consistent decline. `BAS-1,BAS-2`
- The customer is -37.7% against its own level, while the sector median is -0.2%, indicating a customer-specific decline. `SEC-1`
- One operating product (WCF) was closed in the last 6 months, which may indicate a shift in the customer's business focus. `PRO-1`
- Digital logins have decreased by -4.8%, but active users have remained stable, suggesting no significant deterioration in engagement. `ENG-1`

## ALM-03291 (inconclusive)

**Arabic** (model's last output (blocked by the gate))

غير محسوم: نحتاج أدلة إضافية

- البيع عبر نقاط البيع تراجع بنسبة -44.2% مقارنة بمستوى العميل نفسه، بينما يرتفع متوسط قطاع بنسبة 1.7% (89 عميلًا): تغيير خاص بالعميل. `SEC-1`
- البيع عبر نقاط البيع تراجع بنسبة -45.5% مقارنة بالتوقعات التي تأخذ في الاعتبار متوسط قطاع في نفس الأشهر (لا توجد أحداث هجري في الفترة). `BAS-1`
- البيع عبر نقاط البيع تراجع بنسبة -42.8% مقارنة بالفترة نفسها من العام الماضي: العام الماضي لم يكن لديه هذا التراجع. `BAS-2`
- البيع عبر نقاط البيع تراجع بنسبة -43.2% بينما يرتفع مبيعات التجارة الإلكترونية عبر هذا البنك بنسبة 3307.4%؛ مبيعات البطاقات تراجعت بنسبة 3.0%: التحويلات بين القنوات داخل البنك. `PRO-1`
- البيع عبر نقاط البيع تراجع بنسبة -43.2% بينما تبقى مبيعات البطاقات في مستوى مستقر (3.0%)، مما لا يناسب تراجع في حجم العمل. `PRO-2`

جمع الأدلة المفقودة: سبب التغيير (الأسعار، الخدمة، أو الظروف التجارية) والنشاط في البنوك الأخرى (غير مرئي لهذا البنك).

Gate failures: statement 3: 3% is stated in the opposite direction to the cited evidence

**English draft of the same case** (final report (passed the gate))

Inconclusive: more evidence needed

- The customer's POS sales decreased by -44.2% against its own level, while the sector median increased by 1.7% (89 peers), indicating a customer-specific change. `SEC-1`
- POS sales decreased by -45.5% against sector peers in the same months, with no Hijri events in the window. `BAS-1`
- POS sales also decreased by -42.8% compared to the same months last year, which had no such dip. `BAS-2`
- POS sales decreased by -43.2%, while e-commerce sales through this bank increased by 3307.4%, and total card sales increased by 3.0%, indicating a shift in sales channels within this bank. `PRO-1`
- Total card sales held up by 3.0%, which does not fit a shrinking business. `PRO-2`
- The customer's activity at other banks is not visible to this bank. ``

## ALM-03374 (contraction)

**Arabic** (final report (passed the gate))

انكماش محتمل في النشاط (عدة منتجات)

- الدفعات المرتبطة بالعمالة عبر البنك انخفضت بنسبة -17.4% مقارنة بالتوقعات التي تأخذ في الاعتبار متوسط قطاع العملاء في نفس الأشهر. `BAS-1`
- العميل انخفض بنسبة -14.2% مقارنة بمستوى نفسه، بينما ارتفع متوسط قطاعه بنسبة 3.8% (78 عميلاً): تغيير خاص بالعميل. `SEC-1`
- الدفعات النقدية انخفضت بنسبة -4.1%، بينما انخفضت المدفوعات التشغيلية بنسبة -8.2%. `INF-1`
- لم يتم اكتشاف تراجع في المنتجات عبر 4 منتجات مُحتفظ بها. `PRO-1`
- الدفعات المرتبطة بالعمالة عبر البنك كانت أقل من التوقعات في 3 من آخر 3 أشهر وظللت أقل من التوقعات. `PER-1`

التحقق من سبب التغيير (الأسعار، الخدمة، أو الظروف التجارية) والتحقق من البيانات المالية أو التقارير الإدارية الأخيرة.

**English draft of the same case** (model's last output (blocked by the gate))

Likely business contraction (several products)

- The customer's payroll through the bank has decreased by -14.2% against its own level and -17.4% against sector expectations, indicating a decline in business activity. `BAS-1,SEC-1`
- The customer's credit limit is currently 63.3% used, up from the usual 45.6%, and repayments are up to 61 days past due, suggesting financial strain. `DIS-1`
- There is no evidence of a shift in activity to another bank, and no product drop-off has been detected across 4 products held. `PRO-1`
- The customer's financial strain appears to be internal, as arrears are attributed to its own finances rather than a move of activity. `DIS-2`

## ALM-03519 (deterioration)

**Arabic** (model's last output (blocked by the gate))

تراجع محتمل في العلاقة (على مستوى العلاقة)

- التدفق النقدي انخفض بنسبة -33.0% مقارنة بالفترة نفسها من العام الماضي، مما يشير إلى تغير في نشاط العميل. `BAS-2`
- التمويل المُعلَّق انخفض إلى 0 من 41745.0، مما يشير إلى سلوك مالي غير معتاد قد يدل على تحوُّل إلى بنك آخر. `PRO-1`
- العميل لم يُظهر زيادة في التحويلات إلى حساباته في البنوك الأخرى، مما يشير إلى عدم تغيير في نشاطه. `TRA-1`
- العميل لم يُظهر تغييرًا في التفاعل مع البنك خلال آخر 120 يومًا، مما يشير إلى استمرار العلاقة. `INT-1`

جمع معلومات إضافية حول أسباب التغير في نشاط العميل، بما في ذلك التحويلات إلى البنوك الأخرى وسبب إغلاق المنتجات.

Gate failures: statement 1: mentions another bank without transfer-destination evidence

**English draft of the same case** (model's last output (blocked by the gate))

Possible relationship deterioration (relationship-wide)

- The customer's inflow has decreased by -33.0% compared to the same months last year, indicating a significant drop in activity. `BAS-2`
- Financing outstanding fell to SAR 0 from a usual SAR 41,745, suggesting a possible early full repayment and potential refinancing elsewhere. `PRO-1`
- The customer's inflow is -26.1% against its own level, while the sector median is 6.3%, showing a customer-specific decline. `SEC-1`
- There is no significant increase in transfers to other banks, with transfers averaging SAR 3,632 monthly, which is 81% of the usual baseline. `TRA-1`
- The customer's money in has been below the expected range in 2 of the last 3 months, indicating a consistent underperformance. `PER-1`

## ALM-03538 (deterioration)

**Arabic** (final report (passed the gate))

تراجع محتمل في العلاقة (منتج واحد)

- العميل يشهد تراجعًا في مبيعات نقاط البيع بنسبة -32.9% مع عدم وجود قنوات إلكترونية، مما يشير إلى تدهور في الأنشطة. `PRO-1`
- العميل لديه تفاعل واحد في آخر 120 يومًا يشير إلى عرض خارجي أو نقل الأعمال، مما يدعم التدهور. `INT-1`
- العميل لا يشهد زيادة في تحويلات المدفوعات إلى حسابات أخرى، مما يشير إلى استمرار العلاقة. `TRA-1`
- العميل يشهد تراجعًا في الدخل بنسبة -34.8%، لكن المدفوعات تبقى في الوقت المحدد، مما يشير إلى عدم وجود ضغط مالي. `DIS-1`

جمع معلومات إضافية حول الأسباب الكامنة وراء التغير في الأنشطة.

**English draft of the same case** (model's last output (blocked by the gate))

Possible relationship deterioration (single product)

- The customer's POS sales changed by -32.9% with no e-commerce channel, and total card sales also changed by -32.9%. Active terminals remain at 1, which is the usual level. `PRO-1`
- There is one interaction in the last 120 days that mentions an external offer or moving business (EV-008451). `INT-1`
- Money in decreased by -34.8%, and operating payments decreased by -23.9%, suggesting a shrinking business. `INF-1`
- No significant increase in transfers to other banks, with monthly average transfers at SAR 2,920, which is 79% of the usual baseline of SAR 3,680. `TRA-1`

## ALM-03692 (contraction)

**Arabic** (final report (passed the gate))

انكماش محتمل في النشاط (عدة منتجات)

- التدفق النقدي انخفض بنسبة -27.0%، ودفعات التشغيل انخفضت بنسبة -20.7%، مما يشير إلى تقلص في النشاط التجاري. `INF-1`
- التدفق النقدي انخفض بنسبة -25.9% مقارنة بالتوقعات بناءً على مستوى القطاع في نفس الأشهر (مع مراعاة الأحداث الهجرية: عيد الفطر، رمضان). `BAS-1`
- التدفق النقدي انخفض بنسبة -36.4% مقارنة بالفترة نفسها من العام الماضي، مما يشير إلى تراجع ملحوظ. `BAS-2`
- التدفق النقدي انخفض بنسبة -24.2% مقارنة بمستوى العميل الخاص به، بينما كان مستوى القطاع 3.0%، مما يشير إلى تغير خاص بالعميل. `SEC-1`
- العميل لم يُسجل أي تراجع في المنتجات المُحتفظ بها، حيث تم الاحتفاظ بـ 4 منتجات. `PRO-1`

التحقق من صحة التحفيز على تقلص النشاط التجاري من خلال مراجعة التقارير المالية والنشاط التجاري الخارجي للعميل.

**English draft of the same case** (final report (passed the gate))

Likely business contraction (several products)

- Money in decreased by -27.0% and operating payments decreased by -20.7%, indicating a shrinking business. `INF-1`
- The customer's inflow is -25.9% against sector peers in the same months, suggesting a deviation from the sector trend. `BAS-1`
- The customer's inflow is -36.4% against the same months last year, indicating a significant drop compared to previous periods. `BAS-2`
- The customer's inflow is -24.2% against its own level, while the sector median is 3.0%, showing a customer-specific decline. `SEC-1`
- No product drop-off was detected across 4 products held, suggesting the decline is not product-specific. `PRO-1`

## ALM-04511 (contraction)

**Arabic** (final report (passed the gate))

انكماش محتمل في النشاط (عدة منتجات)

- التدفق النقدي انخفض بنسبة -19.0%، بينما ارتفاع المدفوعات التشغيلية انخفض بنسبة -24.0%: تشير هذه التغيرات إلى تقلص في الأعمال. `INF-1`
- الديون المتأخرة تصل إلى 100 يومًا، ونسبة استخدام الحد الائتماني تصل إلى 99.0% (عادة 98.2%): مؤشرات على ضغط مالي. `DIS-1`
- التدفق النقدي انخفض بنسبة -19.4% مقارنة بالتوقعات الصناعية، وانخفض أيضًا بنسبة -40.9% مقارنة بالفترة نفسها من العام الماضي. `BAS-1,BAS-2`
- التحفيز على التقلص قد يكون مؤقتًا، حيث تراجع التدفق النقدي لمدة 2 أشهر فقط. `PER-1`

التحقق من صحة الأعمال وجمع المعلومات المفقودة.

**English draft of the same case** (final report (passed the gate))

Likely business contraction (several products)

- Money in decreased by -19.0% and operating payments decreased by -24.0%, indicating a shrinking business. `INF-1`
- Repayments are up to 100 days past due, and the credit limit is 99.0% used (usually 98.2%): signs of financial strain. `DIS-1`
- The customer is -23.7% against its own level while its sector median is -1.1%: a customer-specific change. `SEC-1`
- Money in is -19.4% against the expectation that already allows for sector peers: a significant dip compared to sector expectations. `BAS-1`
- Money in is also -40.9% against the same months last year: last year had no such dip. `BAS-2`
- The latest month is back within the expected range, suggesting a temporary disruption. `PER-1`

## ALM-04523 (deterioration)

**Arabic** (final report (passed the gate))

تراجع محتمل في العلاقة (عدة منتجات)

- التحويلات إلى حسابات العميل في البنوك الأخرى تصل إلى 1,546,709 ريال شهريًا، أي 12.04 مرات أكثر من المعدل المعتاد البالغ 128,411 ريال. `TRA-1`
- التحويلات إلى حسابات العميل في البنوك الأخرى تمثل 21.9% من المبلغ المعتاد الشهري. `TRA-1`
- العميل يشهد تراجعًا في التوازن المالي بنسبة -15.2% مقارنة بالتوقعات الصناعية. `BAS-1`
- العميل يشهد تراجعًا مخصصًا بنسبة -17.2% مقارنة بمستواه الخاص، بينما يشهد القطاع تراجعًا بنسبة -1.1%. `SEC-1`
- العميل لا يُظهر أي علامات على ضغوط مالية، حيث لم تكن هناك مهلة تجاوزها (أقصى 0 أيام متأخرة) وانخفضت المدفوعات بنسبة -27.6%. `DIS-1`

التحقيق في أسباب التغير في السلوك المالي للعميل، بما في ذلك التحقق من أن الحسابات المستقبلة تعود للعميل، وفهم السبب وراء التغير في التوازن المالي.

**English draft of the same case** (final report (passed the gate))

Possible relationship deterioration (several products)

- Transfers to the customer's own accounts at other banks average SAR 1,546,709 a month, 12.04 times the usual SAR 128,411 (21.9% of usual monthly money in). `TRA-1`
- The customer is -17.2% against its own level while its sector median is -1.1% (119 peers): a customer-specific change. `SEC-1`
- Money in changed -27.6% but repayments are on time (maximum 0 days past due) and credit use is not rising: no sign of financial strain. `DIS-1`
- Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification) `TRA-2`

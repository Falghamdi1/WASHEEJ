// WASHEEJ | وشيج presentation generator: one script, two languages (EN left-to-right, AR right-to-left).
// Every figure on these slides is taken from the project's own documented results (docs/*.md,
// data/processed/analysis_results/*) or from the real SAMA POS file; see SOURCES at the bottom of each slide's notes.
// usage: node build.js en|ar <out.pptx>
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const LANG = process.argv[2] || "en";
const OUT = process.argv[3] || `WASHEEJ_Presentation_${LANG.toUpperCase()}.pptx`;
const AR = LANG === "ar";
const MEDIA = path.resolve(__dirname, "../media");
const REPO = path.resolve(__dirname, "../../WASHEEJ_HANDOVER");

// ---------------------------------------------------------------- palette (WASHEEJ Navy theme)
const NAVY = "0B1F3A", INK = "0F172A", PANEL = "F3F5F8", WHITE = "FFFFFF", RULE = "D9E0EA";
const BLUE = "2F6FDE", TEAL = "0E9384", AMBER = "B86E00", RED = "C0392B", SLATE = "5B6B80", ICE = "D6E4FB", GOLD = "F1C27D";
const FONT = "Arial";
const W = 13.333, H = 7.5, M = 0.6;

const t = (en, ar) => (AR ? ar : en);
const X = (x, w) => (AR ? W - x - w : x);                 // mirror horizontal position for RTL
const AL = (a = "left") => (AR ? (a === "left" ? "right" : a === "right" ? "left" : a) : a);
const txt = (o) => Object.assign({ isTextBox: true, fontFace: FONT, margin: 0, rtlMode: AR, lang: AR ? "ar-SA" : "en-US", valign: "top" }, o);

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.rtlMode = AR;
pres.author = "WASHEEJ team";
pres.company = "WASHEEJ";
pres.title = t("WASHEEJ | وشيج: corporate relationship intelligence", "وَشيج: ذكاء العلاقات المصرفية للشركات");
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

const FOOT = t("WASHEEJ | وشيج  ·  AgentX Riyadh 2026  ·  Prototype on synthetic data",
               "وَشيج  ·  نموذج أولي على بيانات اصطناعية");

pres.defineSlideMaster({
  title: "WJ_DARK", background: { color: NAVY },
  objects: [],
});
pres.defineSlideMaster({
  title: "WJ_CONTENT", background: { color: PANEL },
  objects: [
    { placeholder: { options: txt({ name: "title", type: "title", x: M, y: 0.42, w: W - 2 * M, h: 0.85, fontSize: 30, bold: true, color: NAVY, align: AL(), valign: "middle" }), text: "" } },
    { text: { text: FOOT, options: txt({ x: X(M, 8), y: 7.02, w: 8, h: 0.3, fontSize: 10, color: SLATE, align: AL() }) } },
  ],
  slideNumber: { x: AR ? M : W - M - 0.6, y: 7.02, w: 0.6, h: 0.3, fontFace: FONT, fontSize: 10, color: SLATE, align: AR ? "left" : "right" },
});

const notes = (s, en, ar) => s.addNotes(t(en, ar));
const content = (section, title) => {
  const s = pres.addSlide({ masterName: "WJ_CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
};
const card = (s, x, y, w, h, fill = WHITE, name) => s.addShape(pres.ShapeType.roundRect, {
  x: X(x, w), y, w, h, fill: { color: fill }, line: { color: RULE, width: 0.75 }, rectRadius: 0.08, objectName: name,
  shadow: { type: "outer", color: "0B1F3A", opacity: 0.08, blur: 6, offset: 2, angle: 90 },
});
const dot = (s, x, y, d, color, label, fsz = 14) => {
  s.addShape(pres.ShapeType.ellipse, { x: X(x, d), y, w: d, h: d, fill: { color }, line: { color, width: 0 } });
  if (label !== undefined) s.addText(String(label), txt({ x: X(x, d), y, w: d, h: d, fontSize: fsz, bold: true, color: WHITE, align: "center", valign: "middle", rtlMode: false }));
};
const L2R = (x) => x;   // PowerPoint orders Latin tokens correctly when they are not wrapped in punctuation; keep them on their own line in Arabic   // keep Latin tokens (model names, IDs) in order inside Arabic text
const wordmark = (s, y, fs, centered = false) => {
  const wl = 0.076 * fs, gap = 0.12, wb = 0.006 * fs + 0.1, wa = 0.036 * fs;
  const total = wl + gap + wb + gap + wa;
  const x0 = centered ? (W - total) / 2 : (AR ? W - M - total : M);
  const o = (x, w, text, color, al) => s.addText(text, txt({ x, y, w, h: fs / 50, fontSize: fs, bold: true, color, align: al, rtlMode: false, valign: "middle" }));
  o(x0, wl, "WASHEEJ", WHITE, "left");
  o(x0 + wl + gap, wb, "|", BLUE, "center");
  o(x0 + wl + gap + wb + gap, wa, "وشيج", WHITE, "right");
};
const markerList = (s, items, x, y, w, color, fg, step = 0.42, fs = 15) => items.forEach((it, i) => {
  s.addShape(pres.ShapeType.ellipse, { x: X(x, 0.12), y: y + i * step + 0.1, w: 0.12, h: 0.12, fill: { color }, line: { color, width: 0 } });
  s.addText(it, txt({ x: X(x + 0.28, w - 0.28), y: y + i * step, w: w - 0.28, h: step, fontSize: fs, color: fg, align: AL() }));
});
const b64 = (f, mime) => `data:${mime};base64,` + fs.readFileSync(path.join(MEDIA, f)).toString("base64");

// sections
const SEC = {
  why: t("Why", "لماذا"), what: t("What", "ماذا"), built: t("What exists", "ما أُنجز"), next: t("Next", "الخطوة التالية"),
};

// ================================================================ 1. Title
{
  pres.addSection({ title: SEC.why });
  const s = pres.addSlide({ masterName: "WJ_DARK", sectionTitle: SEC.why });
  wordmark(s, 1.55, 54);
  s.addText(t("Understand the relationship before it weakens", "نفهم العلاقة قبل أن تتراجع"),
    txt({ x: X(M, 6.8), y: 2.85, w: 6.8, h: 0.5, fontSize: 20, bold: true, color: GOLD, align: AL() }));
  s.addText(t("AI-assisted relationship intelligence for corporate banking. It explains why a business customer's activity changed, shows the evidence, and leaves the decision to the relationship manager.",
              "ذكاء العلاقات المصرفية للشركات بمساعدة الذكاء الاصطناعي: يشرح سبب تغيّر نشاط العميل، ويعرض الأدلة، ويترك القرار لمدير العلاقة."),
    txt({ x: X(M, 6.3), y: 3.6, w: 6.3, h: 1.4, fontSize: 16, color: ICE, align: AL() }));
  s.addText(t("AgentX Riyadh · 4th edition · Finance and Business track · STC Bank challenge",
              "هاكاثون agentX الرياض · النسخة الرابعة · مسار القطاع المالي والأعمال · تحدي بنك STC"),
    txt({ x: X(M, 6.6), y: 5.75, w: 6.6, h: 0.35, fontSize: 13, color: ICE, align: AL() }));
  s.addText(t("Working prototype · all customer data shown is synthetic", "نموذج أولي يعمل · جميع بيانات العملاء المعروضة اصطناعية"),
    txt({ x: X(M, 6.6), y: 6.15, w: 6.6, h: 0.35, fontSize: 13, bold: true, color: GOLD, align: AL() }));
  s.addImage({ path: path.join(MEDIA, AR ? "ui_ws_ar.png" : "ui_ws_en.png"), x: X(7.55, 5.2), y: 1.25, w: 5.2, h: 2.9,
               sizing: { type: "crop", w: 5.2, h: 2.9 }, shadow: { type: "outer", color: "000000", opacity: 0.35, blur: 12, offset: 4, angle: 90 } });
  s.addText(t("The relationship manager workstation, running on synthetic customers", "محطة عمل مدير العلاقة تعمل على عملاء اصطناعيين"),
    txt({ x: X(7.55, 5.2), y: 4.25, w: 5.2, h: 0.3, fontSize: 11, color: ICE, align: AL() }));
  notes(s, "Opening. WASHEEJ (وَشيج) means a close, tightly woven bond. Prototype status: Phases 0 to 6 complete, Phase 7 (end-to-end validation) remaining. All customer data is synthetic.",
           "افتتاح. وَشيج تعني الرابطة الوثيقة. حالة النموذج: المراحل من 0 إلى 6 مكتملة، والمرحلة 7 (التحقق الشامل) متبقية. جميع بيانات العملاء اصطناعية.");
}

// ================================================================ 2. Problem
{
  const s = content(SEC.why, t("Corporate customers rarely leave. They drift", "عملاء الشركات نادراً ما يغادرون فجأة، بل يبتعدون تدريجياً"));
  card(s, M, 1.55, 4.3, 4.9, NAVY, "stat");
  s.addText(t("Up to", "حتى"), txt({ x: X(M + 0.35, 3.6), y: 1.75, w: 3.6, h: 0.4, fontSize: 20, bold: true, color: GOLD, align: AL() }));
  s.addText(t("1 in 5", "1 من كل 5"), txt({ x: X(M + 0.35, 3.6), y: 2.15, w: 3.6, h: 1.1, fontSize: 60, bold: true, color: GOLD, align: AL(), rtlMode: false }));
  s.addText(t("companies switch their primary bank for operating deposits in a given year",
              "شركات تغيّر بنكها الرئيسي لإيداعات التشغيل خلال عام واحد"),
    txt({ x: X(M + 0.35, 3.6), y: 3.25, w: 3.6, h: 1.3, fontSize: 18, color: WHITE, align: AL() }));
  s.addText(t("Source: McKinsey, 'Charting a path to increasing transaction banking value by 50 percent', Sep 2025. Global survey, not Saudi-specific.", "المصدر: ماكنزي، تقرير زيادة قيمة الخدمات المصرفية للمعاملات، سبتمبر 2025. استبيان عالمي وليس خاصاً بالسعودية."),
    txt({ x: X(M + 0.35, 3.6), y: 5.6, w: 3.6, h: 0.6, fontSize: 11, color: ICE, align: AL() }));
  const rows = [
    [t("The account stays open", "الحساب يبقى مفتوحاً"),
     t("A business keeps its account while moving collections, payments and payroll to another bank.",
       "تحتفظ الشركة بحسابها بينما تنقل التحصيلات والمدفوعات والرواتب إلى بنك آخر.")],
    [t("The signal looks like the season", "الإشارة تشبه الموسم"),
     t("Ramadan, Eid and sector cycles move activity every year, so a fixed decline rule raises alarms every Ramadan.",
       "رمضان والأعياد ودورات القطاعات تحرّك النشاط كل عام، فتطلق القاعدة الثابتة إنذارات في كل رمضان.")],
    [t("The warning comes late", "التنبيه يأتي متأخراً"),
     t("By the time balances fall, the revenue and the chance to respond are already gone.",
       "حين تنخفض الأرصدة، تكون الإيرادات وفرصة التدخل قد ضاعت.")],
  ];
  rows.forEach(([h, b], i) => {
    const y = 1.6 + i * 1.65;
    dot(s, 5.35, y + 0.05, 0.5, NAVY, i + 1, 16);
    s.addText(h, txt({ x: X(6.1, 6.6), y, w: 6.6, h: 0.45, fontSize: 20, bold: true, color: INK, align: AL() }));
    s.addText(b, txt({ x: X(6.1, 6.6), y: y + 0.5, w: 6.6, h: 0.9, fontSize: 15, color: SLATE, align: AL() }));
  });
  notes(s, "The challenge text from STC Bank: a corporate customer can remain on the books while moving its day-to-day activity elsewhere, and the change is hard to tell from seasonality. Source for 1 in 5: McKinsey, 'Charting a path to increasing transaction banking value by 50 percent', 10 Sep 2025.",
           "نص التحدي من بنك STC: قد يبقى العميل مسجلاً لدى البنك بينما ينقل نشاطه اليومي إلى مكان آخر، ويصعب تمييز ذلك عن الموسمية. مصدر عبارة «حتى 1 من كل 5»: ماكنزي، مقال Charting a path to increasing transaction banking value by 50 percent، بتاريخ 10 سبتمبر 2025، ونطاقه الجغرافي غير محدد.");
}

// ================================================================ 3. Core insight (real SAMA chart + four answers)
{
  const s = content(SEC.why, t("A drop in activity is not a diagnosis", "تراجع النشاط ليس تشخيصاً"));
  // real data: SAMA weekly POS value, 2024-01-07..2024-06-30, indexed to the Jan-Feb 2024 average = 100
  const labels = ["7 Jan", "14 Jan", "21 Jan", "28 Jan", "4 Feb", "11 Feb", "18 Feb", "25 Feb", "3 Mar", "10 Mar", "17 Mar", "24 Mar", "31 Mar", "7 Apr", "14 Apr", "21 Apr", "28 Apr", "5 May", "12 May", "19 May", "26 May", "2 Jun", "9 Jun", "16 Jun", "23 Jun", "30 Jun"];
  const rest = [107, 85, 91, 108, 96, 96, 98, 119, 104, 65, 68, 79, 97, 114, 86, 87, 111, 97, 92, 87, 110, 101, 107, 85, 96, 105];
  const cloth = [101, 72, 77, 111, 91, 93, 103, 152, 133, 118, 153, 234, 319, 153, 63, 70, 105, 89, 84, 82, 129, 129, 175, 62, 92, 101];
  card(s, M, 1.45, 7.0, 5.35, WHITE, "chartcard");
  s.addText(t("Same Ramadan, opposite effects", "رمضان واحد، وأثران متعاكسان"),
    txt({ x: X(M + 0.3, 6.4), y: 1.62, w: 6.4, h: 0.4, fontSize: 18, bold: true, color: INK, align: AL() }));
  s.addText(t("Weekly card spending in Saudi Arabia, 2024 (index: Jan to Feb average = 100). Ramadan 1445: 11 Mar to 9 Apr.",
              "الإنفاق الأسبوعي بالبطاقات في السعودية لعام 2024 (مؤشر: متوسط يناير وفبراير = 100). رمضان 1445: من 11 مارس إلى 9 أبريل."),
    txt({ x: X(M + 0.3, 6.4), y: 2.02, w: 6.4, h: 0.5, fontSize: 11, color: SLATE, align: AL() }));
  s.addChart(pres.ChartType.line, [
    { name: t("Restaurants and cafes", "المطاعم والمقاهي"), labels, values: rest },
    { name: t("Clothing and footwear", "الملابس والأحذية"), labels, values: cloth },
  ], {
    x: X(M + 0.15, 6.7), y: 2.5, w: 6.7, h: 3.75, chartColors: [RED, BLUE], lineSize: 2, lineDataSymbol: "none",
    catAxisLabelColor: SLATE, valAxisLabelColor: SLATE, catAxisLabelFontSize: 9, valAxisLabelFontSize: 9,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
    valGridLine: { color: "E6EBF2", size: 0.5 }, catGridLine: { style: "none" }, catAxisLabelFrequency: 4,
    showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: INK, valAxisMinVal: 0, valAxisMaxVal: 350,
    catAxisOrientation: AR ? "maxMin" : "minMax",
  });
  s.addText(t("Source: SAMA weekly point-of-sale data via KAPSARC (real, national, sector level). Not bank customer data.",
              "المصدر: بيانات نقاط البيع الأسبوعية من البنك المركزي السعودي عبر كابسارك (بيانات حقيقية على مستوى القطاع)، وليست بيانات عملاء بنك."),
    txt({ x: X(M + 0.3, 6.4), y: 6.3, w: 6.4, h: 0.4, fontSize: 10, color: SLATE, align: AL() }));
  const causes = [
    [TEAL, t("Seasonal effect", "أثر موسمي"), t("Matches the calendar and the sector", "يتوافق مع التقويم والقطاع"), t("No alert", "لا تنبيه")],
    [AMBER, t("Business contraction", "انكماش نشاط العميل"), t("Money in and money out fall together", "تنخفض الأموال الداخلة والخارجة معاً"), t("Business-health conversation", "حوار حول وضع النشاط")],
    [RED, t("Relationship deterioration", "تراجع العلاقة"), t("Business active, activity moving away", "النشاط مستمر لكنه يبتعد عن البنك"), t("Evidence-backed RM review", "مراجعة مدعومة بالأدلة من مدير العلاقة")],
    [SLATE, t("Inconclusive", "غير حاسم"), t("Evidence too thin or conflicting", "الأدلة غير كافية أو متعارضة"), t("Say so and list what is missing", "نصرّح بذلك ونذكر ما ينقص")],
  ];
  causes.forEach(([c, name, looks, resp], i) => {
    const y = 1.45 + i * 1.36, x = 7.95;
    card(s, x, y, 4.78, 1.2, WHITE, "cause" + i);
    s.addShape(pres.ShapeType.ellipse, { x: X(x + 0.22, 0.32), y: y + 0.22, w: 0.32, h: 0.32, fill: { color: c }, line: { color: c, width: 0 } });
    s.addText(name, txt({ x: X(x + 0.7, 3.9), y: y + 0.16, w: 3.9, h: 0.42, fontSize: 17, bold: true, color: c, align: AL() }));
    s.addText(looks, txt({ x: X(x + 0.7, 3.9), y: y + 0.55, w: 3.9, h: 0.3, fontSize: 13, color: INK, align: AL() }));
    s.addText([{ text: t("Right response: ", "الاستجابة: "), options: { bold: true } }, { text: resp }],
      txt({ x: X(x + 0.7, 3.9), y: y + 0.85, w: 3.9, h: 0.3, fontSize: 12, color: SLATE, align: AL() }));
  });
  notes(s, "Real data: in Ramadan 2024 restaurant card spending fell to about 65 to 79 on this index while clothing rose to 234 to 319 before Eid. The full-sample regression on 2020 to 2025 data gives roughly -36% for restaurants and +50% for clothing in Ramadan weeks (code/analysis/run_sector_hijri.py, reproduced 17 Nov 2026). One generic seasonal rule would be wrong for both sectors.",
           "بيانات حقيقية: في رمضان 2024 انخفض الإنفاق في المطاعم إلى نحو 65 إلى 79 على هذا المؤشر، وارتفع في الملابس إلى 234 حتى 319 قبل العيد. ويقدّر الانحدار على بيانات 2020 إلى 2025 الأثر بنحو 36% انخفاضاً للمطاعم و50% ارتفاعاً للملابس في أسابيع رمضان. لذلك فإن قاعدة موسمية واحدة ستخطئ في القطاعين معاً.");
}

// ================================================================ 4. Solution
{
  pres.addSection({ title: SEC.what });
  const s = content(SEC.what, t("WASHEEJ investigates why, then the RM decides", "وَشيج يبحث في الأسباب، ثم يقرر مدير العلاقة"));
  s.addImage({ path: path.join(MEDIA, AR ? "ui_case_ar.png" : "ui_case_en.png"), x: X(M, 6.9), y: 1.7, w: 6.9, h: 1.99,
               shadow: { type: "outer", color: "0B1F3A", opacity: 0.18, blur: 10, offset: 3, angle: 90 } });
  s.addText(t("A live case from the workstation (synthetic customer C-0264): verdict, competing explanations and the evidence gate.",
              "حالة حية لعميل اصطناعي من محطة العمل: التقييم، والتفسيرات المتنافسة، وبوابة الأدلة."),
    txt({ x: X(M, 6.9), y: 3.85, w: 6.9, h: 0.5, fontSize: 12, color: SLATE, align: AL() }));
  card(s, M, 4.55, 6.9, 2.15, NAVY, "who");
  s.addText(t("Built for the relationship manager", "مصمم لمدير العلاقة"),
    txt({ x: X(M + 0.35, 6.2), y: 4.75, w: 6.2, h: 0.4, fontSize: 18, bold: true, color: GOLD, align: AL() }));
  s.addText(t("A short weekly queue ranked by revenue at risk, a case dossier for each alert, and approve / edit / dismiss with a logged reason.",
              "قائمة أسبوعية قصيرة مرتبة حسب الإيراد المعرّض للخطر، وملف تحقيق لكل تنبيه، مع خيارات الاعتماد أو التعديل أو الرفض وتسجيل السبب."),
    txt({ x: X(M + 0.35, 6.2), y: 5.25, w: 6.2, h: 1.2, fontSize: 15, color: WHITE, align: AL() }));
  const pts = [
    [t("Explains, not only flags", "يشرح ولا يكتفي بالتنبيه"), t("Compares seasonal, contraction and deterioration against evidence for and against.", "يقارن الموسمية والانكماش وتراجع العلاقة بالأدلة المؤيدة والمعارضة.")],
    [t("Abstains when unsure", "يتوقف حين لا يكون متأكداً"), t("INCONCLUSIVE is a valid answer, with the missing evidence listed.", "«غير حاسم» إجابة مقبولة، مع ذكر الأدلة الناقصة.")],
    [t("Every number traced", "كل رقم له مصدر"), t("A deterministic evidence gate blocks any figure that is not in the evidence.", "بوابة أدلة حتمية تمنع أي رقم غير موجود في الأدلة.")],
    [t("Private by design", "الخصوصية من الأساس"), t("The AI runs on a local open-weight model, so customer data stays inside the bank.", "يعمل الذكاء الاصطناعي على نموذج محلي مفتوح الأوزان، فتبقى بيانات العملاء داخل البنك.")],
  ];
  pts.forEach(([h, b], i) => {
    const y = 1.6 + i * 1.3;
    dot(s, 7.95, y + 0.06, 0.42, BLUE, i + 1, 14);
    s.addText(h, txt({ x: X(8.55, 4.2), y, w: 4.2, h: 0.4, fontSize: 18, bold: true, color: INK, align: AL() }));
    s.addText(b, txt({ x: X(8.55, 4.2), y: y + 0.42, w: 4.2, h: 0.8, fontSize: 14, color: SLATE, align: AL() }));
  });
  notes(s, "Screenshot captured from the running Streamlit workstation (app/app.py) on 17 Nov 2026. The model writes the explanation but cannot change the verdict: it may keep the deterministic verdict or abstain.",
           "لقطة من محطة العمل الفعلية (app/app.py) بتاريخ 17 نوفمبر 2026. النموذج يكتب الشرح لكنه لا يغيّر التقييم: إما أن يبقي التقييم الحتمي أو يمتنع.");
}

// ================================================================ 5. How it works
{
  const s = content(SEC.what, t("How WASHEEJ works", "كيف يعمل وَشيج"));
  const steps = [
    [t("DETECT", "الرصد"), t("Customer-specific baselines with the Hijri and Gregorian calendar flag persistent shortfalls, not one-week blips.", "خطوط أساس خاصة بكل عميل تراعي التقويمين الهجري والميلادي، وترصد التراجع المستمر لا التذبذب العابر."), t("Statistics in Python", "إحصاء بلغة بايثون")],
    [t("INVESTIGATE", "التحقيق"), t("Seven evidence tools check money in vs out, transfers to other banks, payers, products and sector peers.", "سبع أدوات للأدلة تفحص الداخل مقابل الخارج، والتحويلات إلى بنوك أخرى، والدافعين، والمنتجات، ونظراء القطاع."), t("Deterministic tools", "أدوات حتمية")],
    [t("EXPLAIN", "الشرح"), t("Scores the explanations or returns INCONCLUSIVE; a local AI model writes the report; the gate checks every number.", "يرجّح التفسيرات أو يعلن «غير حاسم»؛ ويكتب نموذج محلي التقرير؛ وتتحقق البوابة من كل رقم."), t("Rules + local LLM + gate", "قواعد + نموذج محلي + بوابة")],
    [t("RECOMMEND", "التوصية"), t("A fixed playbook action in a weekly queue ranked by revenue at risk. No automatic contact or offers.", "إجراء من دليل ثابت ضمن قائمة أسبوعية مرتبة حسب الإيراد المعرّض للخطر. لا تواصل ولا عروض تلقائية."), t("Playbook + queue", "دليل الإجراءات + القائمة")],
    [t("MEASURE", "القياس"), t("The RM decision is logged with the report fingerprint, and the customer's trajectory is tracked afterwards.", "يُسجَّل قرار مدير العلاقة مع بصمة التقرير، ويُتابَع مسار العميل بعد الإجراء."), t("Decision log + tracker", "سجل القرارات + المتابعة")],
  ];
  const cw = 2.25, gap = 0.21;
  steps.forEach(([h, b, tag], i) => {
    const x = M + i * (cw + gap), y = 1.65;
    card(s, x, y, cw, 4.6, i === 2 ? NAVY : WHITE, "step" + i);
    const dark = i === 2;
    s.addText(String(i + 1), txt({ x: X(x + 0.22, 0.6), y: y + 0.2, w: 0.6, h: 0.5, fontSize: 26, bold: true, color: dark ? GOLD : BLUE, align: AL(), rtlMode: false }));
    s.addText(h, txt({ x: X(x + 0.22, cw - 0.44), y: y + 0.78, w: cw - 0.44, h: 0.45, fontSize: 18, bold: true, color: dark ? WHITE : NAVY, align: AL() }));
    s.addText(b, txt({ x: X(x + 0.22, cw - 0.44), y: y + 1.3, w: cw - 0.44, h: 2.4, fontSize: 13.5, color: dark ? ICE : INK, align: AL() }));
    s.addText(tag, txt({ x: X(x + 0.22, cw - 0.44), y: y + 3.95, w: cw - 0.44, h: 0.45, fontSize: 11, bold: true, color: dark ? GOLD : SLATE, align: AL() }));
    if (i < steps.length - 1) s.addShape(pres.ShapeType.rightArrow, { x: X(x + cw + 0.02, 0.17), y: y + 2.2, w: 0.17, h: 0.24, fill: { color: SLATE }, line: { color: SLATE, width: 0 }, flipH: AR });
  });
  s.addText(t("Numbers, detection and the verdict come from deterministic code. The language model explains them and may only abstain to INCONCLUSIVE; it never calculates them.",
              "الأرقام والرصد والتقييم تحسبها شيفرة حتمية. النموذج اللغوي يشرحها، ويحق له فقط الامتناع بإعلان «غير حاسم»، ولا يحسبها أبداً."),
    txt({ x: X(M, W - 2 * M), y: 6.45, w: W - 2 * M, h: 0.4, fontSize: 14, bold: true, color: NAVY, align: AL() }));
  notes(s, "Implemented in washeej/baselines.py, detect.py, tools.py, diagnose.py, agent.py, gate.py, playbook.py, workflow.py.",
           "منفذ في ملفات washeej/baselines.py وdetect.py وtools.py وdiagnose.py وagent.py وgate.py وplaybook.py وworkflow.py.");
}

// ================================================================ 6. Architecture
{
  const s = content(SEC.what, t("Architecture: deterministic core, local AI, human decision", "البنية: نواة حتمية، وذكاء اصطناعي محلي، وقرار بشري"));
  const KIND = { det: [WHITE, NAVY, BLUE], ai: ["E7F5F2", "0B5E54", TEAL], hum: [NAVY, WHITE, NAVY] };
  const box = (x, y, w, h, kind, title, sub, latin) => {
    const [fill, fg, border] = KIND[kind];
    s.addShape(pres.ShapeType.roundRect, { x: X(x, w), y, w, h, fill: { color: fill }, line: { color: border, width: 1.25 }, rectRadius: 0.08 });
    s.addText(title, txt({ x: X(x + 0.15, w - 0.3), y: y + 0.14, w: w - 0.3, h: 0.36, fontSize: 14, bold: true, color: fg, align: AL() }));
    s.addText(sub, txt({ x: X(x + 0.15, w - 0.3), y: y + 0.5, w: w - 0.3, h: h - 0.6, fontSize: 11.5, color: kind === "hum" ? ICE : SLATE, align: AL() }));
    if (latin) s.addText(latin, txt({ x: X(x + 0.15, w - 0.3), y: y + h - 0.42, w: w - 0.3, h: 0.3, fontSize: 11.5, bold: true, color: fg, align: AL(), rtlMode: false, lang: "en-US" }));
  };
  const arrow = (x, y, down = false) => s.addShape(down ? pres.ShapeType.downArrow : pres.ShapeType.rightArrow,
    down ? { x: X(x, 0.24), y, w: 0.24, h: 0.3, fill: { color: SLATE }, line: { color: SLATE, width: 0 } }
         : { x: X(x, 0.26), y, w: 0.26, h: 0.24, fill: { color: SLATE }, line: { color: SLATE, width: 0 }, flipH: AR });
  const bw = 2.72, bh = 1.45, g = 0.42;
  const r1 = [
    ["det", t("Banking activity", "النشاط المصرفي"), t("Customers, accounts, products, transactions, balances (synthetic ledger)", "العملاء والحسابات والمنتجات والمعاملات والأرصدة (سجل اصطناعي)")],
    ["det", t("Validation", "التحقق"), t("Duplicates, reversals, wrong customer, bad dates quarantined, never repaired", "عزل المكرر والمعكوس والمنسوب لعميل خطأ والتواريخ الخاطئة دون ترقيع")],
    ["det", t("Baselines", "خطوط الأساس"), t("Weekly panel; Hijri-aware and same-week-last-year expectations per customer", "لوحة أسبوعية؛ توقعات هجرية وتوقعات الأسبوع نفسه من العام الماضي لكل عميل")],
    ["det", t("Two-tier detection", "رصد بمستويين"), t("Alert when both baselines agree; watch when one does; product dormancy", "تنبيه عند اتفاق خطَّي الأساس، ومراقبة عند أحدهما، وخمول المنتجات")],
  ];
  const r2 = [
    ["det", t("Evidence tools", "أدوات الأدلة"), t("Seven deterministic checks, each item with an ID and strength", "سبعة فحوص حتمية، لكل دليل رقم تعريف وقوة")],
    ["det", t("Diagnosis rule", "قاعدة التشخيص"), t("Seasonal, contraction, deterioration, or INCONCLUSIVE", "موسمي، أو انكماش، أو تراجع علاقة، أو غير حاسم")],
    ["ai", t("Local AI investigation", "تحقيق بنموذج محلي"), t("Selects the evidence to read and writes the report", "يختار النموذج المحلي الأدلة ويكتب التقرير"), "qwen3:8b on Ollama"],
    ["det", t("Evidence gate", "بوابة الأدلة"), t("Blocks untraced numbers and any verdict change other than abstaining; one retry, then INCONCLUSIVE", "تمنع الأرقام غير الموثقة وتغيير التقييم؛ محاولة واحدة ثم «غير حاسم»")],
  ];
  r1.forEach((b, i) => { const x = M + i * (bw + g); box(x, 1.55, bw, bh, ...b); if (i < 3) arrow(x + bw + 0.08, 2.15); });
  arrow(M + 3 * (bw + g) + bw / 2 - 0.12, 3.08, true);
  r2.slice().reverse().forEach((b, j) => { const i = 3 - j; const x = M + i * (bw + g); box(x, 3.45, bw, bh, ...b); });
  for (let i = 3; i > 0; i--) { const x = M + i * (bw + g); s.addShape(pres.ShapeType.leftArrow, { x: X(x - g + 0.08, 0.26), y: 4.05, w: 0.26, h: 0.24, fill: { color: SLATE }, line: { color: SLATE, width: 0 }, flipH: AR }); }
  arrow(M + bw / 2 - 0.12, 4.98, true);
  box(M, 5.35, bw * 2 + g, 1.25, "hum", t("RM workstation and human decision", "محطة عمل مدير العلاقة والقرار البشري"),
      t("Weekly queue, case dossier, approve / edit / dismiss; every decision logged with the report fingerprint", "قائمة أسبوعية وملف الحالة والاعتماد أو التعديل أو الرفض؛ وكل قرار يُسجَّل ببصمة التقرير"));
  const lx = M + 2 * (bw + g);
  [[KIND.det, t("Deterministic code (Python, DuckDB)", "شيفرة حتمية (بايثون وDuckDB)")], [KIND.ai, t("Local open-weight model", "نموذج محلي مفتوح الأوزان")], [KIND.hum, t("Human decision", "قرار بشري")]]
    .forEach(([k, label], i) => {
      s.addShape(pres.ShapeType.roundRect, { x: X(lx, 0.32), y: 5.38 + i * 0.32, w: 0.32, h: 0.22, fill: { color: k[0] }, line: { color: k[2], width: 1.25 }, rectRadius: 0.04 });
      s.addText(label, txt({ x: X(lx + 0.45, 4.9), y: 5.35 + i * 0.32, w: 4.9, h: 0.28, fontSize: 12, color: INK, align: AL() }));
    });
  s.addText(t("Runs offline on a laptop with an 8 GB GPU; no cloud model APIs. A bank deployment would still need its own approval, infrastructure and real-data evaluation.",
              "يعمل دون اتصال على حاسوب محمول ببطاقة رسومية 8 جيجابايت، دون واجهات نماذج سحابية. ويتطلب التشغيل في بنك موافقاته وبنيته التحتية وتقييماً على بيانات حقيقية."),
    txt({ x: X(lx, 4.95), y: 6.38, w: 4.95, h: 0.55, fontSize: 11, color: SLATE, align: AL() }));
  notes(s, "Local model: qwen3:8b (Qwen3-8B, Apache-2.0, 4-bit Q4_K_M, about 5.9 GB on GPU) served by Ollama on 127.0.0.1 with OLLAMA_NO_CLOUD=1. The code refuses non-local endpoints and cloud model tags and ignores proxy settings. Template mode works with no model at all. Assumption: the transfer tool assumes the bank can tell which outgoing transfers go to the customer's own accounts at other banks (beneficiary matching); not verified with STC Bank.",
           "النموذج المحلي: qwen3:8b (رخصة Apache-2.0، تكميم 4 بت، نحو 5.9 جيجابايت على البطاقة الرسومية) عبر Ollama على 127.0.0.1 مع تفعيل OLLAMA_NO_CLOUD=1. ترفض الشيفرة أي عنوان غير محلي وأي نموذج سحابي من Ollama، وتتجاهل إعدادات الوكيل (البروكسي). ويعمل وضع القالب دون أي نموذج. افتراض: تفترض أداة التحويلات أن البنك يستطيع تمييز التحويلات إلى حسابات العميل نفسه في بنوك أخرى، وهذا لم يُتحقق منه مع بنك STC.");
}

// ================================================================ 7. What we have built
{
  pres.addSection({ title: SEC.built });
  const s = content(SEC.built, t("What we have built", "ما أنجزناه"));
  const mods = [
    [t("Data foundation", "أساس البيانات"), t("Banking schema and product taxonomy. 400 synthetic customers over 4 years, about 2.3 million transactions; validation removes every injected defect.", "مخطط بيانات مصرفي وتصنيف للمنتجات. 400 عميل اصطناعي على مدى 4 سنوات ونحو 2.3 مليون معاملة؛ ويزيل التحقق كل خلل مُدرَج عمداً.")],
    [t("Detection", "الرصد"), t("Customer baselines with Hijri features, persistent-breach and product-dormancy rules, alert and watch tiers.", "خطوط أساس للعملاء بخصائص هجرية، وقواعد للتراجع المستمر وخمول المنتجات، ومستويا تنبيه ومراقبة.")],
    [t("Diagnosis and evidence gate", "التشخيص وبوابة الأدلة"), t("Seven evidence tools, four possible verdicts including INCONCLUSIVE, and a gate that blocks untraced numbers and forbidden claims.", "سبع أدوات للأدلة، وأربعة تقييمات ممكنة منها «غير حاسم»، وبوابة تمنع الأرقام غير الموثقة والادعاءات المحظورة.")],
    [t("AI investigation", "التحقيق بالذكاء الاصطناعي"), t("Local open-weight model, chosen by fixed rules after testing local models on 18 frozen cases; offline template fallback.", "نموذج محلي مفتوح الأوزان اختير بمعايير ثابتة بعد اختبار نماذج محلية على 18 حالة ثابتة، مع قالب بديل يعمل دون اتصال.")],
    [t("Recommendations and measurement", "التوصيات والقياس"), t("Fixed playbook, weekly queue ranked by revenue at risk, decision log, and outcome tracking after an action (module; not yet shown in the UI).", "دليل إجراءات ثابت، وقائمة أسبوعية حسب الإيراد المعرّض للخطر، وسجل قرارات، ومتابعة النتائج بعد الإجراء (وحدة برمجية لم تُعرض بعد في الواجهة).")],
    [t("RM workstation", "محطة عمل مدير العلاقة"), t("Queue and case dossier, Hijri-aware chart, evidence ledger with IDs, gate status, approve / edit / dismiss, English and Arabic.", "القائمة وملف الحالة، ورسم بياني يراعي التقويم الهجري، وسجل أدلة بأرقام تعريف، وحالة البوابة، والاعتماد أو التعديل أو الرفض، بالعربية والإنجليزية.")],
  ];
  const cw = 3.85, ch = 2.28, gx = 0.29, gy = 0.25;
  mods.forEach(([h, b], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = M + col * (cw + gx), y = 1.5 + row * (ch + gy);
    card(s, x, y, cw, ch, WHITE, "mod" + i);
    dot(s, x + 0.25, y + 0.25, 0.42, TEAL, "✓", 14);
    s.addText(h, txt({ x: X(x + 0.82, cw - 1.0), y: y + 0.25, w: cw - 1.0, h: 0.45, fontSize: 17, bold: true, color: NAVY, align: AL() }));
    s.addText(b, txt({ x: X(x + 0.25, cw - 0.5), y: y + 0.92, w: cw - 0.5, h: 1.3, fontSize: 13, color: INK, align: AL() }));
    if (i === 3) s.addText("qwen3:8b (Apache-2.0) on Ollama", txt({ x: X(x + 0.25, cw - 0.5), y: y + ch - 0.45, w: cw - 0.5, h: 0.3, fontSize: 13, bold: true, color: TEAL, align: AL(), rtlMode: false, lang: "en-US" }));
  });
  s.addText(t("91 automated tests pass: customer isolation, duplicates, reversals, detection, gate blocking, agent fallback, workflow.",
              "تنجح 91 اختباراً آلياً: فصل العملاء، والتكرار، والمعاملات المعكوسة، والرصد، ومنع البوابة، وبديل الوكيل، وسير العمل."),
    txt({ x: X(M, W - 2 * M), y: 6.6, w: W - 2 * M, h: 0.32, fontSize: 13, bold: true, color: NAVY, align: AL() }));
  notes(s, "Verified 17 Nov 2026: pytest 91 passed. Code: washeej/ (sim, ingest, metrics, baselines, detect, tools, diagnose, agent, llm/backends, gate, playbook, workflow), app/app.py. Outcome tracking exists in washeej/workflow.py and eval/workflow_eval.py but is not yet displayed in the workstation.",
           "تم التحقق في 17 نوفمبر 2026: نجاح 91 اختباراً. متابعة النتائج موجودة في washeej/workflow.py لكنها لا تظهر بعد في واجهة محطة العمل.");
}

// ================================================================ 8. Video
{
  const s = content(SEC.built, t("WASHEEJ in action", "وَشيج على أرض الواقع"));
  s.addText(t("One minute inside the working prototype: the weekly queue, a case dossier, the evidence gate with the local model, and the Arabic interface. All customers are synthetic.",
              "دقيقة واحدة داخل النموذج الأولي العامل: القائمة الأسبوعية، وملف الحالة، وبوابة الأدلة مع النموذج المحلي، والواجهة العربية. جميع العملاء اصطناعيون."),
    txt({ x: X(M, W - 2 * M), y: 1.25, w: W - 2 * M, h: 0.55, fontSize: 15, color: SLATE, align: AL() }));
  const vw = 8.65, vh = vw * 9 / 16;
  s.addMedia({ type: "video", path: path.join(MEDIA, "WASHEEJ_in_Action.mp4"), x: (W - vw) / 2, y: 1.95, w: vw, h: vh,
               cover: b64("WASHEEJ_in_Action_poster.jpg", "image/jpeg") });
  notes(s, "Embedded video: media/WASHEEJ_in_Action.mp4 (60 s, 1920x1080, H.264 with AAC audio). It shows screenshots of the running workstation, rendered with HyperFrames. Click to play in Slide Show.",
           "الفيديو المضمّن: media/WASHEEJ_in_Action.mp4 (60 ثانية، 1920×1080). يعرض لقطات من محطة العمل الفعلية. اضغط للتشغيل في وضع العرض.");
}

// ================================================================ 9. Evaluation
{
  const s = content(SEC.built, t("What the validation shows", "ما تُظهره نتائج التحقق"));
  s.addText(t("SYNTHETIC holdout set never used for tuning: 400 fictional customers, 29.5% of them declining. Not real banking accuracy.",
              "بيانات اختبار اصطناعية مستقلة لم تُستخدم في الضبط: 400 عميل وهمي، %29.5 منهم متراجعون. ليست دقة مصرفية حقيقية."),
    txt({ x: X(M, W - 2 * M), y: 1.25, w: W - 2 * M, h: 0.5, fontSize: 14, bold: true, color: AMBER, align: AL() }));
  const stats = [
    ["3.5%", t("false-alert rate when both baselines agree; same-week-last-year alone 7.4%, Gregorian-only 19.5%", "نسبة التنبيهات الخاطئة عند اتفاق خطَّي الأساس؛ مقابل %7.4 لأسلوب الأسبوع نفسه من العام الماضي وحده، و%19.5 للخط الميلادي"), t("Detection · holdout", "الرصد · بيانات مستقلة")],
    ["83%", t("of declining customers caught (recall 0.831; same-week-last-year alone 0.864); precision 0.907; median delay about 10 weeks", "من العملاء المتراجعين رُصدوا (الاستدعاء 0.831، مقابل 0.864 للأسلوب البسيط)؛ والدقة 0.907؛ وبتأخير وسيط نحو 10 أسابيع"), t("Detection · holdout", "الرصد · بيانات مستقلة")],
    ["57%", t("correct verdicts on corroborated alerts (65% on the tuning set); about 23% are confidently wrong, so the RM decides", "تقييمات صحيحة في التنبيهات المؤكدة (%65 على بيانات الضبط)؛ ونحو %23 خاطئة بثقة، ولذلك يقرر مدير العلاقة"), t("Diagnosis · holdout", "التشخيص · بيانات مستقلة")],
    ["18/18", t("local-model reports pass the gate after at most one retry; 3/3 in Arabic; in live offline runs 9 of 10 passed and 1 was safely downgraded", "تقريراً من النموذج المحلي اجتازت البوابة بعد محاولة إعادة واحدة على الأكثر؛ و3/3 بالعربية؛ وفي التشغيل الحي دون اتصال اجتاز 9 من 10 وخُفّض واحد بأمان"), t("Local model · qwen3:8b", "النموذج المحلي")],
  ];
  const cw = 2.85, gx = 0.233;
  stats.forEach(([big, body, tag], i) => {
    const x = M + i * (cw + gx), y = 1.95;
    card(s, x, y, cw, 3.55, WHITE, "stat" + i);
    s.addText(big, txt({ x: X(x + 0.25, cw - 0.5), y: y + 0.25, w: cw - 0.5, h: 0.95, fontSize: 44, bold: true, color: NAVY, align: AL(), rtlMode: false }));
    s.addText(body, txt({ x: X(x + 0.25, cw - 0.5), y: y + 1.25, w: cw - 0.5, h: 1.65, fontSize: 13.5, color: INK, align: AL() }));
    s.addText(tag, txt({ x: X(x + 0.25, cw - 0.5), y: y + 3.0, w: cw - 0.5, h: 0.4, fontSize: 11, bold: true, color: SLATE, align: AL() }));
  });
  card(s, M, 5.75, W - 2 * M, 1.0, NAVY, "real");
  s.addText(t("On real SAMA data, a Hijri-aware baseline cut error in Ramadan and Eid weeks in 4 of 5 series (clothing: 55.8% to 28.9% mean error). In ordinary weeks same-week-last-year stays strong, and the Hijri model raises slightly more alerts in 2 of 5 series.",
              "على بيانات البنك المركزي السعودي الحقيقية، خفّض خط الأساس الهجري الخطأ في أسابيع رمضان والعيد في 4 من 5 سلاسل (الملابس: من %55.8 إلى %28.9). وفي الأسابيع العادية يبقى أسلوب «الأسبوع نفسه من العام الماضي» قوياً، ويطلق النموذج الهجري تنبيهات أكثر قليلاً في 2 من 5 سلاسل."),
    txt({ x: X(M + 0.3, W - 2 * M - 0.6), y: 5.9, w: W - 2 * M - 0.6, h: 0.75, fontSize: 13.5, color: WHITE, align: AL(), valign: "middle" }));
  notes(s, "Sources: docs/VALIDATION.md; data/processed/analysis_results/synthetic_detection_holdout.json.txt and synthetic_diagnosis_holdout.txt (holdout, run once at commit a78439c); dev (tuned) results in docs/DETECTION.md and docs/DIAGNOSIS.md; docs/LOCAL_MODELS.md; offline_e2e_*.json; sector_baseline_retest_output.txt (real SAMA data). Precision depends on prevalence: at about 8% declining customers instead of 29.5%, the same recall and false-alert rate would give precision near 0.7. Migration evidence is partly by construction: the simulator plants own-account sweeps that one tool detects.",
           "المصادر: docs/VALIDATION.md وملفات analysis_results للبيانات المستقلة (تشغيل واحد عند الإيداع a78439c)، ونتائج بيانات الضبط في docs/DETECTION.md وdocs/DIAGNOSIS.md، وdocs/LOCAL_MODELS.md، وبيانات البنك المركزي الحقيقية. تعتمد الدقة على نسبة المتراجعين: عند نحو %8 بدلاً من %29.5 تنخفض الدقة إلى قرابة 0.7. وأدلة انتقال النشاط مبنية جزئياً في المحاكي نفسه، إذ يزرع تحويلات إلى حسابات العميل في بنوك أخرى ترصدها إحدى الأدوات.");
}

// ================================================================ 10. Progress and next
{
  pres.addSection({ title: SEC.next });
  const s = content(SEC.next, t("All eight phases complete; validated on synthetic data", "اكتملت المراحل الثماني، مع تحقق على بيانات اصطناعية"));
  const phases = [
    t("Project audit", "تدقيق المشروع"), t("Data foundation", "أساس البيانات"), t("Detection", "الرصد"), t("Diagnosis and gate", "التشخيص والبوابة"),
    t("AI investigation and local model", "التحقيق والنموذج المحلي"), t("Recommendations and measurement", "التوصيات والقياس"), t("RM workstation", "محطة العمل"), t("End-to-end validation", "التحقق الشامل"),
  ];
  const step = (W - 2 * M) / 8;
  s.addShape(pres.ShapeType.line, { x: M + step / 2, y: 2.05, w: step * 7, h: 0, line: { color: RULE, width: 2 } });
  phases.forEach((p, i) => {
    const xc = M + i * step + step / 2, done = true;
    const xx = AR ? W - xc : xc;
    s.addShape(pres.ShapeType.ellipse, { x: xx - 0.3, y: 1.75, w: 0.6, h: 0.6, fill: { color: done ? NAVY : WHITE }, line: { color: done ? NAVY : AMBER, width: 2.5 } });
    s.addText(String(i), txt({ x: xx - 0.3, y: 1.75, w: 0.6, h: 0.6, fontSize: 16, bold: true, color: done ? WHITE : AMBER, align: "center", valign: "middle", rtlMode: false }));
    s.addText(p, txt({ x: xx - step / 2 + 0.05, y: 2.5, w: step - 0.1, h: 0.75, fontSize: 12, bold: true, color: done ? INK : AMBER, align: "center" }));
    s.addText(done ? t("Complete", "مكتملة") : t("Remaining", "متبقية"), txt({ x: xx - step / 2 + 0.05, y: 3.22, w: step - 0.1, h: 0.3, fontSize: 11, color: done ? TEAL : AMBER, align: "center", bold: true }));
  });
  card(s, M, 3.85, 7.3, 2.9, WHITE, "p7");
  s.addText(t("Phase 7: what validation showed", "المرحلة 7: ما أظهره التحقق"), txt({ x: X(M + 0.3, 6.7), y: 4.0, w: 6.7, h: 0.4, fontSize: 18, bold: true, color: TEAL, align: AL() }));
  const rem = [
    t("Holdout benchmark, run once: 3.5% false alerts, recall 0.83", "اختبار البيانات المستقلة مرة واحدة: تنبيهات خاطئة %3.5، واستدعاء 0.83"),
    t("Two offline demo runs: zero network connections, identical results", "تشغيلان دون اتصال: صفر اتصالات بالشبكة ونتائج متطابقة"),
    t("Red-team review: 9 must-fix findings fixed, gate hardened", "مراجعة نقدية: معالجة 9 ملاحظات جوهرية وتقوية البوابة"),
    t("Before 21 Nov: submission package and demo rehearsal", "قبل 21 نوفمبر: حزمة التسليم والتدريب على العرض"),
  ];
  markerList(s, rem, M + 0.3, 4.55, 6.7, TEAL, INK, 0.48);
  card(s, M + 7.6, 3.85, W - 2 * M - 7.6, 2.9, NAVY, "later");
  s.addText(t("Later, with a bank", "لاحقاً، مع البنك"), txt({ x: X(M + 7.9, 4.2), y: 4.0, w: 4.2, h: 0.4, fontSize: 18, bold: true, color: GOLD, align: AL() }));
  const later = [
    t("Review the signals and schema with STC Bank mentors", "مراجعة الإشارات ومخطط البيانات مع مرشدي بنك STC"),
    t("Evaluate on the bank's own history", "التقييم على سجل البنك الفعلي"),
    t("Model approval, security and governance review", "اعتماد النموذج ومراجعة الأمن والحوكمة"),
  ];
  markerList(s, later, M + 7.9, 4.55, 4.25, GOLD, WHITE, 0.62, 14);
  notes(s, "Status from IMPLEMENTATION_STATUS.md and docs/VALIDATION.md, 17 Nov 2026. Validated on synthetic data only. Not production-ready: no real bank data, no bank integration, no model approval.",
           "الحالة من IMPLEMENTATION_STATUS.md وdocs/VALIDATION.md بتاريخ 17 نوفمبر 2026. التحقق على بيانات اصطناعية فقط. ليس جاهزاً للإنتاج: لا بيانات بنكية حقيقية ولا تكامل مع أنظمة البنك ولا اعتماد للنموذج.");
}

// ================================================================ 11. Team
{
  const s = content(SEC.next, t("Our team", "فريقنا"));
  const team = [
    ["F", t("Faisal", "فيصل"), t("Project Lead, AI Architecture and Integration", "قائد المشروع، ومعمارية الذكاء الاصطناعي والتكامل"), NAVY],
    ["D", t("Dana", "دانة"), t("UI/UX and Product Design", "تصميم الواجهات وتجربة المستخدم وتصميم المنتج"), BLUE],
    ["R", t("Randa", "رندة"), t("Software Development and AI Validation", "تطوير البرمجيات والتحقق من الذكاء الاصطناعي"), TEAL],
    ["A", t("Ahmed", "أحمد"), t("Business Strategy and Banking Operations", "استراتيجية الأعمال والعمليات المصرفية"), AMBER],
  ];
  const cw = 2.8, gx = (W - 2 * M - 4 * cw) / 3;
  team.forEach(([ini, name, role, c], i) => {
    const x = M + i * (cw + gx), y = 2.0;
    card(s, x, y, cw, 3.6, WHITE, "member" + i);
    s.addShape(pres.ShapeType.ellipse, { x: X(x + (cw - 1.3) / 2, 1.3), y: y + 0.4, w: 1.3, h: 1.3, fill: { color: c }, line: { color: c, width: 0 } });
    s.addText(AR ? name.slice(0, 1) : ini, txt({ x: X(x + (cw - 1.3) / 2, 1.3), y: y + 0.4, w: 1.3, h: 1.3, fontSize: 40, bold: true, color: WHITE, align: "center", valign: "middle" }));
    s.addText(name, txt({ x: X(x + 0.2, cw - 0.4), y: y + 1.95, w: cw - 0.4, h: 0.5, fontSize: 22, bold: true, color: NAVY, align: "center" }));
    s.addText(role, txt({ x: X(x + 0.2, cw - 0.4), y: y + 2.5, w: cw - 0.4, h: 0.9, fontSize: 14, color: SLATE, align: "center" }));
  });
  notes(s, "Roles as provided by the team.", "الأدوار كما حددها الفريق.");
}

// ================================================================ 12. Closing
{
  const s = pres.addSlide({ masterName: "WJ_DARK", sectionTitle: SEC.next });
  wordmark(s, 1.3, 48, true);
  s.addText(t("A Ramadan dip is not a lost customer. A quiet drift might be.", "تراجع رمضان ليس خسارة عميل، لكن الابتعاد الصامت قد يكون كذلك."),
    txt({ x: 0.9, y: 2.65, w: W - 1.8, h: 0.6, fontSize: 28, bold: true, color: WHITE, align: "center" }));
  s.addText(t("WASHEEJ tells them apart, shows the evidence for and against, says when it is not sure, and leaves the decision to the relationship manager.",
              "وَشيج يميّز بينهما، ويعرض الأدلة المؤيدة والمعارضة، ويصرّح حين لا يكون متأكداً، ويترك القرار لمدير العلاقة."),
    txt({ x: 1.6, y: 3.65, w: W - 3.2, h: 1.0, fontSize: 18, color: ICE, align: "center" }));
  s.addText(t("Understand the relationship before it weakens", "نفهم العلاقة قبل أن تتراجع"),
    txt({ x: 0, y: 5.0, w: W, h: 0.6, fontSize: 24, bold: true, color: GOLD, align: "center" }));
  s.addText(t("Prototype on synthetic data · AgentX Riyadh 2026 · STC Bank challenge", "نموذج أولي على بيانات اصطناعية · هاكاثون agentX الرياض 2026 · تحدي بنك STC"),
    txt({ x: 0, y: 6.4, w: W, h: 0.35, fontSize: 12, color: ICE, align: "center" }));
  notes(s, "Close on the value: earlier, better-aimed RM conversations. No ROI is claimed.", "الختام بالقيمة: محادثات أبكر وأدق من مدير العلاقة، دون ادعاء عائد مالي.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  try {
    const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
    await applyTheme(OUT, { name: "WASHEEJ Navy", headFontFace: FONT, bodyFontFace: FONT,
      colors: { dk1: INK, lt1: WHITE, dk2: NAVY, lt2: PANEL, accent1: BLUE, accent2: TEAL, accent3: AMBER, accent4: RED, accent5: SLATE, accent6: GOLD, hlink: BLUE, folHlink: SLATE } });
  } catch (e) { console.log("theme not applied:", e.message); }
  console.log("wrote", OUT);
})();

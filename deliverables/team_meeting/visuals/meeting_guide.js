// WASHEEJ — Data foundation meeting: facilitator guide (.docx). Spoken parts in Saudi Arabic, structure in English.
const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType,
  LevelFormat, BorderStyle, Footer, PageNumber, PageBreak } = require("docx");

const OUT = "C:/Users/falgh/Washeej/WASHEEJ_HANDOVER/deliverables/team_meeting/WASHEEJ_Data_Foundation_Meeting_Guide.docx";
const NAVY = "0B1F3A", BLUE = "2F6FDE", SLATE = "5B6B80", AMBER = "B86E00", PANEL = "F3F5F8", TEAL = "0E9384";
const FONT = { ascii: "Arial", hAnsi: "Arial", cs: "Arial", eastAsia: "Arial" };
const PAGE_W = 11906, MARGIN = 1134, TW = PAGE_W - 2 * MARGIN; // A4, 2 cm margins

const en = (text, o = {}) => new Paragraph({ spacing: { after: 120 }, ...o.p, children: [new TextRun({ text, font: FONT, size: 21, ...o.r })] });
const ar = (text, o = {}) => new Paragraph({ bidirectional: true, alignment: AlignmentType.RIGHT, spacing: { after: 140, line: 300 }, ...o.p,
  children: [new TextRun({ text, font: FONT, size: 23, rightToLeft: true, ...o.r })] });
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const bullet = (t, o = {}) => new Paragraph({ numbering: { reference: "b", level: 0 }, spacing: { after: 60 },
  children: [new TextRun({ text: t, font: FONT, size: 21, ...o })] });
const arBullet = (t) => new Paragraph({ bidirectional: true, alignment: AlignmentType.RIGHT, numbering: { reference: "b", level: 0 }, spacing: { after: 80 },
  children: [new TextRun({ text: t, font: FONT, size: 23, rightToLeft: true })] });
const note = (t) => new Paragraph({ spacing: { before: 60, after: 160 }, shading: { type: ShadingType.CLEAR, color: "auto", fill: "FDF3E3" },
  children: [new TextRun({ text: t, font: FONT, size: 20, italics: true, color: AMBER })] });
const cue = (t) => new Paragraph({ spacing: { before: 120, after: 80 }, children: [new TextRun({ text: t, font: FONT, size: 19, bold: true, color: BLUE })] });

function table(widths, rows, header = true) {
  const border = { style: BorderStyle.SINGLE, size: 4, color: "DCE2EA" };
  return new Table({ width: { size: TW, type: WidthType.DXA }, columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({ tableHeader: header && i === 0, children: r.map((c, j) => new TableCell({
      width: { size: widths[j], type: WidthType.DXA }, margins: { top: 60, bottom: 60, left: 100, right: 100 },
      borders: { top: border, bottom: border, left: border, right: border },
      shading: header && i === 0 ? { type: ShadingType.CLEAR, color: "auto", fill: NAVY } : (i % 2 === 0 ? { type: ShadingType.CLEAR, color: "auto", fill: PANEL } : undefined),
      children: String(c).split("\n").map((line) => new Paragraph({ bidirectional: /[\u0600-\u06FF]/.test(line) && !/^[A-Za-z]/.test(line),
        alignment: /[\u0600-\u06FF]/.test(line) && !/^[A-Za-z]/.test(line) ? AlignmentType.RIGHT : AlignmentType.LEFT,
        children: [new TextRun({ text: line, font: FONT, size: 19, bold: (header && i === 0) || j === 0, color: header && i === 0 ? "FFFFFF" : undefined,
          rightToLeft: /[\u0600-\u06FF]/.test(line) && !/^[A-Za-z]/.test(line) })] })) })) })) });
}
const gap = () => new Paragraph({ spacing: { after: 120 }, children: [] });

const body = [];
const push = (...x) => body.push(...x);

// ---------------------------------------------------------------- cover
push(new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: "WASHEEJ  |  وشيج", font: FONT, size: 24, bold: true, color: BLUE })] }),
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun({ text: "Data foundation working session — facilitator guide", font: FONT })] }),
  en("For the person running the meeting. Pair it with WASHEEJ_Data_Foundation_Team_Meeting.pptx (9 slides). Spoken parts are written in conversational Saudi Arabic; technical terms stay in English.", { r: { color: SLATE } }),
  table([2400, TW - 2400], [["Item", "Detail"],
    ["Length", "About 35 minutes including discussion (fits a 40-minute slot)"],
    ["People", "Faisal (lead, data foundation and backend) · Ahmed (banking operations, business validation) · Randa (software quality, AI validation, testing) · Dana (UI/UX, RM workflow)"],
    ["Goal", "Agree business assumptions, scenario priorities and evidence rules; leave with an owner and a first task for each person"],
    ["Not the goal", "Approving technical implementation details, or presenting to judges"],
    ["Bring", "The deck; STC_Bank_19_Categories.xlsx (two-company example); STC_Bank_Program_Blueprint.xlsx; this guide with the decision log printed or open"]]),
  gap(),
  h2("Before the meeting (5 minutes)"),
  bullet("Confirm with Ahmed that ahm.xlsx (the 16-category guide) is his earlier version. Slide 3 credits it to him."),
  bullet("Open the deck in Presenter view. Notes on every slide hold the detail; slides stay light."),
  bullet("Have the decision log (section 9) ready to fill live. Ask someone other than the speaker to type."),
  bullet("Ground rule to state at the start: synthetic is synthetic. Nothing in the deck is STC Bank data or STC performance."),
);

// ---------------------------------------------------------------- run of show
push(h1("1. Run of show"),
  table([1100, 900, 4000, TW - 6000], [["Time", "Slides", "What to get from it", "Lead"],
    ["0:00", "1", "Purpose and plan; set the working-session tone", "Faisal"],
    ["0:01", "2", "Stage 1 is done; the honest finding: we detect late", "Faisal"],
    ["0:06", "3–4", "Five categories became the blueprint; Company A vs B", "Ahmed"],
    ["0:12", "5–7", "Data sources; what real and synthetic data show; why data quality matters", "Faisal"],
    ["0:18", "8", "Scenarios and what should trigger a warning — the main discussion", "Ahmed leads the challenge"],
    ["0:30", "9", "Stage 2 at a high level; owners and first tasks", "Faisal, then each owner confirms"],
    ["0:35", "—", "Read back the decision log; set the next check-in", "Note-taker"]]),
  note("If time runs short, shorten slides 5 and 6 to one sentence each. Never cut slide 8: it is why the meeting exists."));

// ---------------------------------------------------------------- opening
push(h1("2. Opening (slide 1)"),
  cue("SAY (about 1.5 minutes)"),
  ar("هلا بالجميع، شكراً إنكم معنا. خلّوني أوضح من البداية: هذا مو عرض للحكام، هذي جلسة عمل. اشتغلنا أنا وأحمد الأيام اللي فاتت على أساس البيانات حق وشيج، وودّنا نمشي معكم على اللي طلع لنا، ونسمع وين تختلفون معنا، ونطلع اليوم بقرارات واضحة وكل واحد يعرف وش مهمته الجاية."),
  ar("عندنا ثلاث أشياء نبي نطلع فيها: أولاً، الكل يفهم ليش أساس البيانات هو اللي يحدد إذا وشيج يقدر ينبّه بدري أو لا. ثانياً، نتفق على الافتراضات البنكية، خصوصاً أي سيناريوهات العملاء أهم، ووش الدليل اللي لازم يكون موجود قبل ما نسمي الشي «تنبيه تراجع». ثالثاً، كل واحد يطلع بمهمة محددة."),
  ar("الخطة قدامكم تحت: وين وصلنا، الـ blueprint، بحث البيانات، وبعدين أغلب الوقت على السيناريوهات، وآخر شي الخطوات الجاية. وقاعدة وحدة قبل نبدأ: أي شي synthetic نقول عنه synthetic، ولا شي في العرض هو بيانات STC Bank."));

// ---------------------------------------------------------------- stage 1
push(h1("3. Stage 1 and the finding (slide 2)"),
  cue("SAY — slide 2, left side (about 2 minutes)"),
  ar("Stage 1 خلص. اللي سويناه بالضبط: فيصل راجع الـ repository كامل، المراحل السبع اللي بنيناها، وشاف وش البيانات الحالية تقدر تدعمه ووش ما تقدر. وصمّم شكل البيانات المستهدف، وبحث في مصادر البيانات الخارجية، وأعاد قياس توقيت الكشف على الـ benchmark حقنا."),
  ar("أحمد أخذ الفئات الخمس اللي عطتنا إياها صاحبة التحدي وحوّلها لدليل: كل فئة وش تعني، ليه تفيد البنك، ووين نستخدمها. وكبر الدليل لـ 19 فئة مع مثال لشركتين بنرجع له بعد شوي. ومع بعض طلع منها الـ Program Blueprint."),
  ar("قارنّا الـ blueprint بالنظام: 24 فئة، 21 مؤشر، 42 سجل. تقريباً 24 من الـ 42 موجودة بشكل أو بآخر، و18 ناقصة. وأبي أكون واضح: هذي نتائج ومقترحات، ما بنينا شي من جديد، والسيناريوهات مسودات نبيكم تتحدونها."),
  cue("SAY — slide 2, right side: the finding (about 3 minutes)"),
  ar("أول شي: إحنا ما نبدأ من الصفر. البيانات، الكشف، التشخيص مع بوابة الأدلة، التحقيق بالذكاء الاصطناعي على نموذج محلي، التوصيات، شاشة مدير العلاقة، والتحقق من البداية للنهاية — كلها مبنية وتشتغل offline. "),
  ar("ثاني شي، وهو الصريح: أعدنا قياس الـ benchmark على 118 عميل المفروض يطلع لهم تنبيه. واحد بالمية بس انكشفوا خلال 30 يوم من بداية التغير، 31% خلال 60 يوم، و59% خلال 90 يوم. الوسيط تقريباً عشرة أسابيع. و78% من التنبيهات طلعت لما إجمالي التحصيل نزل فعلاً. يعني غالباً نشوف التراجع بعد ما يصير واضح."),
  ar("السبب إن البيانات اللي ولّدناها، كل تراجع فيها يبدأ كنزول مباشر. ما فيه مرحلة تظهر فيها إشارات صغيرة والإجمالي لسا طبيعي. فما فيه شي بدري نلقاه أصلاً. وهذي نتائج على بيانات synthetic، مو أداء STC Bank."),
  note("If someone asks “so is the system bad?”: no — the detector does what it was designed to do on the data it was given. The data had no early-warning stage, so early warning could not be measured. That is exactly what Stage 2 fixes."));

// ---------------------------------------------------------------- blueprint
push(h1("4. Presenting the data blueprint (slides 3–4)"),
  cue("SAY — slide 3 (Ahmed can present this one)"),
  ar("صاحبة التحدي عطتنا خمس فئات: اسم الحساب، التحويلات المحلية، تحويل الرواتب، التحويل الداخلي بين الحسابات، وعمليات نقاط البيع. وقالت بوضوح إننا نقدر نضيف ونشيل ونبتكر. وأخذنا هالكلام بجد."),
  ar("أول خطوة كانت دليل فئات: لكل فئة معناها وفايدتها ومكان استخدامها. وأضفنا أشياء يشوفها مدير العلاقة فعلاً: الرصيد التشغيلي، التجارة الإلكترونية، هل العملاء المعتادين لسا يدفعون، الدفعات المجمّعة، الرسوم، جودة الخدمة، الشكاوى، وسياق الشركة. بعدها 19 فئة ومعها مثال شركتين. وآخر شي الـ Program Blueprint: 24 فئة في 6 مجالات، 21 مؤشر، 8 شاشات، دورة حياة الحالة، و42 سجل."),
  ar("وقرار واحد يستاهل نذكره: «اسم الحساب» مو نوع عملية، هو اللي يعرّف الشركة وحساباتها. حتى نموذج الطلب حق STC فيه «Client Name» و«Client Brand Name»."),
  cue("SAY — slide 3, bottom line"),
  ar("خذوا مثال: نقاط البيع نزلت 40%. لحالها ما تثبت شي. ممكن العميل حوّل مبيعاته للمتجر الإلكتروني وهو لسا عندنا، ممكن موسم، ممكن مشكلة تشغيلية مؤقتة، ممكن نقل جزء من شغله لمكان ثاني، وممكن تراجع أوسع. الأخضر مو مشكلة علاقة، والأحمر هو المشكلة. والطريقة الوحيدة نفرّق بينها إننا نشوف باقي الإشارات: الرواتب، الدافعين المعتادين، التسويات، الشكاوى، وهل البيانات وصلت أصلاً."),
  cue("SAY — slide 4 (Ahmed presents; about 3 minutes)"),
  ar("هذا المثال اللي يوضح كل الفكرة. شركتين افتراضيتين من الملف حق أحمد. الثنتين تحصيلهم المعتاد تقريباً مليون بالشهر، والثنتين نقاط البيع عندهم 550 ألف في أغسطس، نفس النزول في الفروع."),
  ar("شركة A، رِواق: البوابة الإلكترونية حقت STC عوّضت النقص. الإجمالي طبيعي، الـ 12 عميل كلهم دفعوا، التسويات في وقتها، والشركة أعلنت حملة صيفية أونلاين. القراءة: انتقال قناة داخل البنك، متابعة دورية بس."),
  ar("شركة B، سُفرة: الإلكتروني ما عوّض. الإجمالي ناقص 35% للشهر الثاني، 6 من 15 عميل ما دفعوا، 6 من 10 تسويات تأخرت، الرسوم زادت، وفيه شكوتين عن تأخر الإيداع، وبيانات الدفعات المجمّعة ناقصة. القراءة: أولوية عالية، ومدير العلاقة يتحقق."),
  ar("ومهم: حتى مع B، وشيج ما يقول «انتقل لمنافس» إلا إذا فيه دليل. في المثال العميل أكّد بعدين — وهذا التأكيد هو النتيجة، ونسجله منفصل عن اللي كنا نعرفه وقت التنبيه."),
  cue("ASK"),
  ar("أحمد، هل هذا يطابق طريقة قراءة مدير العلاقة الفعلية؟ وش الشي اللي تشوفه ناقص؟"));

// ---------------------------------------------------------------- research
push(h1("5. Data research and the visuals (slides 5–7)"),
  cue("SAY — slide 5"),
  ar("الـ synthetic data مو صفوف عشوائية. كل مصدر يعلمنا شي محدد، ولا شي يغني عن معرفة بيانات STC الحقيقية. بيانات نقاط البيع السعودية من ساما حقيقية ومفيدة للمواسم والقطاعات، بس هي إجماليات وطنية مو شركات. صفحات STC الرسمية وشروط القنوات تقول لنا وش المنتجات والقنوات الموجودة. LabX شكله واعد بس الجزء اللي ينزل هو الأفراد بس، وإستوني، وما فيه رخصة واضحة، فنستخدمه كأفكار تصميم بس. MBD-mini بيانات شركات حقيقية بس الـ labels عن شراء منتجات مو عن ترك البنك. Berka يعطينا رقم واحد مفيد: تقريباً 8% من الحسابات ينزل تحصيلها بقوة خلال سنة. وUCI يوضح كيف المشترين المنتظمين يكررون أو يوقفون."),
  ar("موقفنا: نمذجة synthetic مبنية على معرفة من بيانات حقيقية، ولا سجل synthetic مأخوذ من عميل بنك حقيقي."),
  cue("SAY — slide 6, left (REAL data)"),
  ar("هذي بيانات حقيقية وعامة على مستوى المملكة. في أول أسابيع رمضان، بس الملابس ترتفع تقريباً 71% في 2024 و64% في 2025، والمطاعم تنزل تقريباً 26% و20%. لو النظام اعتبر نزول المطعم في رمضان تراجع، بيطلع تنبيهات غلط. وتذكير: هذي إجماليات وطنية، تعلمنا عن المواسم، مو عن علاقة أي شركة مع STC."),
  cue("SAY — slide 6, right (SYNTHETIC)"),
  ar("هذي شركات وهمية من الـ ledger الحالي حقنا: عيادة صار عندها نزول مؤقت ورجعت، وفندق يتراجع تدريجياً لين وصل خُمس مستواه. الثنتين نزلوا بقوة في البداية، بس وحدة بس فيها مشكلة علاقة. ولاحظوا الفندق: أول إشارة هي النزول نفسه، ما فيه شي أصغر تغيّر قبله. وهذا اللي بنضيفه في Stage 2."),
  cue("SAY — slide 7"),
  ar("الفكرة لغير المتخصصين: ذكاء اصطناعي قوي على بيانات غير واقعية يعطيك إجابات واثقة وغلط. البيانات الضعيفة تسبب تنبيهات غلط في رمضان، وتفوّت الإشارات البدرية، وتقرأ تحويل بين حسابات الشركة نفسها كأنه فلوس طالعة، وتقرأ ملف ناقص كأنه انهيار، وفي الآخر ترسل مدير العلاقة يكلم عميل عن مشكلة مو موجودة."),
  ar("وعلى اليمين ثلاث حالات تبين نفس الشي في رسم بسيط: صفر حقيقي لأن المحل مقفل في العيد، بيانات مفقودة لأن الملف ما وصل، وبيانات متأخرة بتوصل بعدين. القاعدة اللي نقترحها: المفقود عمره ما يصير صفر، والإشارة المعتمدة عليه بس هي اللي توقف."),
  note("Do not quote a quality score for a new dataset — none has been measured. The quality plan defines automated checks that Stage 2 will run."));

// ---------------------------------------------------------------- scenarios
push(h1("6. Scenario discussion (slide 8) — the main part"),
  en("Aim: about 12 minutes. Ahmed leads the challenge; the facilitator keeps time and makes sure every decision is written down."),
  cue("SAY — slide 8"),
  ar("هذي 7 من 12 سيناريو كتبناها كمسودات، ومرتبة حسب وش المفروض وشيج يسوي: «Should stay quiet» يعني ما يطلع تنبيه أبداً، زي العميل المستقر. «Looks bad, isn't» شكلها تراجع بس مو تراجع: مواسم، نزول مؤقت، أو منتج نزل والعميل انتقل لقناة ثانية داخل STC. «Warn early» هي اللي نبي ننبّه فيها قبل الضرر: الدافعين المعتادين يوقفون، أو الرواتب تطلع فرع فرع. و«Say not sure» لما البيانات ناقصة، الصح نقول INCONCLUSIVE ونبلّغ مسؤول البيانات."),
  ar("والخمسة الباقية للموجة الجاية: عميل ينمو، تحويلات بين حسابات الشركة نفسها، تأخر التسويات، تراجع في أكثر من خدمة، واحتمال انتقال جزء من الشغل برا البنك لما يكون فيه دليل."),
  cue("ASK — slide 8, first question"),
  table([TW / 2, TW / 2], [["Question (English)", "السؤال (للنقاش)"],
    ["Are these scenarios realistic for Saudi corporate customers?", "هل هالسيناريوهات واقعية لعملاء الشركات في السعودية؟"],
    ["Which scenarios should be prioritised?", "أي سيناريوهات نبدأ فيها أول؟"],
    ["What important business behaviour are we missing?", "وش السلوك المهم اللي فاتنا؟"],
    ["Which false-alarm traps worry an RM most?", "أي إنذار كاذب يزعج مدير العلاقة أكثر شي؟"]]),
  gap(),
  cue("GO DEEPER if time allows (detail not on the slide)"),
  ar("هنا قلب النقاش. ثلاث سيناريوهات جنب بعض: تراجع التحصيل من الدافعين المعتادين، تغير الرواتب في فرع واحد، واحتمال انتقال جزء من الشغل برا البنك. لكل واحد: وش يصير، وش الإشارة اللي ممكن تطلع أول، وش التفسيرات الثانية، متى نعتبره تنبيه حقيقي، متى يكون إنذار كاذب، ووش يسوي وشيج لو الدليل ضعيف."),
  ar("مثال الـ blueprint نفسه: شركة خدمات تعودت ترفع ملفات رواتب لأربع فروع، ووصل ثلاثة بس. وشيج ما يقول إن الراتب متأخر قبل موعده، ويشيك هل الملف وصل عن طريق API، ويشيك هل مصدر البيانات مكتمل. وبعدها بس يطلع تنبيه مع خطوة واضحة لمدير العلاقة قبل يوم الصرف."),
  cue("ASK — slide 8, “Decide today” (record each answer)"),
  table([3100, TW - 3100], [["Decision question", "Prompt to use if the room is quiet"],
    ["What evidence is enough to call something a deterioration warning?", "Two independent signal families weakening, or one strong leading signal that persists for two cycles — too strict, too loose?"],
    ["How do we tell a normal channel shift from a broader decline?", "If the total across STC channels is stable, it is a shift; if the total is falling, it is a possible decline — agree?"],
    ["Which indicators would an RM actually use?", "Dana: which three would you put first on the alert screen?"],
    ["What should WASHEEJ do when information is incomplete?", "Abstain (INCONCLUSIVE), route a data task to the data owner, and keep the other signals running — agree?"],
    ["What must never happen?", "e.g. never say “moved to a competitor” without verified evidence; never call payroll late before payday"]]),
  gap(),
  h2("Per-scenario prompts for Ahmed (use if the discussion needs structure)"),
  table([2300, 2450, 2450, TW - 7200], [["", "Declining collections", "Payroll at one branch", "Possible move outside the bank"],
    ["What happens to the company?", "Some regular payers stop paying via STC", "One branch's payroll file stops arriving", "Money swept to its own account at another bank"],
    ["What may appear first?", "Usual payers overdue while totals look normal", "File late or missing at cut-off; fewer employees paid", "Rising share of incoming money moved out; balance shrinking"],
    ["Other explanations", "Contract ended, season, late payer, data gap", "Branch closed, headcount cut, payday moved, API upload", "Routine pooling, loan repayment, ownership not proven"],
    ["Genuine early warning if…", "Several payers overdue 2+ cycles, no known reason", "Missing 2+ cycles, branch still open, no channel change", "Ownership verified at the time and share keeps rising with other signals"],
    ["False positive if…", "Payers not yet due; known project end", "Not yet payday; file came another way", "Matches the company's normal pooling"],
    ["If evidence is insufficient", "Watch; RM asks one specific question", "Ask payroll operations to check the file reference", "Report as an unverified hypothesis"]]),
  gap(),
  h2("Handling disagreement or unclear answers"),
  bullet("Separate the claim from the evidence: “What would we expect to see in the data if that were true?” Write the answer down — it becomes a scenario signal or a test."),
  bullet("If two views stay apart after two minutes, record both as options in the decision log, name an owner (usually Ahmed) and a date to decide. Move on."),
  bullet("If a point depends on how STC Bank actually works (e.g. whether beneficiary names are visible), mark it “Ask STC” — do not settle it by guessing."),
  bullet("If the discussion drifts into technical design (tables, algorithms), park it: “That's Faisal's and Randa's call; we'll review it through the tests.”"),
  bullet("If nobody answers, use the prompt column above, or ask Ahmed directly for the banking view and Dana for the RM view."),
  ar("عبارات تساعدك: «خلّنا نكتب الرأيين ونحدد مين يحسمها ومتى» — «وش اللي المفروض نشوفه في البيانات لو هالكلام صحيح؟» — «هذي نسألها STC، ما نخمّنها» — «هذا قرار تقني، نرجع له في الاختبارات»."));

// ---------------------------------------------------------------- stage 2
push(h1("7. Stage 2 explanation (slide 9, top)"),
  cue("SAY (about 2.5 minutes)"),
  ar("Stage 2 ما يبدأ إلا بعد ما نتفق اليوم. وعلى مستوى عالي هو ست خطوات: نرتب شكل البيانات المتفق عليه، نقوّي البيانات والسيناريوهات، نتحقق من الجودة والتوقيت، نقيس هل صرنا ننبّه بدري بما يكفي مقارنة بالنسخة الحالية، نربطها بالنظام الموجود، وبعدين نتحقق من التجربة كاملة لمدير العلاقة."),
  ar("النظام الحالي يبقى زي ما هو، وStage 2 يبني فوقه ويتقاس مقابله. واللي نحتاج نتفق عليه اليوم هو الجانب البنكي: أولويات السيناريوهات، الدليل المطلوب للتنبيه، قاعدة انتقال القناة، التصرف لما البيانات ناقصة، المؤشرات اللي يشوفها مدير العلاقة أول، والمسؤوليات. أما القرارات التقنية فهي عند أصحابها، وتنراجع عن طريق الاختبارات والـ benchmark."),
  note("Keep it at this level. Do not walk through table designs, generation methods, seeds, prompts or algorithm choices in this meeting. If asked about the deadline: the full design is bigger than what fits before submission; the team will agree a focused first slice."));

// ---------------------------------------------------------------- tasks
push(h1("8. Task assignments (slide 9, table)"),
  table([1250, 2000, 2700, 1900, TW - 7850], [["Member", "Responsibility", "Immediate task", "Deliverable", "Depends on"],
    ["Faisal", "Data foundation and backend lead; integration with the existing system", "Turn today's decisions into the agreed data structure and interface contracts; prepare a small sample data pack", "Data contract v0.1 + sample data pack", "Today's scenario and evidence decisions"],
    ["Ahmed", "Banking behaviour, business validation, detection-system understanding", "Review the first-set scenarios; list false-alarm cases; define the evidence each warning needs; check RM actions make business sense", "Annotated scenario sheet + evidence rules", "Scenario list shared today"],
    ["Randa", "Software engineering, clean code, AI validation, testing, integration quality", "Draft the validation and QA plan: code-quality review approach, data validation and consistency tests, AI investigation and output cases, evidence-traceability and failure cases; integrated testing once structures and interfaces are stable", "Test plan + first test-case list", "Data contract v0.1 (Faisal); evidence rules (Ahmed)"],
    ["Dana", "UI/UX and the RM workflow", "Review the proposed information from an RM's view; map the RM journey; define the portfolio dashboard and the alert/investigation detail (evidence, alternatives, confidence, recommendation); list the fields and outputs the interface needs", "Journey map + wireframes + field list", "Can start now with the current app and sample data; aligns with the contract when ready"]]),
  gap(),
  cue("SAY"),
  ar("خلّونا نمشي صف صف ونأكد. فيصل: يقود أساس البيانات والـ backend، وأول شي يطلعه عقد بيانات وعينة بيانات صغيرة عشان ما أحد يتعطل. أحمد: الضمير البنكي للبيانات، يراجع السيناريوهات ويحدد الإنذارات الكاذبة والدليل اللي يحتاجه كل تنبيه. رندة: الجودة والتحقق — اختبارات البيانات، حالات اختبار لتحقيق الذكاء الاصطناعي وأدلته، وحالات الفشل، والاختبار المتكامل يبدأ لما الهياكل والواجهات تثبت. دانة: تجربة مدير العلاقة — رحلته، وش يطلع في لوحة المحفظة، وكيف نعرض الدليل والتفسيرات البديلة والثقة والتوصية، وقائمة الحقول اللي تحتاجها الواجهة، وتقدر تبدأ من الحين على التطبيق الحالي."));

// ---------------------------------------------------------------- decision log
push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun({ text: "9. Decision log (fill during the meeting)", font: FONT })] }),
  en("Status: Agreed · Agreed with change · Open (owner + date) · Ask STC"),
  table([600, 3300, 2700, 1200, 1200, TW - 9000], [["#", "Decision", "What we agreed", "Status", "Owner", "By when"],
    ["D1", "First-set scenarios (slide 8): keep, drop or add?", "", "", "", ""],
    ["D2", "Evidence needed before a “deterioration warning”", "", "", "", ""],
    ["D3", "Rule for a channel shift vs a broader decline", "", "", "", ""],
    ["D4", "What WASHEEJ does when data is incomplete or late", "", "", "", ""],
    ["D5", "Indicators the RM sees first (top three)", "", "", "", ""],
    ["D6", "Statements WASHEEJ must never make without evidence", "", "", "", ""],
    ["D7", "Owners, first tasks and the interface between them", "", "", "", ""],
    ["D8", "Next check-in date", "", "", "", ""],
    ["D9", "", "", "", "", ""], ["D10", "", "", "", "", ""]]),
  gap(),
  h2("Questions to send to STC Bank (collect during the meeting)"),
  table([600, TW - 600], [["#", "Question"], ["Q1", "Is “Account name” the legal client name, the brand name, or the account title?"],
    ["Q2", "Can the bank see who owns an external account (e.g. beneficiary name), so a move to the company's own account elsewhere can be recognised?"],
    ["Q3", "Is payroll visible by branch and by employee, and is the Mudad/WPS status visible?"], ["Q4", "Is POS data available per terminal and day, with terminal → branch mapping?"],
    ["Q5", "What confirmed outcome would the bank accept as relationship deterioration?"], ["Q6", ""], ["Q7", ""]]));

// ---------------------------------------------------------------- closing
push(h1("10. Closing (about 1 minute)"),
  cue("SAY"),
  ar("نرجع بسرعة على اللي اتفقنا عليه (اقرأ سجل القرارات). كل واحد عنده مهمته وموعدها، والنقاط المفتوحة لها مسؤول وتاريخ، والأسئلة اللي تحتاج STC بنرسلها. موعدنا الجاي [يُحدد الآن]."),
  ar("وشكر خاص لأحمد على شغل الفئات والمثال اللي وضّح الفكرة لنا كلنا، وشكراً لكم كلكم على التحدي والملاحظات. الهدف واضح: وشيج ينبّه بدري، وبدليل، وبدون ما يخوّف مدير العلاقة على شي مو موجود. يعطيكم العافية."));

// ---------------------------------------------------------------- appendix
push(h1("Appendix — facts you may be asked, and what not to claim"),
  table([3600, 3300, TW - 6900], [["Fact", "Value", "Source"],
    ["Built phases", "0–7 complete, offline end to end", "IMPLEMENTATION_STATUS.md; docs/VALIDATION.md"],
    ["Detection timing (synthetic holdout, n = 118)", "1% / 31% / 59% within 30 / 60 / 90 days; median 10.1 weeks; 78% of alerts on total collections", "docs/data_foundation_v2/01_REPO_AUDIT.md §4"],
    ["Blueprint size", "24 categories, 6 domains, 21 indicators, 8 screens, 42 records", "STC_Bank_Program_Blueprint.xlsx"],
    ["Records that exist today", "About 24 of 42 in some form; 18 missing", "02_BLUEPRINT_MAPPING.md §5"],
    ["Ramadan sector contrast (real)", "Clothing +71% (2024), +64% (2025); restaurants −26%, −20%", "data/original sector file (SAMA via KAPSARC)"],
    ["Current synthetic ledger", "400 fictional companies, 4 years daily, 544 accounts", "data/processed/synthetic/dev"],
    ["Decline base rate (real, historical)", "About 8% of accounts with a ≥30% inflow drop", "Berka checks output"]]),
  gap(),
  h2("Do not claim"),
  bullet("That any figure is STC Bank performance or real-world accuracy — all benchmarks are synthetic."),
  bullet("That a new dataset or a data-quality score exists — Stage 2 has not started."),
  bullet("That a company “moved to a competitor” without verified evidence, even in examples."),
  bullet("That LabX, MBD, Berka or UCI represent Saudi corporate customers."),
  bullet("That Stage 2 is approved, or that the team must approve technical implementation details."));

const doc = new Document({
  creator: "WASHEEJ team", title: "WASHEEJ data foundation meeting guide",
  styles: {
    default: { document: { run: { font: "Arial", size: 21 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", run: { font: "Arial", size: 40, bold: true, color: NAVY }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 30, bold: true, color: NAVY }, paragraph: { spacing: { before: 360, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 24, bold: true, color: TEAL }, paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [{ reference: "b", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  sections: [{ properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
      new TextRun({ text: "WASHEEJ · Data foundation meeting guide · Internal · page ", font: FONT, size: 16, color: SLATE }),
      new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: SLATE })] })] }) },
    children: body }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log("wrote", OUT); });

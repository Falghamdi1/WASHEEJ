const S = require("./strings.js"); const fs = require("fs");
const dur = [12, 18, 25, 20, 15, 15, 20, 13, 10, 14, 8, 10];
const dirEN = [
  "Navy background. Title fades in, then the subtitle. The four answer chips slide in one at a time and hold.",
  "The three numbered points appear in sequence. The two figures count up to 10–15% and 1–2%. Source line fades in last.",
  "The three cause cards appear top to bottom. The chart line draws across; Ramadan and Eid bars light up as the narration reaches the calendar. The two stat cards pop in.",
  "The four phase chips light up in order. Steps 1 to 10 tick in under them. Step 8, INCONCLUSIVE, pulses once. Caption fades in.",
  "The three charts draw at the same time so the drops look alike. Client A's verdict chip appears first, then its sentence.",
  "Cut to the table. Column B highlights, then column C. Rows reveal top to bottom. Keep the synthetic-data caption on screen throughout.",
  "A marker travels along the five boxes. At the validation gate, show one unsupported sentence being struck out and removed. The rules list ticks in.",
  "Slow push-in on the interface. The explanation bars fill. The evidence columns appear. A cursor moves to Approve and clicks.",
  "Pipeline boxes connect one after another toward Human decision. The three status columns fade in below.",
  "The limits list appears line by line. The first-check card and the strengthening card fade in together.",
  "Table rows appear one at a time. The CRI row highlights last.",
  "Role cards rise in order. Timeline dots light up in date order. Hold the final frame for three seconds.",
];
const dirAR = [
  "خلفية كحلية. يظهر العنوان ثم العنوان الفرعي، ثم تدخل بطاقات الإجابات الأربع واحدة تلو الأخرى.",
  "تظهر النقاط الثلاث المرقّمة بالتتابع، ويتصاعد الرقمان حتى قيمتيهما، ثم يظهر سطر المصادر.",
  "تظهر بطاقات الأسباب الثلاثة من الأعلى إلى الأسفل. يُرسم خط الرسم البياني وتُضاء أعمدة رمضان والعيدين عند ذكر التقويم، ثم تظهر بطاقتا الأرقام.",
  "تُضاء المراحل الأربع بالترتيب من اليمين إلى اليسار، وتظهر الخطوات من 1 إلى 10. تنبض الخطوة 8 «غير حاسم» مرة واحدة.",
  "تُرسم الرسوم الثلاثة في وقت واحد ليبدو الانخفاض متشابهًا. يظهر حكم العميل أ أولًا ثم جملته.",
  "انتقال إلى الجدول. يُبرز عمود العميل ب ثم عمود العميل ج، وتظهر الصفوف من الأعلى إلى الأسفل. تبقى عبارة البيانات الاصطناعية ظاهرة طوال المشهد.",
  "علامة تتحرك عبر الصناديق الخمسة من اليمين إلى اليسار. عند بوابة التحقق تُشطب جملة غير مدعومة وتُحذف. ثم تظهر القواعد.",
  "اقتراب بطيء من الواجهة. تمتلئ أشرطة التفسيرات وتظهر أعمدة الأدلة، ثم يتحرك المؤشر إلى زر «اعتماد».",
  "تتصل صناديق المسار واحدًا بعد آخر حتى «قرار الإنسان»، ثم تظهر أعمدة الحالة الثلاثة.",
  "تظهر قائمة الحدود سطرًا سطرًا، ثم بطاقتا الاختبار الأول وما يقوّي المشروع.",
  "تظهر صفوف الجدول صفًا صفًا، ويُبرز صف CRI في النهاية.",
  "ترتفع بطاقات الأدوار بالترتيب، وتُضاء نقاط الجدول الزمني حسب التواريخ. يثبت الإطار الأخير ثلاث ثوانٍ.",
];
const strip = (n) => n.replace(/^\[[^\]]+\]\s*/, "");
let t = 0; const tc = dur.map((d) => { const a = t; t += d; const f = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; return `${f(a)}–${f(t)}`; });
const words = S.en.notes.map(strip).join(" ").split(/\s+/).length;
let md = `# CRI Explainer Video — Storyboard and Narration (English and Arabic)

Status: production-ready storyboard. A narrated video was **not rendered** in this session because no voice-recording or speech tool was available. A timed silent animatic and all scene images are supplied instead.

## Production specification
- Length: 3:00, 12 scenes. Frame: 1920×1080, 30 fps.
- Visuals: scene images \`scene-01.png\` to \`scene-12.png\` in each language's asset archive. They match the slide decks one to one.
- Identity: deep navy background or white content frames, one blue accent, teal / amber / red reserved for the three verdicts, slate for INCONCLUSIVE.
- Type: Arial (English), IBM Plex Sans Arabic (Arabic). Arabic scenes are fully right-to-left: mirrored layout, flows running right to left.
- Motion: fades, line draws and short slides only (0.3–0.5 s). No 3D, no glow.
- Voice: calm and clear. English about 145 words per minute (script is ${words} words). Arabic in Modern Standard Arabic at a measured pace.
- Music: optional, low and neutral, ducked under the voice.
- Mandatory on-screen label during scenes 5 to 8: "Illustrative · synthetic data" / «بيانات اصطناعية لأغراض التوضيح».
- Do not add figures, client names or claims that are not in the slides.

## How to produce the narrated video
1. Fastest: open the PowerPoint deck, use Record (the narration for each slide is in its speaker notes with timings), then Export as video.
2. With an editor: place the scene images on a timeline using the timings below, record the narration, and apply the animation directions.

## English version

| # | Time | Scene image | Narration | Animation direction |
|---|---|---|---|---|
`;
S.en.notes.forEach((n, i) => { md += `| ${i + 1} | ${tc[i]} | scene-${String(i + 1).padStart(2, "0")}.png | ${strip(n)} | ${dirEN[i]} |\n`; });
md += `\n## النسخة العربية\n\nالمشاهد العربية معكوسة الاتجاه بالكامل (من اليمين إلى اليسار)، والتعليق بالعربية الفصحى المبسطة بإيقاع هادئ.\n\n| # | التوقيت | صورة المشهد | نص التعليق الصوتي | توجيه الحركة |\n|---|---|---|---|---|\n`;
S.ar.notes.forEach((n, i) => { md += `| ${i + 1} | ${tc[i]} | scene-${String(i + 1).padStart(2, "0")}.png | ${strip(n)} | ${dirAR[i]} |\n`; });
md += `\n## Final checks before publishing\n- Every synthetic chart carries its label.\n- No statement implies access to STC Bank client records.\n- Real-data figures (35% vs 5%; +71% and −26%) are attributed to SAMA weekly point-of-sale data via KAPSARC and described as aggregate consumer spending.\n- English and Arabic versions say the same things in the same order.\n`;
fs.writeFileSync("../out/CRI_Video_Storyboard_EN_AR.md", md); console.log("words", words, "bytes", md.length);

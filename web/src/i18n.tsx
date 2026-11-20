import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Lang = 'en' | 'ar'

const T = {
  sim_label: { en: 'Synthetic data simulation · not STC Bank data', ar: 'محاكاة ببيانات اصطناعية · ليست بيانات بنك STC' },
  tagline: { en: 'Understand the relationship before it weakens', ar: 'نفهم العلاقة قبل أن تتراجع' },
  nav_overview: { en: 'Overview', ar: 'نظرة عامة' },
  nav_live: { en: 'Live monitoring', ar: 'المراقبة الحية' },
  nav_timeline: { en: 'Timeline', ar: 'الخط الزمني' },
  nav_cases: { en: 'Cases', ar: 'الحالات' },
  nav_customers: { en: 'Portfolio', ar: 'المحفظة' },
  nav_lab: { en: 'Scenario lab', ar: 'مختبر السيناريوهات' },
  nav_eval: { en: 'Evaluation', ar: 'التقييم' },
  g_work: { en: 'Work', ar: 'العمل' },
  g_engine: { en: 'Engine', ar: 'المحرك' },
  g_assure: { en: 'Assurance', ar: 'الضمان' },
  sim_date: { en: 'Simulated date', ar: 'التاريخ المحاكى' },
  st_ready: { en: 'Ready', ar: 'جاهز' }, st_running: { en: 'Processing', ar: 'قيد المعالجة' }, st_paused: { en: 'Paused', ar: 'متوقف مؤقتاً' },
  st_stopped: { en: 'Stopped', ar: 'متوقف' }, st_completed: { en: 'Completed', ar: 'اكتمل' }, st_offline: { en: 'Engine offline', ar: 'المحرك غير متصل' },
  play: { en: 'Run', ar: 'تشغيل' }, pause: { en: 'Pause', ar: 'إيقاف مؤقت' }, step_day: { en: 'Step 1 day', ar: 'يوم واحد' },
  step_month: { en: 'Step to next snapshot', ar: 'حتى اللقطة التالية' }, run_all: { en: 'Run to end', ar: 'حتى النهاية' },
  reset: { en: 'Reset', ar: 'إعادة ضبط' }, stop: { en: 'Stop', ar: 'إيقاف' },
  speed: { en: 'Speed', ar: 'السرعة' }, days_per_s: { en: 'days/s', ar: 'يوم/ث' }, max: { en: 'max', ar: 'أقصى' },
  dataset: { en: 'Dataset', ar: 'مجموعة البيانات' }, from: { en: 'From', ar: 'من' }, to: { en: 'To', ar: 'إلى' },
  apply: { en: 'Load', ar: 'تحميل' },
  // concern levels
  high_priority: { en: 'High-priority investigation', ar: 'تحقيق عالي الأولوية' }, early_warning: { en: 'Early warning', ar: 'إنذار مبكر' },
  monitor: { en: 'Monitor', ar: 'مراقبة' }, contextual_change: { en: 'Contextual change', ar: 'تغيّر له سياق' },
  inconclusive: { en: 'Inconclusive', ar: 'غير حاسم' }, normal: { en: 'Normal', ar: 'طبيعي' }, no_case: { en: 'No case', ar: 'لا حالة' },
  // verdicts
  v_seasonal: { en: 'Seasonal', ar: 'موسمي' }, v_contraction: { en: 'Business contraction', ar: 'انكماش النشاط' },
  v_deterioration: { en: 'Relationship deterioration', ar: 'تراجع العلاقة' }, v_inconclusive: { en: 'Inconclusive', ar: 'غير حاسم' },
  // overview
  ov_title: { en: 'Portfolio overview', ar: 'نظرة على المحفظة' },
  ov_sub: { en: 'Everything below is what the engine has processed up to the simulated date.', ar: 'كل ما يلي هو ما عالجه المحرك حتى التاريخ المحاكى.' },
  customers: { en: 'Customers', ar: 'العملاء' }, monitored: { en: 'Monitored', ar: 'تحت المراقبة' }, open_cases: { en: 'Open cases', ar: 'حالات مفتوحة' },
  warnings: { en: 'Warnings', ar: 'إنذارات' }, suppressed: { en: 'Suppressed', ar: 'مستبعدة' }, records: { en: 'Records processed', ar: 'سجلات معالجة' },
  dq: { en: 'Data-quality warnings', ar: 'تنبيهات جودة البيانات' },
  portfolio_split: { en: 'Customers by latest concern level', ar: 'العملاء حسب آخر مستوى قلق' },
  trend: { en: 'Cases opened by month and concern level', ar: 'الحالات حسب الشهر ومستوى القلق' },
  attention: { en: 'Needs attention', ar: 'تحتاج انتباهاً' }, attention_empty: { en: 'No early warnings yet. Start the simulation to process activity.', ar: 'لا إنذارات بعد. شغّل المحاكاة لمعالجة النشاط.' },
  activity: { en: 'Money in through the bank, all customers', ar: 'الأموال الواردة عبر البنك، كل العملاء' },
  actual: { en: 'Actual', ar: 'الفعلي' }, expected: { en: 'Expected', ar: 'المتوقع' }, band: { en: 'Expected range', ar: 'النطاق المتوقع' },
  sectors: { en: 'Sector × concern (latest per customer)', ar: 'القطاع × مستوى القلق (الأحدث لكل عميل)' },
  explanations: { en: 'Primary explanations', ar: 'التفسيرات الرئيسية' }, recent: { en: 'Latest engine activity', ar: 'آخر نشاط للمحرك' },
  start_sim: { en: 'Open live monitoring', ar: 'افتح المراقبة الحية' },
  // live
  live_title: { en: 'Live monitoring', ar: 'المراقبة الحية' },
  live_sub: { en: 'Synthetic records replayed in time order. Monthly snapshots arrive on day 1 of the next month; interactions on their own dates.',
    ar: 'سجلات اصطناعية تُعاد بالترتيب الزمني. تصل اللقطة الشهرية في اليوم الأول من الشهر التالي، والتفاعلات في تواريخها.' },
  p_records: { en: 'Records received', ar: 'سجلات مستلمة' }, p_baselines: { en: 'Baseline checks', ar: 'فحوص خط الأساس' },
  p_detect: { en: 'Candidates', ar: 'تغيّرات مرشحة' }, p_invest: { en: 'Investigations', ar: 'تحقيقات' }, p_gate: { en: 'Gate checks', ar: 'فحوص البوابة' },
  p_concern: { en: 'Assessed', ar: 'تقييمات' }, p_cases: { en: 'RM cases', ar: 'حالات لمدير العلاقة' },
  feed: { en: 'Engine event feed', ar: 'سجل أحداث المحرك' }, feed_empty: { en: 'No events yet. Press Run or Step to process the first day.', ar: 'لا أحداث بعد. اضغط تشغيل أو خطوة لمعالجة اليوم الأول.' },
  filter_all: { en: 'All', ar: 'الكل' }, filter_cases: { en: 'Cases', ar: 'الحالات' }, filter_records: { en: 'Records', ar: 'السجلات' }, filter_dq: { en: 'Data quality', ar: 'جودة البيانات' },
  throughput: { en: 'Throughput', ar: 'الإنتاجية' }, last_event: { en: 'Last processed', ar: 'آخر معالجة' }, delivered_to: { en: 'Snapshots delivered to', ar: 'اللقطات مسلّمة حتى' },
  processing_date: { en: 'processing date', ar: 'تاريخ المعالجة' }, dataset_date: { en: 'dataset date', ar: 'تاريخ السجل' },
  // timeline
  tl_title: { en: 'Day-by-day timeline', ar: 'الخط الزمني يوماً بيوم' },
  tl_sub: { en: 'Pick a processed day. Dataset dates, simulated processing dates and engine events are labelled separately.', ar: 'اختر يوماً تمت معالجته. تواريخ السجلات وتواريخ المعالجة وأحداث المحرك معروضة بشكل منفصل.' },
  tl_records: { en: 'Records delivered', ar: 'السجلات المسلّمة' }, tl_engine: { en: 'Engine activity', ar: 'نشاط المحرك' }, tl_cases: { en: 'Detections and cases', ar: 'الاكتشافات والحالات' },
  tl_none: { en: 'Nothing arrived on this day.', ar: 'لم يصل شيء في هذا اليوم.' }, tl_future: { en: 'Not processed yet.', ar: 'لم تتم معالجته بعد.' },
  snapshot_note: { en: 'Monthly aggregate for the previous month. The dataset holds no daily financial records.', ar: 'مجموع شهري للشهر السابق. لا توجد سجلات مالية يومية في البيانات.' },
  vs_prev: { en: 'vs previous month', ar: 'مقارنة بالشهر السابق' },
  // cases
  cases_title: { en: 'Cases', ar: 'الحالات' }, cases_sub: { en: 'Every case the engine opened, suppressed or listed, with the rule that set its level.', ar: 'كل حالة فتحها المحرك أو استبعدها أو أدرجها، مع القاعدة التي حددت مستواها.' },
  search: { en: 'Search customer or case', ar: 'ابحث عن عميل أو حالة' }, status: { en: 'Status', ar: 'الحالة' }, sector: { en: 'Sector', ar: 'القطاع' },
  rm: { en: 'RM', ar: 'مدير العلاقة' }, any: { en: 'Any', ar: 'الكل' },
  col_case: { en: 'Case', ar: 'الحالة' }, col_customer: { en: 'Customer', ar: 'العميل' }, col_concern: { en: 'Concern', ar: 'القلق' },
  col_verdict: { en: 'Outcome', ar: 'النتيجة' }, col_expl: { en: 'Primary explanation', ar: 'التفسير الرئيسي' }, col_breadth: { en: 'Signals', ar: 'الإشارات' },
  col_month: { en: 'Data month', ar: 'شهر البيانات' }, col_opened: { en: 'Processed', ar: 'عولجت' }, col_priority: { en: 'Priority (SAR)', ar: 'الأولوية (ريال)' },
  col_status: { en: 'Status', ar: 'الحالة' }, s_open: { en: 'Open', ar: 'مفتوحة' }, s_suppressed: { en: 'Suppressed', ar: 'مستبعدة' }, s_listed: { en: 'Listed', ar: 'مدرجة' },
  progression: { en: 'Case progression', ar: 'مسار الحالات' }, no_cases: { en: 'No cases match these filters.', ar: 'لا توجد حالات مطابقة.' },
  // case
  what_changed: { en: 'What changed', ar: 'ما الذي تغيّر' }, competing: { en: 'Competing explanations', ar: 'التفسيرات المتنافسة' },
  decision_col: { en: 'Assessment and decision', ar: 'التقييم والقرار' }, why_level: { en: 'Why this level', ar: 'لماذا هذا المستوى' },
  questions: { en: 'The ten questions', ar: 'الأسئلة العشرة' }, evidence_for: { en: 'Supports', ar: 'يدعم' }, evidence_against: { en: 'Contradicts', ar: 'يعارض' },
  missing: { en: 'Missing or unknown', ar: 'ناقص أو غير معروف' }, outcome_level: { en: 'Outcome (diagnosis)', ar: 'النتيجة (التشخيص)' },
  report: { en: 'Investigation report', ar: 'تقرير التحقيق' }, action: { en: 'Recommended action', ar: 'الإجراء الموصى به' }, never: { en: 'Never', ar: 'لا يجوز' },
  decide: { en: 'Your decision', ar: 'قرارك' }, approve: { en: 'Approve', ar: 'اعتماد' }, edit: { en: 'Edit action', ar: 'تعديل الإجراء' }, dismiss: { en: 'Dismiss', ar: 'رفض' },
  reason: { en: 'Reason', ar: 'السبب' }, note: { en: 'Note', ar: 'ملاحظة' }, record: { en: 'Record decision', ar: 'تسجيل القرار' },
  recorded: { en: 'Decision recorded', ar: 'سُجّل القرار' }, interactions: { en: 'Interactions in the 120 days before the case (original Arabic)', ar: 'التفاعلات خلال 120 يوماً قبل الحالة (النص العربي الأصلي)' },
  all_interactions: { en: 'All interactions delivered so far (original Arabic)', ar: 'كل التفاعلات المسلّمة حتى الآن (النص العربي الأصلي)' },
  outcome: { en: 'Outcome after the case', ar: 'النتيجة بعد الحالة' }, outcome_note: { en: 'Observed afterwards; not evidence that any action caused it.', ar: 'ما لوحظ لاحقاً، وليس دليلاً على أن الإجراء تسبب فيه.' },
  trail: { en: 'Engine trail for this case', ar: 'مسار المحرك لهذه الحالة' }, gate_pass: { en: 'Evidence gate passed: every number traces to an evidence item.', ar: 'اجتاز فحص الأدلة: كل رقم يعود إلى دليل.' },
  gate_block: { en: 'Evidence gate blocked the draft.', ar: 'حجبت بوابة الأدلة المسودة.' }, local_model: { en: 'Write with local model', ar: 'اكتب بالنموذج المحلي' },
  local_running: { en: 'Local model writing (about 20 to 40 s)…', ar: 'النموذج المحلي يكتب (حوالي 20 إلى 40 ثانية)…' },
  products_affected: { en: 'Signal families moving away', ar: 'عائلات الإشارات المتراجعة' }, measures: { en: 'Measures in the case window', ar: 'المقاييس في فترة الحالة' },
  customer_profile: { en: 'Customer profile', ar: 'ملف العميل' }, back: { en: 'Back', ar: 'رجوع' },
  // customers
  portfolio_title: { en: 'Corporate portfolio', ar: 'محفظة الشركات' }, portfolio_sub: { en: 'Customers as known to the engine on the simulated date.', ar: 'العملاء كما يعرفهم المحرك في التاريخ المحاكى.' },
  products: { en: 'Products', ar: 'المنتجات' }, latest: { en: 'Latest concern', ar: 'آخر مستوى قلق' }, history: { en: 'Case history', ar: 'سجل الحالات' },
  monthly: { en: 'Monthly records delivered so far', ar: 'السجلات الشهرية المسلّمة حتى الآن' }, tenure: { en: 'Customer since', ar: 'عميل منذ' },
  employees: { en: 'Employees', ar: 'الموظفون' }, size: { en: 'Size', ar: 'الحجم' },
  // lab
  lab_title: { en: 'Scenario lab', ar: 'مختبر السيناريوهات' },
  lab_sub: { en: 'Expected scenario against what WASHEEJ concluded. Evaluation only: the answer key is joined after the engine run and never reaches the engine.',
    ar: 'السيناريو المتوقع مقابل ما توصل إليه وشيج. للتقييم فقط: يُضم مفتاح الإجابة بعد تشغيل المحرك ولا يصل إليه أبداً.' },
  scenario: { en: 'Scenario', ar: 'السيناريو' }, expected_behaviour: { en: 'Expected behaviour', ar: 'السلوك المتوقع' }, met: { en: 'Met', ar: 'تحقق' },
  watch_live: { en: 'Replay this dataset live', ar: 'أعد تشغيل هذه البيانات مباشرة' }, running_lab: { en: 'Running the engine over the whole dataset…', ar: 'تشغيل المحرك على كامل البيانات…' },
  // eval
  eval_title: { en: 'Performance and evaluation', ar: 'الأداء والتقييم' },
  eval_sub: { en: 'Measured on SYNTHETIC data. Not real banking accuracy; real performance needs real bank data.', ar: 'مقاسة على بيانات اصطناعية، وليست دقة مصرفية حقيقية. الأداء الحقيقي يحتاج بيانات بنكية حقيقية.' },
  loading: { en: 'Loading', ar: 'جارٍ التحميل' }, error: { en: 'Could not reach the WASHEEJ engine. Start it with: uvicorn washeej.api.server:app --port 8600', ar: 'تعذّر الوصول إلى محرك وشيج.' },
} as const

export type Key = keyof typeof T
const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }>({ lang: 'en', setLang: () => {}, t: (k) => T[k].en })

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => {
    try { return (localStorage.getItem('wj.lang') as Lang) || 'en' } catch { return 'en' }
  })
  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
    try { localStorage.setItem('wj.lang', lang) } catch { /* private mode */ }
  }, [lang])
  return <Ctx.Provider value={{ lang, setLang, t: (k) => (T[k] ? T[k][lang] : String(k)) }}>{children}</Ctx.Provider>
}
export const useT = () => useContext(Ctx)

export const SECTOR: Record<string, [string, string]> = {
  retail: ['Retail', 'تجزئة'], construction: ['Construction', 'مقاولات'], manufacturing: ['Manufacturing', 'صناعة'], logistics: ['Logistics', 'لوجستيات'],
  food_restaurants: ['Food & restaurants', 'أغذية ومطاعم'], technology: ['Technology', 'تقنية'], healthcare: ['Healthcare', 'صحة'],
  real_estate: ['Real estate', 'عقار'], wholesale: ['Wholesale', 'تجارة جملة'],
}
export const EXPL: Record<string, [string, string]> = {
  seasonal: ['Normal seasonality', 'موسمية طبيعية'], business_contraction: ['Business contraction', 'انكماش النشاط'],
  financial_distress: ['Financial distress', 'ضائقة مالية'], channel_migration: ['Channel migration within the bank', 'انتقال بين القنوات داخل البنك'],
  temporary_disruption: ['Temporary disruption', 'اضطراب مؤقت'], operational_problem: ['Operational / service problems', 'مشكلات تشغيلية أو خدمية'],
  migration_to_other_provider: ['Activity moving to another provider', 'انتقال النشاط إلى مزود آخر'], incomplete_data: ['Incomplete data', 'بيانات ناقصة'],
  insufficient_evidence: ['Insufficient evidence', 'أدلة غير كافية'],
}

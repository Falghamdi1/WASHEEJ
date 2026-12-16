// Plain-language layer: every technical engine term the UI shows passes through here.
// The engine's own wording stays available under "Technical details".
import { refusalText } from './refusals'

type L = 'en' | 'ar'
type Pair = [string, string]
const pick = (p: Pair | undefined, lang: L, fallback: string) => (p ? p[lang === 'ar' ? 1 : 0] : fallback)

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

export const LEVEL_HELP: Record<string, Pair> = {
  high_priority: ['Several independent signs that business is moving away. Review this week.', 'عدة مؤشرات مستقلة على انتقال النشاط. راجعها هذا الأسبوع.'],
  early_warning: ['Clear signs of a possible move away. Review soon.', 'مؤشرات واضحة على احتمال انتقال النشاط. راجعها قريباً.'],
  monitor: ['One sign so far. Keep watching; no call needed yet.', 'مؤشر واحد حتى الآن. استمر بالمتابعة دون اتصال حالياً.'],
  inconclusive: ['Not enough evidence either way. Checked again next month.', 'الأدلة غير كافية. يُعاد الفحص الشهر القادم.'],
  contextual_change: ['A normal reason explains the change (season, channel shift). No action.', 'سبب طبيعي يفسر التغيّر (موسم، تغيّر قناة). لا إجراء.'],
}

const MEASURE: Record<string, Pair> = {
  inflow_amount: ['Money coming in', 'الأموال الواردة'], payroll_amount: ['Payroll paid through the bank', 'الرواتب عبر البنك'],
  card_sales: ['Card sales', 'مبيعات البطاقات'], pos_volume: ['In-store card sales', 'مبيعات نقاط البيع'], ecom_volume: ['Online sales', 'المبيعات الإلكترونية'],
  avg_balance: ['Average balance', 'متوسط الرصيد'], digital_logins: ['Online banking logins', 'الدخول للخدمات الرقمية'], operating_out: ['Payments to suppliers', 'المدفوعات للموردين'],
  own_transfer_out_other_banks: ['Own transfers to other banks', 'تحويلات لحسابات العميل في بنوك أخرى'],
  eom_balance: ['Month-end balance', 'رصيد نهاية الشهر'], inflow_count: ['Incoming payments (count)', 'عدد المدفوعات الواردة'],
  outflow_count: ['Outgoing payments (count)', 'عدد المدفوعات الصادرة'], outflow_amount: ['Money going out', 'الأموال الصادرة'],
  payroll_employees: ['Employees paid through the bank', 'الموظفون في الرواتب عبر البنك'], active_pos_terminals: ['Active card terminals', 'أجهزة نقاط البيع النشطة'],
  loan_outstanding: ['Financing outstanding', 'رصيد التمويل القائم'], utilization: ['Credit limit used (share)', 'نسبة استخدام الحد الائتماني'],
  dpd_days: ['Days past due', 'أيام التأخر في السداد'], active_products: ['Active products', 'المنتجات النشطة'],
  active_users: ['Active portal users', 'مستخدمو البوابة النشطون'], failed_txn_count: ['Failed transactions', 'العمليات الفاشلة'],
  bank_revenue: ['Revenue to the bank', 'إيراد البنك'],
}
export const measure = (m: string, lang: L) => pick(MEASURE[m], lang, m.replace(/_/g, ' '))

const TRIGGER: Record<string, Pair> = {
  'product_dormancy:PAYROLL': ['Payroll stopped running through the bank', 'توقف صرف الرواتب عبر البنك'],
  'product_dormancy:POS': ['Card terminals went silent', 'توقفت أجهزة نقاط البيع'],
  'product_dormancy:WCF': ['Loan repaid early in full', 'سُدد التمويل مبكراً بالكامل'],
  'transfer_surge:OWN_ACCOUNTS': ['Money moving to own accounts at other banks', 'تحويلات متزايدة لحسابات العميل في بنوك أخرى'],
  'interaction_signal:EXIT_OR_OFFER': ['Customer mentioned leaving or another bank\'s offer', 'ذكر العميل الانتقال أو عرضاً من بنك آخر'],
  'interaction_signal:SERVICE_COMPLAINTS': ['Repeated service complaints', 'شكاوى خدمة متكررة'],
  'service_signal:FAILED_TXN': ['Failed transactions rising', 'ارتفاع العمليات الفاشلة'],
}
export const trigger = (t: string, lang: L) => TRIGGER[t] ? pick(TRIGGER[t], lang, t) : `${measure(t, lang)} ${lang === 'ar' ? 'انخفض' : 'dropped'}`

export const EXPL_HELP: Record<string, Pair> = {
  seasonal: ['The same dip happens every year or across the sector.', 'نفس الانخفاض يتكرر سنوياً أو في القطاع كله.'],
  business_contraction: ['The business itself is smaller: money in and out fall together.', 'النشاط نفسه انكمش: الوارد والصادر ينخفضان معاً.'],
  financial_distress: ['The company is under strain: late repayments, credit fully used.', 'الشركة تحت ضغط مالي: تأخر سداد واستخدام كامل للحد.'],
  channel_migration: ['Sales moved from in-store to online, still with this bank.', 'انتقلت المبيعات من المتجر إلى الإنترنت داخل البنك نفسه.'],
  temporary_disruption: ['A short dip that has already recovered.', 'انخفاض مؤقت وتعافى.'],
  operational_problem: ['Service problems: failed transactions, unresolved complaints.', 'مشكلات خدمة: عمليات فاشلة وشكاوى لم تُحل.'],
  migration_to_other_provider: ['The business is active but part of it now runs through another provider.', 'النشاط مستمر لكن جزءاً منه انتقل إلى مزود آخر.'],
  incomplete_data: ['Some months of data did not arrive, so the change may not be real.', 'لم تصل بيانات بعض الأشهر، فقد لا يكون التغيّر حقيقياً.'],
}
const STATUS: Record<string, Pair> = {
  supported: ['Strong', 'قوي'], possible: ['Possible', 'محتمل'], 'not supported': ['Unlikely', 'مستبعد'], insufficient: ['No evidence', 'لا أدلة'],
}
export const status = (s: string, lang: L) => pick(STATUS[s], lang, s)

const FAMILY: Record<string, Pair> = {
  money_in: ['money coming in', 'الأموال الواردة'], payroll: ['payroll', 'الرواتب'], cards: ['card sales', 'مبيعات البطاقات'],
  liquidity: ['balances and transfers', 'الأرصدة والتحويلات'], financing: ['financing', 'التمويل'], products: ['closed products', 'منتجات أُغلقت'],
  engagement: ['online banking use', 'استخدام الخدمات الرقمية'], service: ['service problems', 'مشكلات الخدمة'], interactions: ['customer messages', 'رسائل العميل'],
}
export const family = (f: string, lang: L) => pick(FAMILY[f], lang, f.replace(/_/g, ' '))

const ACTION_REASON: Record<string, Pair> = {
  evidence_convincing: ['The evidence is convincing', 'الأدلة مقنعة'], matches_rm_knowledge: ['Matches what I know about the customer', 'يتوافق مع معرفتي بالعميل'],
  action_adjusted: ['A different action fits better', 'إجراء آخر أنسب'], wording_adjusted: ['I adjusted the wording', 'عدّلت الصياغة'],
  known_seasonal_or_one_off: ['Known seasonal or one-off pattern', 'نمط موسمي أو عارض معروف'], customer_already_contacted: ['Already in contact with the customer', 'تم التواصل مع العميل'],
  evidence_wrong_or_stale: ['The evidence is wrong or out of date', 'الأدلة خاطئة أو قديمة'], business_reason_known: ['I know the business reason', 'أعرف السبب التجاري'],
  not_material: ['Not material', 'غير جوهري'], other: ['Other', 'أخرى'],
}
export const reason = (r: string, lang: L) => pick(ACTION_REASON[r], lang, r.replace(/_/g, ' '))

const OUTCOME: Record<string, Pair> = {
  recovered: ['Recovered', 'تعافى'], stabilised: ['Stabilised', 'استقر'], continued_decline: ['Kept declining', 'استمر التراجع'],
  insufficient_follow_up: ['Too early to tell', 'من المبكر الحكم'],
}
export const outcome = (o: string, lang: L) => pick(OUTCOME[o], lang, o.replace(/_/g, ' '))

const INTENT: Record<string, Pair> = {
  exit_signal: ['wants to leave or move business', 'يريد الانتقال أو نقل النشاط'], external_offer: ['mentions another offer', 'يذكر عرضاً آخر'],
  price_negotiation: ['asks about price or fees', 'يتفاوض على الرسوم'], service_failure: ['service failure', 'تعطل خدمة'], complaint: ['complaint', 'شكوى'],
  distress: ['business under pressure', 'ضغط على النشاط'], management_change: ['management change', 'تغيير إداري'], statement_request: ['asks for statements', 'طلب كشوف'],
  seasonal_explanation: ['says it is seasonal', 'يقول إنه موسمي'], expansion_positive: ['positive', 'إيجابي'], inquiry: ['routine question', 'استفسار عادي'],
}
export const intent = (i: string, lang: L) => pick(INTENT[i], lang, i.replace(/_/g, ' '))

const DECIDED: Record<string, Pair> = { approve: ['Approved', 'اعتُمدت'], edit: ['Step changed', 'غُيّرت الخطوة'], dismiss: ['Dismissed', 'رُفضت'] }
export const decided = (d: string, lang: L) => pick(DECIDED[d], lang, d)
export const stripIds = (s: string) => s.replace(/\s*\((?:EV-\d+(?:,\s*)?)+\)/g, '')

// Data values and codes shown as labels (customer profile, interactions, products, technical details). The Arabic matches
// the dataset's own *_ar columns where they exist. Unknown codes fall back to the code with underscores as spaces.
const VALUE: Record<string, Pair> = {
  micro: ['Micro', 'متناهية الصغر'], small: ['Small', 'صغيرة'], medium: ['Medium', 'متوسطة'], large: ['Large', 'كبيرة'],
  lt_3m: ['Under SAR 3M', 'أقل من 3 ملايين ريال'], '3m_40m': ['SAR 3M to 40M', 'من 3 إلى 40 مليون ريال'],
  '40m_200m': ['SAR 40M to 200M', 'من 40 إلى 200 مليون ريال'], gt_200m: ['Over SAR 200M', 'أكثر من 200 مليون ريال'],
  dedicated_rm: ['Dedicated RM', 'مدير علاقة مخصص'], digital_self_service: ['Digital self-service', 'خدمة رقمية ذاتية'],
  ASSET_FIN: ['Asset / project finance', 'تمويل الأصول والمشاريع'], BULK_PAY: ['Bulk payments', 'المدفوعات الجماعية'], CARD: ['Corporate card', 'بطاقة الشركات'],
  CASA: ['Current account', 'الحساب الجاري'], ECOM: ['E-commerce gateway', 'بوابة الدفع الإلكتروني'], LC: ['Letter of credit', 'الاعتماد المستندي'],
  LG: ['Letter of guarantee', 'خطاب الضمان'], PAYROLL: ['Payroll (WPS)', 'الرواتب (مدد/WPS)'], POS: ['Point of sale', 'نقاط البيع'],
  TERM_DEPOSIT: ['Term deposit', 'الوديعة لأجل'], WCF: ['Working-capital finance', 'تمويل رأس المال العامل'], XFER: ['Transfers', 'التحويلات'],
  app: ['App', 'التطبيق'], business_portal: ['Business portal', 'بوابة الأعمال'], call_center: ['Call centre', 'مركز الاتصال'],
  external_source: ['External source', 'مصدر خارجي'], mail: ['Mail', 'البريد'], rm_meeting: ['RM meeting', 'اجتماع مدير العلاقة'],
  clearance_letter_request: ['Clearance letter request', 'طلب خطاب مخالصة'], competitor_offer_mentioned: ['Competitor offer mentioned', 'ذكر عرض منافس'],
  complaint: ['Complaint', 'شكوى'], contract_award: ['Contract award', 'ترسية عقد'], credit_inquiry_other_bank: ['Credit inquiry from another bank', 'استعلام ائتماني من بنك آخر'],
  inquiry: ['Inquiry', 'استفسار'], long_statement_request: ['Long statement request', 'طلب كشف حساب طويل'], management_change: ['Management change', 'تغيير إداري'],
  meeting: ['Meeting', 'اجتماع'], price_negotiation: ['Price negotiation', 'تفاوض على الأسعار'], service_outage: ['Service outage', 'تعطل خدمة'],
  signatory_change: ['Signatory change', 'تغيير المفوضين'], user_removed: ['User removed', 'إلغاء مستخدم'],
  open: ['Open', 'مفتوحة'], resolved: ['Resolved', 'محلولة'], active: ['Active', 'نشط'], closed: ['Closed', 'مغلق'],
  positive: ['Positive', 'إيجابي'], negative: ['Negative', 'سلبي'], neutral: ['Neutral', 'محايد'],
  seasonal: ['Seasonal', 'موسمي'], contraction: ['Business contraction', 'انكماش النشاط'], deterioration: ['Relationship deterioration', 'تراجع العلاقة'],
  inconclusive: ['Inconclusive', 'غير محسوم'], none: ['None', 'لا يوجد'],
  high: ['High', 'عالية'], low: ['Low', 'منخفضة'], 'n/a': ['n/a', 'غير متاحة'], alert: ['Alert tier (two checks)', 'مستوى التنبيه (فحصان)'],
  watch: ['Watch tier (one check)', 'مستوى المراقبة (فحص واحد)'],
  single_product: ['Single product', 'منتج واحد'], multi_product: ['Several products', 'عدة منتجات'], relationship_wide: ['Relationship-wide', 'على مستوى العلاقة'],
  persistent: ['Persistent', 'مستمر'], temporary: ['Temporary', 'مؤقت'], template: ['Fixed template', 'القالب الثابت'], local: ['Local model', 'النموذج المحلي'],
  eid_al_adha_hajj: ['Eid al-Adha and Hajj', 'عيد الأضحى والحج'], eid_al_fitr: ['Eid al-Fitr', 'عيد الفطر'], ramadan: ['Ramadan', 'رمضان'],
  missing: ['Not received', 'لم تصل'], received: ['Received', 'وصلت'],
  payroll_migration: ['Payroll migration', 'انتقال الرواتب'], liquidity_leakage: ['Liquidity leakage', 'تسرب السيولة'],
  collections_diversion: ['Collections diversion', 'تحويل التحصيلات'], refinancing_elsewhere: ['Refinancing elsewhere', 'إعادة التمويل لدى جهة أخرى'],
  service_dissatisfaction: ['Service dissatisfaction', 'عدم الرضا عن الخدمة'], price_sensitivity: ['Price sensitivity', 'الحساسية للأسعار'],
  silent_withdrawal: ['Silent withdrawal', 'انسحاب صامت'], normal_seasonality: ['Normal seasonality', 'موسمية طبيعية'], stable: ['Stable', 'مستقر'],
  channel_shift_pos_to_ecom: ['Channel shift: POS to e-commerce', 'انتقال من نقاط البيع إلى التجارة الإلكترونية'], data_feed_gap: ['Data feed gap', 'فجوة في تغذية البيانات'],
  warning_then_recovery: ['Warning, then recovery', 'إنذار ثم تعافٍ'],
  team_v1: ['Approved team dataset, v1', 'بيانات الفريق المعتمدة، الإصدار 1'], team_gen_dev: ['Generated data: development', 'بيانات مولّدة: التطوير'],
  team_gen_holdout: ['Generated data: hold-out', 'بيانات مولّدة: اختبار مستقل'], team_gen_holdout2: ['Generated data: hold-out 2', 'بيانات مولّدة: اختبار مستقل 2'],
  high_priority: ['High-priority investigation', 'أولوية عالية'], early_warning: ['Early warning', 'إنذار مبكر'], monitor: ['Monitor', 'مراقبة'],
  contextual_change: ['Contextual change', 'تغيّر له سبب معتاد'], normal: ['Normal', 'طبيعي'],
  message: ['Customer message', 'رسالة من العميل'], product_opened: ['Product opened', 'فُتح منتج'], product_closed: ['Product closed', 'أُغلق منتج'],
  month_not_received: ['Month of data not received', 'لم تصل بيانات الشهر'],
}
const DETECTOR: Record<string, Pair> = {
  persistent_breach_monthly: ['Persistent monthly drop detector', 'كاشف الانخفاض المستمر الشهري'], interaction_signal: ['Interaction signal detector', 'كاشف إشارات التفاعل'],
  product_stop_monthly: ['Product stop detector', 'كاشف توقف المنتجات'], service_signal: ['Service signal detector', 'كاشف إشارات الخدمة'],
}
export const value = (s: string | null | undefined, lang: L): string => {
  if (s == null || s === '') return '-'
  if (VALUE[s]) return pick(VALUE[s], lang, s)
  if (EXPL[s]) return pick(EXPL[s], lang, s)
  if (SECTOR[s]) return pick(SECTOR[s], lang, s)
  const d = s.match(/^([a-z_]+)_v(\d+)(?:\[([a-z0-9_]+)\])?$/)
  if (d && DETECTOR[d[1]]) {
    const lv = (d[3] || '').match(/^level(\d+)(_sector)?$/)
    const extra = lv ? (lang === 'ar' ? `، المستوى المعتاد ${lv[1]} أشهر${lv[2] ? ' مع النظراء في القطاع' : ''}` : `, ${lv[1]}-month level${lv[2] ? ' with sector peers' : ''}`) : ''
    return `${pick(DETECTOR[d[1]], lang, s)} (${lang === 'ar' ? `الإصدار ${d[2]}` : `v${d[2]}`}${extra})`
  }
  if (MEASURE[s]) return measure(s, lang)
  if (s.includes(':')) return trigger(s, lang)
  return s.replace(/_/g, ' ')
}
export const values = (xs: string[] | null | undefined, lang: L) => (xs && xs.length ? xs.map((x) => value(x, lang)).join(lang === 'ar' ? '، ' : ', ') : '-')

// Errors from the API or the network, in the user's language (the raw text stays in the browser console).
export const errorText = (e: string | null | undefined, lang: L): string => {
  const s = e ?? ''
  if (s) console.warn('WASHEEJ:', s)
  const coded = refusalText(s, lang === 'ar')        // Stage 5 slice a: a coded refusal in the user's language
  if (coded) return coded
  if (/not-found|\b404\b/.test(s)) return lang === 'ar' ? 'غير موجود بعد في التاريخ المحاكى الحالي.' : 'Not available yet at the current simulated date.'
  if (/\b503\b/.test(s)) return lang === 'ar' ? 'الخدمة المحلية غير متاحة حالياً.' : 'The local service is not available right now.'
  if (/\b400\b/.test(s)) return lang === 'ar' ? 'تعذّر تنفيذ الطلب: تحقق من المدخلات.' : 'The request could not be completed: check the inputs.'
  return lang === 'ar' ? 'تعذّر الاتصال بمحرك وشيج. حاول مرة أخرى.' : 'Could not reach the WASHEEJ engine. Please try again.'
}

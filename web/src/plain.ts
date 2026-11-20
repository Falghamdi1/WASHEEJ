// Plain-language layer: every technical engine term the UI shows passes through here.
// The engine's own wording stays available under "Technical details".
type L = 'en' | 'ar'
type Pair = [string, string]
const pick = (p: Pair | undefined, lang: L, fallback: string) => (p ? p[lang === 'ar' ? 1 : 0] : fallback)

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

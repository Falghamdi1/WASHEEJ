import { useState } from 'react'
import { useT } from '../i18n'
import { Empty, Sheet, SkelRows, useData } from '../ui'

type P3 = Record<string, unknown> & {
  customers: number; cases: number; warning_by_onset: number; warning_by_onset_3m: number; rm_case_by_onset: number; median_days_before_onset_month_end: number | null
  median_days_first_change_to_warning: number | null; non_decline_with_rm_case: number; non_decline_with_warning: number; customer_precision_warning: number
  suppressed_cases: number; decline_customers_with_suppression_near_onset: number; inconclusive_cases: number; gate_pass: number; explanation_check_pass: number
  distress_S09: { contraction_warning: number; deterioration_warning: number }
  by_scenario: Record<string, { n: number; warn_by_onset: number; any_rm: number; any_warn: number; suppressed: number }>
  explanation_accuracy: Record<string, { cases: number; expected: string; share_matching: number; most_common: string }>
  timing: Record<string, number>
  stage2_for_comparison?: Record<string, number | null>
}
type S2 = Record<string, unknown> & { early_recall_by_onset: number; recall_by_onset_plus_3m: number; early_flag_by_onset?: number; false_alarm_alert_tier: number; false_alarm_deterioration_or_contraction: number
  detection_only_baselines: Record<string, { recall_by_onset: number; recall_by_onset_3m: number; false_alarm_customers: number }> }
type EvalData = { label: string; results: Record<string, { phase3?: P3; stage2?: S2 }>; arabic: Record<string, unknown> | null; design: Record<string, string[]> }
type Pair = [string, string]

const pct = (v: unknown) => (typeof v === 'number' ? `${Math.round(v * 100)}%` : '-')
const ROLE: Record<string, Pair> = {
  team_v1: ['development (approved workbook)', 'تطوير (ملف العمل المعتمد)'], team_gen_dev: ['development (generated)', 'تطوير (بيانات مولّدة)'],
  team_gen_holdout: ['Stage 2 hold-out', 'اختبار مستقل للمرحلة 2'], team_gen_holdout2: ['Phase 3 hold-out · scored once', 'اختبار مستقل للمرحلة 3 · قُيّم مرة واحدة'],
}
const TIMING: Record<string, Pair> = {
  detect_seconds: ['Detection (seconds)', 'الكشف (ثانية)'], investigate_assess_median_ms: ['Investigation and level, median per case (ms)', 'التحقيق وتحديد المستوى، الوسيط لكل حالة (ملّي ثانية)'],
  engine_days: ['Simulated days', 'الأيام المحاكاة'], engine_total_seconds: ['Engine total (seconds)', 'إجمالي المحرك (ثانية)'],
  engine_day_p50_ms: ['One day, median (ms)', 'اليوم الواحد، الوسيط (ملّي ثانية)'], engine_snapshot_day_p95_ms: ['Day with monthly figures, 95th percentile (ms)', 'يوم وصول الأرقام الشهرية، المئين 95 (ملّي ثانية)'],
  engine_max_ms: ['Slowest day (ms)', 'أبطأ يوم (ملّي ثانية)'],
}
const BASELINE: Record<string, Pair> = {
  'lag12 (same months last year)': ['Same months last year (lag 12)', 'الأشهر نفسها من العام الماضي (تأخير 12)'],
  'level6 (own recent level, no calendar)': ['Own recent level, no calendar (6 months)', 'المستوى الأخير للعميل دون تقويم (6 أشهر)'],
  'level6_sector (+ sector peers, WASHEEJ primary)': ['Own level + sector peers (WASHEEJ primary)', 'مستوى العميل مع نظراء القطاع (أساس وشيج)'],
}
const ARABIC_METRIC: Record<string, Pair> = {
  rules_intent_accuracy: ['Rules: intent accuracy', 'القواعد: دقة النية'], rules_sentiment_accuracy: ['Rules: sentiment accuracy', 'القواعد: دقة الانطباع'],
  llm_intent_accuracy: ['Local model: intent accuracy', 'النموذج المحلي: دقة النية'], llm_sentiment_accuracy: ['Local model: sentiment accuracy', 'النموذج المحلي: دقة الانطباع'],
  llm_other_bank_accuracy: ['Local model: other-bank mention accuracy', 'النموذج المحلي: دقة رصد ذكر بنك آخر'], llm_median_seconds: ['Local model: median seconds per note', 'النموذج المحلي: الوسيط بالثواني لكل ملاحظة'],
}

export default function Evaluation() {
  const { t, lang, v } = useT()
  const ar = lang === 'ar'
  const L = (p: Pair) => p[ar ? 1 : 0]
  const { data, loading } = useData<EvalData>('/api/evaluation', [], true)
  const names = Object.keys(data?.results || {})
  const [ds, setDs] = useState('team_gen_holdout2')
  const cur = data?.results[ds]?.phase3
  const s2 = data?.results[ds]?.stage2
  if (loading || !data) return <div className="page"><SkelRows n={12} /></div>
  const rows: [Pair, (r: P3) => string, Pair][] = [
    [['Warning (early warning or high priority) by onset', 'إنذار (مبكر أو عالي الأولوية) بحلول بدء السيناريو'], (r) => pct(r.warning_by_onset), ['decline companies S01 to S08', 'شركات التراجع من S01 إلى S08']],
    [['Warning by onset + 3 months', 'إنذار خلال 3 أشهر بعد البدء'], (r) => pct(r.warning_by_onset_3m), ['', '']],
    [['Any RM case (incl. monitor) by onset', 'أي حالة لمدير العلاقة (تشمل المراقبة) بحلول البدء'], (r) => pct(r.rm_case_by_onset), ['', '']],
    [['Median days before end of onset month', 'الوسيط بالأيام قبل نهاية شهر البدء'], (r) => (r.median_days_before_onset_month_end ?? '-') + '', ['when warned by onset', 'عند الإنذار بحلول البدء']],
    [['Median days from first visible change to warning', 'الوسيط بالأيام من أول تغيّر ظاهر إلى الإنذار'], (r) => (r.median_days_first_change_to_warning ?? '-') + '', ['positive = after the change', 'الموجب = بعد التغيّر']],
    [['Non-decline companies with a warning', 'شركات بلا تراجع صدر لها إنذار'], (r) => pct(r.non_decline_with_warning), ['false-warning rate (S10 to S13)', 'معدل الإنذار الخاطئ (من S10 إلى S13)']],
    [['Non-decline companies with any RM case', 'شركات بلا تراجع لها أي حالة لمدير العلاقة'], (r) => pct(r.non_decline_with_rm_case), ['incl. monitor', 'تشمل المراقبة']],
    [['Warning precision (customers)', 'دقة الإنذار (على مستوى العملاء)'], (r) => pct(r.customer_precision_warning), ['warned customers that were decline, distress or recovery cases', 'العملاء الذين صدر لهم إنذار وكانوا حالات تراجع أو ضائقة أو تعافٍ']],
    [['Distress (S09) → contraction warning', 'الضائقة (S09) ← إنذار انكماش'], (r) => pct(r.distress_S09?.contraction_warning), ['', '']],
    [['Distress (S09) → deterioration warning', 'الضائقة (S09) ← إنذار تراجع علاقة'], (r) => pct(r.distress_S09?.deterioration_warning), ['should be 0%', 'يجب أن يكون 0%']],
    [['Suppressed cases (logged)', 'حالات لم تُحَل للمراجعة (مسجلة)'], (r) => String(r.suppressed_cases), ['', '']],
    [['Decline customers with a suppression near onset', 'عملاء تراجع لم تُحَل حالتهم قرب البدء'], (r) => String(r.decline_customers_with_suppression_near_onset), ['wrong suppressions', 'استبعاد خاطئ']],
    [['Inconclusive cases', 'حالات غير محسومة'], (r) => String(r.inconclusive_cases), ['', '']],
    [['Evidence gate pass (template reports)', 'اجتياز بوابة الأدلة (تقارير القالب)'], (r) => pct(r.gate_pass), ['', '']],
    [['10-question explanation check pass', 'اجتياز فحص الأسئلة العشرة'], (r) => pct(r.explanation_check_pass), ['numbers traced to evidence', 'الأرقام مربوطة بالأدلة']],
  ]
  return (
    <div className="page">
      <div className="page-head"><div><h1>{t('eval_title')}</h1><div className="sub">{t('eval_sub')}</div></div>
        <div className="right"><div className="seg">{names.map((n) => <button key={n} className={ds === n ? 'on' : ''} onClick={() => setDs(n)}>{v(n)}</button>)}</div></div>
      </div>
      <div className="stack">
        <div className="note"><b>{v(ds)}</b>: {ROLE[ds] ? L(ROLE[ds]) : ''}. {ar
          ? 'اطّلعنا على مجموعات التطوير أثناء التصميم؛ أما مجموعات الاختبار المستقل فبذور وشركات مختلفة، وُلّدت بعد تثبيت التصميم. لا يوجد تدريب، لذا يكون الفصل حسب العميل والزمن (تقييم متدرج للأمام).'
          : 'Development sets were looked at while designing; hold-outs are different seeds and different companies, generated after the design was frozen. Nothing is trained, so the split is by customer and by time (walk-forward).'}</div>
        {!cur ? <Empty title={ar ? 'لا توجد نتيجة للمرحلة 3 لهذه البيانات بعد' : 'No Phase 3 result for this dataset yet'} /> : <>
          <div className="grid g-2-1">
            <Sheet title={ar ? 'طبقة القرار في المرحلة 3' : 'Phase 3 decision layer'} flush>
              <table className="t"><tbody>{rows.map(([k, f, n]) => <tr key={k[0]}><td>{L(k)}<div className="small muted">{L(n)}</div></td><td className="r num" style={{ fontWeight: 600, fontSize: 15 }}>{f(cur)}</td></tr>)}</tbody></table>
            </Sheet>
            <div className="stack">
              <Sheet title={ar ? 'المرحلة 2 على البيانات نفسها (النتيجة فقط)' : 'Stage 2 on the same data (verdict only)'} flush>
                {s2 ? <table className="t"><tbody>
                  <tr><td>{ar ? 'نتيجة تراجع العلاقة بحلول البدء' : 'Deterioration verdict by onset'}</td><td className="r num">{pct(s2.early_recall_by_onset)}</td></tr>
                  <tr><td>{ar ? 'خلال 3 أشهر بعد البدء' : 'Within onset + 3 months'}</td><td className="r num">{pct(s2.recall_by_onset_plus_3m)}</td></tr>
                  <tr><td>{ar ? 'شركات بلا تراجع لها حالة من مستوى التنبيه' : 'Non-decline with an alert-tier case'}</td><td className="r num">{pct(s2.false_alarm_alert_tier)}</td></tr>
                  <tr><td>{ar ? 'شركات بلا تراجع بنتيجة تراجع أو انكماش' : 'Non-decline with deterioration or contraction'}</td><td className="r num">{pct(s2.false_alarm_deterioration_or_contraction)}</td></tr>
                </tbody></table> : <Empty title="-" />}
              </Sheet>
              <Sheet title={ar ? 'زمن المعالجة' : 'Processing'} flush>
                <table className="t"><tbody>{Object.entries(cur.timing || {}).map(([k, x]) => <tr key={k}><td>{TIMING[k] ? L(TIMING[k]) : k.replace(/_/g, ' ')}</td><td className="r num">{x}</td></tr>)}</tbody></table>
              </Sheet>
            </div>
          </div>
          <div className="grid g-1-1">
            <Sheet title={ar ? 'حسب السيناريو' : 'By scenario'} flush>
              <table className="t"><thead><tr><th>{t('scenario')}</th><th className="r">{ar ? 'العدد' : 'n'}</th><th className="r">{ar ? 'إنذار بحلول البدء' : 'Warning by onset'}</th><th className="r">{ar ? 'أي حالة لمدير العلاقة' : 'Any RM case'}</th><th className="r">{ar ? 'أي إنذار' : 'Any warning'}</th><th className="r">{ar ? 'لم تُحَل للمراجعة' : 'Suppressed'}</th></tr></thead>
                <tbody>{Object.entries(cur.by_scenario).map(([k, x]) => <tr key={k}><td><span className="tag">{k}</span></td><td className="r num">{x.n}</td><td className="r num">{pct(x.warn_by_onset)}</td><td className="r num">{pct(x.any_rm)}</td><td className="r num">{pct(x.any_warn)}</td><td className="r num">{x.suppressed}</td></tr>)}</tbody></table>
            </Sheet>
            <div className="stack">
              <Sheet title={ar ? 'دقة التفسير (التفسير الرئيسي الأكثر تكراراً لكل سيناريو)' : 'Explanation accuracy (most common primary explanation per scenario)'} flush>
                <table className="t"><thead><tr><th>{t('scenario')}</th><th>{ar ? 'المتوقع' : 'Expected'}</th><th>{ar ? 'الأكثر تكراراً' : 'Most common'}</th><th className="r">{ar ? 'التطابق' : 'Match'}</th></tr></thead>
                  <tbody>{Object.entries(cur.explanation_accuracy).map(([k, x]) => <tr key={k}><td><span className="tag">{k}</span></td><td className="small">{x.expected.split('|').map((e) => v(e)).join(ar ? ' أو ' : ' or ')}</td><td className="small">{v(x.most_common)}</td><td className="r num">{pct(x.share_matching)}</td></tr>)}</tbody></table>
              </Sheet>
              {s2?.detection_only_baselines && <Sheet title={ar ? 'أسس المقارنة للكشف فقط (القاعدة 7 في CLAUDE.md)' : 'Detection-only baselines (CLAUDE.md rule 7)'} flush>
                <table className="t"><thead><tr><th>{ar ? 'الأساس' : 'Baseline'}</th><th className="r">{ar ? 'الرصد بحلول البدء' : 'Recall by onset'}</th><th className="r">{ar ? '+3 أشهر' : '+3 m'}</th><th className="r">{ar ? 'عملاء بإنذار خاطئ' : 'False-alarm customers'}</th></tr></thead>
                  <tbody>{Object.entries(s2.detection_only_baselines).map(([k, x]) => <tr key={k}><td className="small">{BASELINE[k] ? L(BASELINE[k]) : k}</td><td className="r num">{pct(x.recall_by_onset)}</td><td className="r num">{pct(x.recall_by_onset_3m)}</td><td className="r num">{pct(x.false_alarm_customers)}</td></tr>)}</tbody></table>
              </Sheet>}
            </div>
          </div>
        </>}
        {data.arabic && <Sheet title={ar ? 'فهم التفاعلات العربية (48 عبارة)' : 'Arabic interaction understanding (48 phrases)'} flush>
          <table className="t"><tbody>
            {Object.keys(ARABIC_METRIC).map((k) =>
              <tr key={k}><td>{L(ARABIC_METRIC[k])}</td><td className="r num">{String(data.arabic?.[k] ?? '-')}</td></tr>)}
          </tbody></table>
          <div className="note" style={{ padding: '8px 16px' }}>{ar
            ? 'درجات القواعد متفائلة: ثُبّتت القواعد على هذه المجموعة بعد تمريرة أولى عمياء (دقة النية 0.69). لم يُضبط النموذج المحلي (qwen3:8b). كتب فريق البناء التسميات، وليس مُعلّمين مستقلين.'
            : 'Rule scores are optimistic: the rules were fixed on this set after a blind first pass (intent 0.69). The local model (qwen3:8b) was not tuned. Labels were written by the build, not independent annotators.'}</div>
        </Sheet>}
        <div className="note">{ar
          ? 'بيانات اصطناعية — عملاء وهميون، وليست بيانات بنك STC. تصف هذه النتائج السلوك على بيانات اصطناعية وُلّدت بافتراضات كُتبت إلى جانب الكاشف؛ وهي تُظهر أن المنطق يعمل كما صُمّم، لا دقةً في العالم الحقيقي.'
          : `${data.label}. These results describe behaviour on synthetic data generated with assumptions written alongside the detector; they show the logic works as designed, not real-world accuracy.`}</div>
      </div>
    </div>
  )
}

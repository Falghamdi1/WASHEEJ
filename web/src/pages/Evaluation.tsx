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

const pct = (v: unknown) => (typeof v === 'number' ? `${Math.round(v * 100)}%` : '-')
const ROLE: Record<string, string> = { team_v1: 'development (approved workbook)', team_gen_dev: 'development (generated)', team_gen_holdout: 'Stage 2 holdout', team_gen_holdout2: 'Phase 3 holdout · scored once' }

export default function Evaluation() {
  const { t } = useT()
  const { data, loading } = useData<EvalData>('/api/evaluation', [], true)
  const names = Object.keys(data?.results || {})
  const [ds, setDs] = useState('team_gen_holdout2')
  const cur = data?.results[ds]?.phase3
  const s2 = data?.results[ds]?.stage2
  if (loading || !data) return <div className="page"><SkelRows n={12} /></div>
  const rows: [string, (r: P3) => string, string][] = [
    ['Warning (early warning or high priority) by onset', (r) => pct(r.warning_by_onset), 'decline companies S01 to S08'],
    ['Warning by onset + 3 months', (r) => pct(r.warning_by_onset_3m), ''],
    ['Any RM case (incl. monitor) by onset', (r) => pct(r.rm_case_by_onset), ''],
    ['Median days before end of onset month', (r) => (r.median_days_before_onset_month_end ?? '-') + '', 'when warned by onset'],
    ['Median days from first visible change to warning', (r) => (r.median_days_first_change_to_warning ?? '-') + '', 'positive = after the change'],
    ['Non-decline companies with a warning', (r) => pct(r.non_decline_with_warning), 'false-warning rate (S10 to S13)'],
    ['Non-decline companies with any RM case', (r) => pct(r.non_decline_with_rm_case), 'incl. monitor'],
    ['Warning precision (customers)', (r) => pct(r.customer_precision_warning), 'warned customers that were decline, distress or recovery cases'],
    ['Distress (S09) → contraction warning', (r) => pct(r.distress_S09?.contraction_warning), ''],
    ['Distress (S09) → deterioration warning', (r) => pct(r.distress_S09?.deterioration_warning), 'should be 0%'],
    ['Suppressed cases (logged)', (r) => String(r.suppressed_cases), ''],
    ['Decline customers with a suppression near onset', (r) => String(r.decline_customers_with_suppression_near_onset), 'wrong suppressions'],
    ['Inconclusive cases', (r) => String(r.inconclusive_cases), ''],
    ['Evidence gate pass (template reports)', (r) => pct(r.gate_pass), ''],
    ['10-question explanation check pass', (r) => pct(r.explanation_check_pass), 'numbers traced to evidence'],
  ]
  return (
    <div className="page">
      <div className="page-head"><div><h1>{t('eval_title')}</h1><div className="sub">{t('eval_sub')}</div></div>
        <div className="right"><div className="seg">{names.map((n) => <button key={n} className={ds === n ? 'on' : ''} onClick={() => setDs(n)}>{n}</button>)}</div></div>
      </div>
      <div className="stack">
        <div className="note"><b>{ds}</b>: {ROLE[ds] || ''}. Development sets were looked at while designing; holdouts are different seeds and different companies, generated after the design was frozen. Nothing is trained, so the split is by customer and by time (walk-forward).</div>
        {!cur ? <Empty title="No Phase 3 result for this dataset yet" /> : <>
          <div className="grid g-2-1">
            <Sheet title="Phase 3 decision layer" flush>
              <table className="t"><tbody>{rows.map(([k, f, n]) => <tr key={k}><td>{k}<div className="small muted">{n}</div></td><td className="r num" style={{ fontWeight: 600, fontSize: 15 }}>{f(cur)}</td></tr>)}</tbody></table>
            </Sheet>
            <div className="stack">
              <Sheet title="Stage 2 on the same data (verdict only)" flush>
                {s2 ? <table className="t"><tbody>
                  <tr><td>Deterioration verdict by onset</td><td className="r num">{pct(s2.early_recall_by_onset)}</td></tr>
                  <tr><td>Within 3 months + 3 months</td><td className="r num">{pct(s2.recall_by_onset_plus_3m)}</td></tr>
                  <tr><td>Non-decline with an alert-tier case</td><td className="r num">{pct(s2.false_alarm_alert_tier)}</td></tr>
                  <tr><td>Non-decline with deterioration or contraction</td><td className="r num">{pct(s2.false_alarm_deterioration_or_contraction)}</td></tr>
                </tbody></table> : <Empty title="-" />}
              </Sheet>
              <Sheet title="Processing" flush>
                <table className="t"><tbody>{Object.entries(cur.timing || {}).map(([k, v]) => <tr key={k}><td>{k.replace(/_/g, ' ')}</td><td className="r num">{v}</td></tr>)}</tbody></table>
              </Sheet>
            </div>
          </div>
          <div className="grid g-1-1">
            <Sheet title="By scenario" flush>
              <table className="t"><thead><tr><th>Scenario</th><th className="r">n</th><th className="r">Warning by onset</th><th className="r">Any RM case</th><th className="r">Any warning</th><th className="r">Suppressed</th></tr></thead>
                <tbody>{Object.entries(cur.by_scenario).map(([k, v]) => <tr key={k}><td><span className="tag">{k}</span></td><td className="r num">{v.n}</td><td className="r num">{pct(v.warn_by_onset)}</td><td className="r num">{pct(v.any_rm)}</td><td className="r num">{pct(v.any_warn)}</td><td className="r num">{v.suppressed}</td></tr>)}</tbody></table>
            </Sheet>
            <div className="stack">
              <Sheet title="Explanation accuracy (most common primary explanation per scenario)" flush>
                <table className="t"><thead><tr><th>Scenario</th><th>Expected</th><th>Most common</th><th className="r">Match</th></tr></thead>
                  <tbody>{Object.entries(cur.explanation_accuracy).map(([k, v]) => <tr key={k}><td><span className="tag">{k}</span></td><td className="small">{v.expected.replace(/_/g, ' ')}</td><td className="small">{v.most_common.replace(/_/g, ' ')}</td><td className="r num">{pct(v.share_matching)}</td></tr>)}</tbody></table>
              </Sheet>
              {s2?.detection_only_baselines && <Sheet title="Detection-only baselines (CLAUDE.md rule 7)" flush>
                <table className="t"><thead><tr><th>Baseline</th><th className="r">Recall by onset</th><th className="r">+3 m</th><th className="r">False-alarm customers</th></tr></thead>
                  <tbody>{Object.entries(s2.detection_only_baselines).map(([k, v]) => <tr key={k}><td className="small">{k}</td><td className="r num">{pct(v.recall_by_onset)}</td><td className="r num">{pct(v.recall_by_onset_3m)}</td><td className="r num">{pct(v.false_alarm_customers)}</td></tr>)}</tbody></table>
              </Sheet>}
            </div>
          </div>
        </>}
        {data.arabic && <Sheet title="Arabic interaction understanding (48 phrases)" flush>
          <table className="t"><tbody>
            {['rules_intent_accuracy', 'rules_sentiment_accuracy', 'llm_intent_accuracy', 'llm_sentiment_accuracy', 'llm_other_bank_accuracy', 'llm_median_seconds'].map((k) =>
              <tr key={k}><td>{k.replace(/_/g, ' ')}</td><td className="r num">{String(data.arabic?.[k] ?? '-')}</td></tr>)}
          </tbody></table>
          <div className="note" style={{ padding: '8px 16px' }}>Rule scores are optimistic: the rules were fixed on this set after a blind first pass (intent 0.69). The local model (qwen3:8b) was not tuned. Labels were written by the build, not independent annotators.</div>
        </Sheet>}
        <div className="note">{data.label}. These results describe behaviour on synthetic data generated with assumptions written alongside the detector; they show the logic works as designed, not real-world accuracy.</div>
      </div>
    </div>
  )
}

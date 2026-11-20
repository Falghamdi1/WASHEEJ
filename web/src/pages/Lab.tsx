import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { RadioTower } from 'lucide-react'
import { fmtMonth, get } from '../api'
import { useT } from '../i18n'
import { useSim } from '../sim'
import { Concern, Empty, Expl, Sheet, SkelRows, useData } from '../ui'

type LabRow = { customer_id: string; scenario: string; scenario_name: string; expected: string; onset: string | null; first_warning: string | null; days_before_onset: number | null; met_expectation: boolean
  cases: { case_id: string; month: string; concern: string; verdict: string; primary: string; status: string }[] }
type LabData = { dataset: string; note: string; scenarios: string[]; summary: { scenario: string; scenario_name: string; expected: string; customers: number; met: number }[]; customers: LabRow[] }

export default function Lab() {
  const { t, lang, tx, v } = useT()
  const ar = lang === 'ar'
  const { control } = useSim()
  const nav = useNavigate()
  const [datasets, setDatasets] = useState<string[]>([])
  const [ds, setDs] = useState('team_gen_dev')
  const [sc, setSc] = useState('')
  useEffect(() => { get<{ datasets: string[] }>('/api/meta').then((m) => setDatasets(m.datasets)).catch(() => {}) }, [])
  const { data, loading } = useData<LabData>(`/api/lab?dataset=${ds}${sc ? `&scenario=${sc}` : ''}`, [ds, sc], true)
  return (
    <div className="page">
      <div className="page-head">
        <div><h1>{t('lab_title')}</h1><div className="sub">{t('lab_sub')}</div></div>
        <div className="right">
          <label className="f">{t('dataset')}<select value={ds} onChange={(e) => { setDs(e.target.value); setSc('') }}>{datasets.map((d) => <option key={d} value={d}>{v(d)}</option>)}</select></label>
          <button className="btn" onClick={async () => { await control({ action: 'load', dataset: ds }); nav('/live') }}><RadioTower size={15} />{t('watch_live')}</button>
        </div>
      </div>
      {loading ? <Sheet><div className="muted small">{t('running_lab')}</div><SkelRows n={8} /></Sheet> : !data ? null : (
        <div className="stack">
          <section className="sheet"><div className="bd row" style={{ gap: 6 }}>
            <button className={`chip${!sc ? ' on' : ''}`} onClick={() => setSc('')}>{t('filter_all')}</button>
            {data.scenarios.map((s) => <button key={s} className={`chip${sc === s ? ' on' : ''}`} onClick={() => setSc(s)}>{s}</button>)}
          </div></section>
          <Sheet title={t('expected_behaviour')} flush>
            <table className="t"><thead><tr><th>{t('scenario')}</th><th></th><th>{t('expected_behaviour')}</th><th className="r">{t('customers')}</th><th className="r">{t('met')}</th></tr></thead>
              <tbody>{data.summary.map((s) => (
                <tr key={s.scenario} className="click" onClick={() => setSc(s.scenario)}><td><span className="tag">{s.scenario}</span></td><td>{v(s.scenario_name)}</td>
                  <td className="small">{tx(s.expected)}</td><td className="r num">{s.customers}</td>
                  <td className="r num" style={{ fontWeight: 600, color: s.met >= 0.8 ? 'var(--ok)' : s.met >= 0.5 ? 'var(--warn)' : 'var(--c-early)' }}>{Math.round(s.met * 100)}%</td></tr>))}</tbody></table>
          </Sheet>
          <Sheet title={`${t('customers')} · ${data.customers.length}`} flush>
            <div className="tablewrap">
              <table className="t"><thead><tr><th>{t('col_customer')}</th><th>{t('scenario')}</th><th>{ar ? 'بدء السيناريو' : 'Onset'}</th>
                <th>{ar ? 'مسار الحالات (شهر البيانات ← المستوى)' : 'Path of cases (data month → concern)'}</th><th>{ar ? 'أول إنذار' : 'First warning'}</th><th className="r">{t('met')}</th></tr></thead>
                <tbody>{data.customers.map((r) => (
                  <tr key={r.customer_id}><td><Link to={`/customers/${r.customer_id}`} className="num">{r.customer_id}</Link></td><td><span className="tag">{r.scenario}</span></td>
                    <td className="num">{r.onset ? fmtMonth(r.onset, lang) : '-'}</td>
                    <td><div className="row" style={{ gap: 4 }}>{r.cases.length ? r.cases.map((c) => (
                      <Link key={c.case_id} to={`/cases/${c.case_id}`} title={`${c.case_id} · ${v(c.verdict)} · ${v(c.primary)}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <span className="small num muted">{fmtMonth(c.month, lang)}</span><Concern c={c.concern} /></Link>)) : <span className="muted small">{ar ? 'لا حالة' : 'no case'}</span>}</div>
                      {r.cases.length > 0 && <div className="small muted" style={{ marginTop: 3 }}>{ar ? 'التفسير الرئيسي' : 'primary'}: <Expl e={r.cases[r.cases.length - 1].primary} /></div>}</td>
                    <td className="num">{r.first_warning ? `${fmtMonth(r.first_warning, lang)}${r.days_before_onset != null ? (ar ? ` (قبل نهاية شهر البدء بـ${r.days_before_onset} يوماً)` : ` (${r.days_before_onset} d before onset end)`) : ''}` : '-'}</td>
                    <td className="r">{r.met_expectation ? <span className="pill contextual_change">{ar ? 'نعم' : 'yes'}</span> : <span className="pill monitor">{ar ? 'لا' : 'no'}</span>}</td></tr>))}</tbody></table>
              {!data.customers.length && <Empty title="-" />}
            </div>
          </Sheet>
          <div className="note">{tx(data.note)}</div>
        </div>)}
    </div>
  )
}

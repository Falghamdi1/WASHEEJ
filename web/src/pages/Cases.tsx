import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search } from 'lucide-react'
import { fmtMonth, fmtSAR, type CaseRow } from '../api'
import { SECTOR, useT, type Key } from '../i18n'
import { Breadth, Concern, CONCERN_ORDER, Empty, Expl, Sheet, SkelRows, useData, Verdict } from '../ui'

type Filters = { concern: string[]; status: string; sector: string; rm: string; q: string }
const DEFAULT: Filters = { concern: ['high_priority', 'early_warning', 'monitor'], status: '', sector: '', rm: '', q: '' }

export default function Cases() {
  const { t, lang } = useT()
  const nav = useNavigate()
  const [f, setF] = useState<Filters>(() => { try { return { ...DEFAULT, ...JSON.parse(localStorage.getItem('wj.casefilters') || '{}') } } catch { return DEFAULT } })
  useEffect(() => { try { localStorage.setItem('wj.casefilters', JSON.stringify(f)) } catch { /* */ } }, [f])
  const { data, loading } = useData<{ today: string; cases: CaseRow[] }>('/api/cases')
  const all = data?.cases || []
  const rows = useMemo(() => all.filter((r) =>
    (!f.concern.length || f.concern.includes(r.concern)) && (!f.status || r.status === f.status) && (!f.sector || r.sector === f.sector) &&
    (!f.rm || r.rm_id === f.rm) && (!f.q || `${r.customer_id} ${r.case_id} ${r.company_name}`.toLowerCase().includes(f.q.toLowerCase()))), [all, f])
  const sectors = [...new Set(all.map((r) => r.sector))].sort()
  const rms = [...new Set(all.map((r) => r.rm_id))].sort()
  const funnel = [
    ['Candidates', all.length],
    [t('s_suppressed'), all.filter((r) => r.status === 'suppressed').length],
    [t('s_listed'), all.filter((r) => r.status === 'listed').length],
    [t('monitor'), all.filter((r) => r.concern === 'monitor').length],
    [t('warnings'), all.filter((r) => r.concern === 'early_warning' || r.concern === 'high_priority').length],
    [t('recorded'), all.filter((r) => r.decision).length],
  ] as const
  const toggle = (c: string) => setF((x) => ({ ...x, concern: x.concern.includes(c) ? x.concern.filter((y) => y !== c) : [...x.concern, c] }))
  return (
    <div className="page">
      <div className="page-head">
        <div><h1>{t('cases_title')}</h1><div className="sub">{t('cases_sub')}</div></div>
      </div>
      <div className="stack">
        <div className="ledger">
          {funnel.map(([k, v]) => <div key={k}><div className="k">{k}</div><div className="v num">{v}</div></div>)}
        </div>
        <section className="sheet">
          <div className="bd row" style={{ gap: 8 }}>
            {CONCERN_ORDER.map((c) => <button key={c} className={`chip${f.concern.includes(c) ? ' on' : ''}`} onClick={() => toggle(c)} aria-pressed={f.concern.includes(c)}>{t(c as Key)}</button>)}
            <div className="sep" />
            <select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label={t('status')}>
              <option value="">{t('status')}: {t('any')}</option><option value="open">{t('s_open')}</option><option value="listed">{t('s_listed')}</option><option value="suppressed">{t('s_suppressed')}</option>
            </select>
            <select value={f.sector} onChange={(e) => setF({ ...f, sector: e.target.value })} aria-label={t('sector')}>
              <option value="">{t('sector')}: {t('any')}</option>{sectors.map((s) => <option key={s} value={s}>{(SECTOR[s] || [s, s])[lang === 'ar' ? 1 : 0]}</option>)}
            </select>
            <select value={f.rm} onChange={(e) => setF({ ...f, rm: e.target.value })} aria-label={t('rm')}>
              <option value="">{t('rm')}: {t('any')}</option>{rms.map((s) => <option key={s}>{s}</option>)}
            </select>
            <label className="row" style={{ gap: 6, marginInlineStart: 'auto' }}>
              <Search size={15} className="muted" />
              <input type="search" placeholder={t('search')} value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} style={{ width: 220 }} />
            </label>
          </div>
          <div className="tablewrap">
            {loading ? <SkelRows n={10} /> : rows.length === 0 ? <Empty title={t('no_cases')} /> :
              <table className="t">
                <thead><tr>
                  <th>{t('col_concern')}</th><th>{t('col_case')}</th><th>{t('col_customer')}</th><th>{t('col_verdict')}</th>
                  <th>{t('col_expl')}</th><th>{t('col_breadth')}</th><th>{t('col_month')}</th><th className="r">{t('col_priority')}</th><th>{t('col_status')}</th>
                </tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.case_id} className="click" onClick={() => nav(`/cases/${r.case_id}`)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(`/cases/${r.case_id}`)}>
                      <td><Concern c={r.concern} /></td>
                      <td><span className="tag">{r.case_id}</span></td>
                      <td><div className="ar" style={{ fontWeight: 600 }}>{r.company_name}</div><div className="small muted"><span className="num">{r.customer_id}</span> · {(SECTOR[r.sector] || [r.sector, r.sector])[lang === 'ar' ? 1 : 0]} · <span className="num">{r.rm_id}</span></div></td>
                      <td><Verdict v={r.verdict} /></td>
                      <td><Expl e={r.primary_explanation} /></td>
                      <td><Breadth n={r.breadth} /></td>
                      <td className="num">{fmtMonth(r.data_month, lang)}</td>
                      <td className="r num">{fmtSAR(r.priority_sar)}</td>
                      <td>{r.decision ? <span className="pill normal">{t(r.decision as Key)}</span> : <span className="small">{t(`s_${r.status}` as Key)}</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>}
          </div>
        </section>
        <Sheet title={undefined}><div className="note">Priority (SAR) is the shortfall in money in, or in the flagged measure, weighted by verdict, confidence and tier: a synthetic ordering figure, not revenue and not an ROI estimate.</div></Sheet>
      </div>
    </div>
  )
}

import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ChevronRight, Search } from 'lucide-react'
import { fmtMoney, fmtMonth, type CaseRow } from '../api'
import { SECTOR, useT } from '../i18n'
import { LEVEL_HELP, decided, trigger } from '../plain'
import { Breadth, Concern, CONCERN_ORDER, Empty, Expl, SkelRows, useData } from '../ui'

type View = 'review' | 'watching' | 'quiet' | 'all'
const VIEWS: Record<View, string[]> = {
  review: ['high_priority', 'early_warning'], watching: ['monitor'], quiet: ['inconclusive', 'contextual_change'],
  all: ['high_priority', 'early_warning', 'monitor', 'inconclusive', 'contextual_change'],
}

export default function Cases() {
  const { t, lang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const fromUrl = params.get('view') as View | null
  const [view, setViewState] = useState<View>(() => { if (fromUrl && fromUrl in VIEWS) return fromUrl; try { return (localStorage.getItem('wj.caseview') as View) || 'review' } catch { return 'review' } })
  const setView = (v: View) => { setViewState(v); setParams({ view: v }, { replace: true }) }
  const [sector, setSector] = useState('')
  const [q, setQ] = useState('')
  const [help, setHelp] = useState(false)
  useEffect(() => { try { localStorage.setItem('wj.caseview', view) } catch { /* */ } }, [view])
  const { data, loading } = useData<{ today: string; cases: CaseRow[] }>('/api/cases')
  const all = data?.cases || []
  const count = (v: View) => all.filter((r) => VIEWS[v].includes(r.concern)).length
  const rows = useMemo(() => all.filter((r) => VIEWS[view].includes(r.concern) && (!sector || r.sector === sector) &&
    (!q || `${r.customer_id} ${r.case_id} ${r.company_name}`.toLowerCase().includes(q.toLowerCase()))), [all, view, sector, q])
  const sectors = [...new Set(all.map((r) => r.sector))].sort()
  const label: Record<View, string> = ar
    ? { review: 'تحتاج مراجعة', watching: 'تحت المتابعة', quiet: 'لا تحتاج إجراء', all: 'الكل' }
    : { review: 'Needs review', watching: 'Watching', quiet: 'No action needed', all: 'All' }
  const empty: Record<View, string> = ar
    ? { review: 'لا حالات تحتاج مراجعة حتى الآن. شغّل المحاكاة لمعالجة المزيد من الأشهر.', watching: 'لا حالات تحت المتابعة.', quiet: 'لا حالات هنا.', all: 'لا حالات بعد.' }
    : { review: 'Nothing needs review yet. Run the simulation to process more months.', watching: 'No customers are being watched.', quiet: 'Nothing here.', all: 'No cases yet.' }
  return (
    <div className="page">
      <div className="page-head">
        <div><h1>{t('cases_title')}</h1><div className="sub">{t('cases_sub')}</div></div>
        <div className="right"><button className="btn ghost sm" onClick={() => setHelp((h) => !h)} aria-expanded={help}>{ar ? 'ماذا تعني المستويات؟' : 'What do the levels mean?'}</button></div>
      </div>
      {help && <section className="sheet" style={{ marginBottom: 16 }}><div className="bd levels">
        {CONCERN_ORDER.map((c) => <div key={c}><Concern c={c} /><div>{(LEVEL_HELP[c] || ['', ''])[ar ? 1 : 0]}</div></div>)}
      </div></section>}
      <section className="sheet">
        <div className="bd row" style={{ gap: 10 }}>
          <div className="seg tabs" role="tablist" aria-label={ar ? 'عرض الحالات' : 'Case view'}>
            {(['review', 'watching', 'quiet', 'all'] as View[]).map((v) => (
              <button key={v} role="tab" aria-selected={view === v} className={view === v ? 'on' : ''} onClick={() => setView(v)}>{label[v]} <span className="num muted">{count(v)}</span></button>))}
          </div>
          <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label={t('sector')}>
            <option value="">{ar ? 'كل القطاعات' : 'All sectors'}</option>{sectors.map((s) => <option key={s} value={s}>{(SECTOR[s] || [s, s])[ar ? 1 : 0]}</option>)}
          </select>
          <label className="row" style={{ gap: 6, marginInlineStart: 'auto' }}>
            <Search size={15} className="muted" aria-hidden />
            <input type="search" placeholder={t('search')} aria-label={t('search')} value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 220 }} />
          </label>
        </div>
        <div className="tablewrap">
          {loading ? <SkelRows n={10} /> : rows.length === 0 ? <Empty title={empty[view]} /> :
            <table className="t">
              <thead><tr><th>{t('col_concern')}</th><th>{t('col_customer')}</th><th>{t('col_expl')}</th><th>{ar ? 'الإشارات' : 'Signals'}</th><th className="r">{ar ? 'دون المتوقع' : 'Below expected'}</th><th>{t('col_month')}</th><th>{ar ? 'قرارك' : 'Your decision'}</th><th aria-hidden /></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.case_id} className="click" onClick={() => nav(`/cases/${r.case_id}`)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(`/cases/${r.case_id}`)}>
                    <td><Concern c={r.concern} /></td>
                    <td><div className="ar" style={{ fontWeight: 600, fontSize: 14 }}>{r.company_name}</div><div className="small muted">{(SECTOR[r.sector] || [r.sector, r.sector])[ar ? 1 : 0]} · <span className="num">{r.rm_id}</span></div></td>
                    <td><div>{trigger(r.trigger, lang)}</div><div className="small muted"><Expl e={r.primary_explanation} /></div></td>
                    <td><Breadth n={r.breadth} /></td>
                    <td className="r num">{r.shortfall_sar ? fmtMoney(r.shortfall_sar, lang) : '-'}</td>
                    <td className="num">{fmtMonth(r.data_month, lang)}</td>
                    <td>{r.decision ? <span className="pill normal">{decided(r.decision, lang)}</span> : r.status === 'open' ? <span className="small" style={{ color: 'var(--blue-ink)', fontWeight: 600 }}>{ar ? 'بانتظار قرارك' : 'Waiting for you'}</span> : <span className="small muted">{ar ? 'لا إجراء' : 'No action'}</span>}</td>
                    <td className="r"><ChevronRight size={16} className="muted flip" /></td>
                  </tr>
                ))}
              </tbody>
            </table>}
        </div>
      </section>
    </div>
  )
}

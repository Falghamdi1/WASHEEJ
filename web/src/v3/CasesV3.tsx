// Cases: what needs a person first, then what is being watched, then what is finished (approved last). Status, next step
// and owner come from the server. The classic Cases page (pages/Cases.tsx) is unchanged.
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ChevronRight, Search } from 'lucide-react'
import { fmtMoney, fmtMonth, get, type CaseRow } from '../api'
import { SECTOR, useT } from '../i18n'
import { LEVEL_HELP, trigger } from '../plain'
import { nextName, person, usePlatform, type Next } from '../platform'
import { Concern, CONCERN_ORDER, Empty, Expl, SkelRows, useData } from '../ui'

export type QueueRow = { case_id: string; status: string; next: Next | null }
type Group = 'attention' | 'watching' | 'quiet' | 'done'
const LEVEL_ORDER: Record<string, number> = { high_priority: 0, early_warning: 1, monitor: 2, inconclusive: 3, contextual_change: 4 }
const GROUPS: Record<Group, [string, string, string, string]> = {
  attention: ['Needs your attention', 'تحتاج انتباهك', 'Open signals waiting for a person.', 'مؤشرات مفتوحة تنتظر قراراً.'],
  watching: ['In progress or being watched', 'قيد التنفيذ أو المتابعة', 'Someone is working on it, or one weak sign so far.', 'يعمل عليها شخص، أو مؤشر ضعيف واحد حتى الآن.'],
  quiet: ['No action needed', 'لا تحتاج إجراء', 'A normal reason, or not enough evidence.', 'سبب معتاد، أو أدلة غير كافية.'],
  done: ['Decided', 'مبتوت فيها', 'Dismissed and approved cases.', 'الحالات المرفوضة والمعتمدة.'],
}

export type Status = { key: string; en: string; ar: string; group: Group; rank: number }
const S = (key: string, en: string, ar: string, group: Group, rank: number): Status => ({ key, en, ar, group, rank })

/** One plain label per case. Approved sorts after everything else. */
export function caseStatus(r: Pick<CaseRow, 'decision' | 'status' | 'concern'>, wf?: string): Status {
  if (r.decision === 'approve') return wf === 'action_open' ? S('approved', 'Approved · action open', 'معتمدة · الإجراء مفتوح', 'done', 9) : S('approved', 'Approved', 'معتمدة', 'done', 9)
  if (r.decision === 'dismiss') return S('dismissed', 'Dismissed', 'مرفوضة', 'done', 7)
  if (wf === 'closed') return S('closed', 'Closed', 'مغلقة', 'done', 8)
  if (wf === 'escalated') return S('escalated', 'Escalated to manager', 'صُعّدت للمدير', 'attention', 0)
  if (wf === 'with_supervisor') return S('supervisor', 'With supervisor', 'لدى المشرف', 'watching', 2)
  if (wf === 'action_open') return S('action', 'Action in progress', 'إجراء قيد التنفيذ', 'watching', 1)
  if (wf === 'monitoring') return S('monitoring', 'Being watched', 'تحت المتابعة', 'watching', 3)
  if (r.decision === 'edit') return S('changed', 'Step changed', 'غُيّرت الخطوة', 'watching', 1)
  if (r.status !== 'open' || r.concern === 'inconclusive' || r.concern === 'contextual_change') return S('none', 'No action needed', 'لا تحتاج إجراء', 'quiet', 5)
  if (r.concern === 'monitor') return S('watch', 'Watching', 'مراقبة', 'watching', 3)
  return S('decide', 'Needs a decision', 'بانتظار القرار', 'attention', 0)
}

const VIEWS: Record<string, Group[]> = { all: ['attention', 'watching', 'quiet', 'done'], review: ['attention'], watching: ['watching'], quiet: ['quiet'], done: ['done'] }

export default function CasesV3() {
  const { t, lang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const { me } = usePlatform()
  const [params, setParams] = useSearchParams()
  const view = VIEWS[params.get('view') || ''] ? params.get('view')! : 'all'
  const [sector, setSector] = useState('')
  const [q, setQ] = useState('')
  const [help, setHelp] = useState(false)
  const { data, loading } = useData<{ today: string; cases: CaseRow[] }>('/api/cases')
  const [queue, setQueue] = useState<Record<string, QueueRow>>({})
  useEffect(() => {
    if (me) get<{ cases: QueueRow[] }>('/api/ops/queue').then((d) => setQueue(Object.fromEntries(d.cases.map((c) => [c.case_id, c])))).catch(() => setQueue({}))
  }, [me, data])
  const all = useMemo(() => (data?.cases || []).map((r) => ({ r, st: caseStatus(r, queue[r.case_id]?.status), next: queue[r.case_id]?.next || null }))
    .sort((a, b) => a.st.rank - b.st.rank || Number(!!b.next?.mine) - Number(!!a.next?.mine) || (LEVEL_ORDER[a.r.concern] ?? 9) - (LEVEL_ORDER[b.r.concern] ?? 9) || b.r.data_month.localeCompare(a.r.data_month)), [data, queue])
  const rows = all.filter((x) => VIEWS[view].includes(x.st.group) && (!sector || x.r.sector === sector) &&
    (!q || `${x.r.customer_id} ${x.r.case_id} ${x.r.company_name}`.toLowerCase().includes(q.toLowerCase())))
  const count = (v: string) => all.filter((x) => VIEWS[v].includes(x.st.group)).length
  const sectors = [...new Set(all.map((x) => x.r.sector))].sort()
  const tabs: [string, string][] = [['all', ar ? 'الكل' : 'All'], ['review', ar ? 'تحتاج انتباهك' : 'Needs attention'], ['watching', ar ? 'قيد المتابعة' : 'In progress'],
    ['quiet', ar ? 'لا إجراء' : 'No action'], ['done', ar ? 'مبتوت فيها' : 'Decided']]
  const sec = (s: string) => (SECTOR[s] || [s, s])[ar ? 1 : 0]
  return (
    <div className="page cases3">
      <div className="page-head">
        <div><h1>{ar ? 'الحالات' : 'Cases'}</h1><div className="sub">{ar ? 'ما يحتاج انتباهك أولاً، والمعتمدة في الآخر. بيانات اصطناعية.' : 'What needs your attention first; approved cases last. Synthetic data.'}</div></div>
        <div className="right"><button className="btn ghost sm" onClick={() => setHelp((h) => !h)} aria-expanded={help}>{ar ? 'ماذا تعني المستويات؟' : 'What do the levels mean?'}</button></div>
      </div>
      {help && <section className="sheet" style={{ marginBottom: 16 }}><div className="bd levels">
        {CONCERN_ORDER.map((c) => <div key={c}><Concern c={c} /><div>{(LEVEL_HELP[c] || ['', ''])[ar ? 1 : 0]}</div></div>)}
      </div></section>}
      <section className="sheet">
        <div className="bd row cases-tools">
          <div className="seg tabs" role="tablist" aria-label={ar ? 'عرض الحالات' : 'Case view'}>
            {tabs.map(([k, label]) => <button key={k} role="tab" aria-selected={view === k} className={view === k ? 'on' : ''} onClick={() => setParams({ view: k }, { replace: true })}>{label} <span className="num muted">{count(k)}</span></button>)}
          </div>
          <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label={t('sector')}>
            <option value="">{ar ? 'كل القطاعات' : 'All sectors'}</option>{sectors.map((s) => <option key={s} value={s}>{sec(s)}</option>)}
          </select>
          <label className="row cases-search"><Search size={15} className="muted" aria-hidden />
            <input type="search" placeholder={t('search')} aria-label={t('search')} value={q} onChange={(e) => setQ(e.target.value)} /></label>
        </div>
        <div className="tablewrap">
          {loading ? <SkelRows n={10} /> : rows.length === 0 ? <Empty title={ar ? 'لا حالات هنا.' : 'No cases here.'} /> :
            <table className="t cases-table">
              <thead><tr><th>{ar ? 'الحالة' : 'Status'}</th><th>{t('col_customer')}</th><th>{ar ? 'ما الذي تغيّر' : 'What changed'}</th><th>{ar ? 'المستوى' : 'Level'}</th>
                <th className="r">{ar ? 'دون المتوقع' : 'Below expected'}</th><th>{ar ? 'الخطوة التالية' : 'Next step'}</th><th>{t('col_month')}</th><th aria-hidden /></tr></thead>
              {(['attention', 'watching', 'quiet', 'done'] as Group[]).map((g) => {
                const inGroup = rows.filter((x) => x.st.group === g)
                if (!inGroup.length) return null
                return (
                  <tbody key={g} className={`grp grp-${g}`}>
                    <tr className="grp-head"><th colSpan={8} scope="rowgroup"><b>{GROUPS[g][ar ? 1 : 0]}</b> <span className="num">{inGroup.length}</span> <span className="muted">{GROUPS[g][ar ? 3 : 2]}</span></th></tr>
                    {inGroup.map(({ r, st, next }) => (
                      <tr key={r.case_id} className="click" onClick={() => nav(`/cases/${r.case_id}`)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(`/cases/${r.case_id}`)}>
                        <td className="c-status"><span className={`st st-${st.key}`}>{ar ? st.ar : st.en}</span></td>
                        <td className="c-cust"><div className="ar">{r.company_name}</div><div className="small muted">{sec(r.sector)} · <span className="num">{r.rm_id}</span></div></td>
                        <td className="c-what"><div>{trigger(r.trigger, lang)}</div><div className="small muted">{r.lead?.state === 'tie' && r.lead.rival
                          ? <>{ar ? 'متقاربان: ' : 'Equal fit: '}<Expl e={r.primary_explanation} /> / <Expl e={r.lead.rival} /></>
                          : <>{r.lead?.state === 'supported' ? (ar ? 'يُرجّح: ' : 'Leading: ') : (ar ? 'محتمل: ' : 'Possible: ')}<Expl e={r.primary_explanation} /></>}</div></td>
                        <td className="c-level"><Concern c={r.concern} /></td>
                        <td className="r num c-short">{r.shortfall_sar ? fmtMoney(r.shortfall_sar, lang) : '-'}</td>
                        <td className="c-next">{next ? <>{next.mine && <span className="pill your-turn">{ar ? 'دورك' : 'Your turn'}</span>}<span>{nextName(next, ar)}</span>{!next.mine && <span className="small muted">{person(next.who)}</span>}</> : <span className="muted">-</span>}</td>
                        <td className="num small c-month">{fmtMonth(r.data_month, lang)}</td>
                        <td className="r c-go"><ChevronRight size={16} className="muted flip" /></td>
                      </tr>))}
                  </tbody>)
              })}
            </table>}
        </div>
      </section>
    </div>
  )
}

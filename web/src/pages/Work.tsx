// "My work": what is waiting for this person, and what they were told about. Platform mode only.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { fmtMonth, get } from '../api'
import { useT } from '../i18n'
import { nextName, noticeName, person, send, statusName, usePlatform, when, type Next } from '../platform'
import { Concern, Empty, Sheet, SkelRows } from '../ui'

type Row = { case_id: string; customer_id: string; company_name: string; concern: string; status: string; assignee: string | null; mine: boolean; data_month: string; next: Next | null; contact: string }
type Note = { id: number; kind: string; case_id: string; company_name: string; read: boolean; at: string }
type Team = { cases: number; by_status: Record<string, number>; action_types: Record<string, number>; by_manager: Record<string, Record<string, number>> }

export default function Work() {
  const { lang } = useT()
  const ar = lang === 'ar'
  const { can } = usePlatform()
  const [rows, setRows] = useState<Row[] | null>(null)
  const [notes, setNotes] = useState<{ unread: number; notifications: Note[] } | null>(null)
  const [team, setTeam] = useState<Team | null>(null)
  const load = useCallback(() => {
    get<{ cases: Row[] }>('/api/ops/queue').then((d) => setRows(d.cases)).catch(() => setRows([]))
    get<{ unread: number; notifications: Note[] }>('/api/ops/notifications').then(setNotes).catch(() => setNotes(null))
    if (can('team_activity')) get<Team>('/api/ops/team').then(setTeam).catch(() => setTeam(null))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(load, [load])
  const open = (rows || []).filter((r) => r.status !== 'closed')
  const yours = open.filter((r) => r.next?.mine).length
  return (
    <div className="page">
      <div className="page-head"><div><h1>{ar ? 'عملي' : 'My work'}</h1><div className="sub">{ar ? `${yours} بانتظارك من ${open.length} حالة مفتوحة. بيانات اصطناعية.` : `${yours} waiting for you, of ${open.length} open cases. Synthetic data.`}</div></div></div>
      <div className="grid g-2-1">
        <Sheet title={`${ar ? 'الحالات' : 'Cases'} (${open.length})`} flush>
          {!rows ? <SkelRows n={6} /> : !open.length ? <Empty title={ar ? 'لا حالات مفتوحة.' : 'No open cases.'} /> : (
            <div className="scroll-x"><table className="t work-table">
              <thead><tr><th>{ar ? 'العميل' : 'Customer'}</th><th>{ar ? 'المستوى' : 'Level'}</th><th>{ar ? 'الحالة' : 'Status'}</th><th>{ar ? 'الخطوة التالية ومن عليه' : 'Next step and who has it'}</th><th>{ar ? 'البيانات' : 'Data'}</th></tr></thead>
              <tbody>{open.map((r) => (
                <tr key={r.case_id}>
                  <td><Link to={`/cases/${r.case_id}`}><span className="ar">{r.company_name}</span></Link></td>
                  <td><Concern c={r.concern} /></td>
                  <td>{statusName(r.status, ar)}</td>
                  <td className="work-step">{r.next ? <div className="work-next">{r.next.mine && <span className="pill your-turn">{ar ? 'دورك' : 'Your turn'}</span>}<span>{nextName(r.next, ar)}</span>{!r.next.mine && <span className="small muted">{person(r.next.who)}</span>}</div> : '-'}</td>
                  <td className="num small">{fmtMonth(r.data_month, lang)}</td>
                </tr>))}</tbody>
            </table></div>)}
        </Sheet>
        <div className="stack">
          <Sheet title={`${ar ? 'الإشعارات' : 'Notifications'}${notes?.unread ? ` (${notes.unread})` : ''}`}>
            {!notes?.notifications.length ? <p className="muted small">{ar ? 'لا إشعارات.' : 'Nothing new.'}</p> : (
              <ul className="notes">{notes.notifications.slice(0, 12).map((n) => (
                <li key={n.id} className={n.read ? 'read' : ''}>
                  <Link to={`/cases/${n.case_id}`} onClick={() => { if (!n.read) send(`/api/ops/notifications/${n.id}/read`) }}>
                    <b>{noticeName(n.kind, ar)}</b><span className="small muted"><span className="ar">{n.company_name}</span> · {when(n.at, ar)}</span>
                  </Link>
                </li>))}</ul>)}
          </Sheet>
          {team && <Sheet title={ar ? 'نشاط الفريق' : 'Team activity'}>
            <dl className="facts">{Object.entries(team.by_status).map(([k, n]) => <div key={k} style={{ display: 'contents' }}><dt>{statusName(k, ar)}</dt><dd className="num">{n}</dd></div>)}</dl>
            {Object.keys(team.by_manager).length > 0 && <details><summary className="small">{ar ? 'حسب المدير' : 'By manager'}</summary>
              {Object.entries(team.by_manager).map(([m, s]) => <p key={m} className="small"><b>{m}</b>: {Object.entries(s).map(([k, n]) => `${statusName(k, ar)} ${n}`).join(ar ? '، ' : ', ')}</p>)}</details>}
          </Sheet>}
        </div>
      </div>
    </div>
  )
}

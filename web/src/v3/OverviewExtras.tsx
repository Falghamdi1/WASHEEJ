// What used to live under "My work": notifications and team activity, now on the Overview. Platform mode only.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { get } from '../api'
import { useT } from '../i18n'
import { noticeName, resolutionName, send, statusName, usePlatform, when } from '../platform'
import { Sheet } from '../ui'

type Note = { id: number; kind: string; case_id: string; company_name: string; read: boolean; at: string }
type Team = { cases: number; by_status: Record<string, number>; by_manager: Record<string, Record<string, number>>; by_resolution?: Record<string, number> }

export default function OverviewExtras() {
  const { lang } = useT()
  const ar = lang === 'ar'
  const { me, can } = usePlatform()
  const [notes, setNotes] = useState<{ unread: number; notifications: Note[] } | null>(null)
  const [team, setTeam] = useState<Team | null>(null)
  const load = useCallback(() => {
    if (!me) return
    get<{ unread: number; notifications: Note[] }>('/api/ops/notifications').then(setNotes).catch(() => setNotes(null))
    if (can('team_activity')) get<Team>('/api/ops/team').then(setTeam).catch(() => setTeam(null))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [me])
  useEffect(load, [load])
  if (!me || (!notes?.notifications.length && !team)) return null
  return (
    <div className="grid g-2-1 ov-extras">
      {notes && notes.notifications.length > 0 && <Sheet title={`${ar ? 'الإشعارات' : 'Notifications'}${notes.unread ? ` (${notes.unread})` : ''}`}>
        <ul className="notes">{notes.notifications.slice(0, 6).map((n) => (
          <li key={n.id} className={n.read ? 'read' : ''}>
            <Link to={`/cases/${n.case_id}`} onClick={() => { if (!n.read) send(`/api/ops/notifications/${n.id}/read`) }}>
              <b>{noticeName(n.kind, ar)}</b><span className="small muted"><span className="ar">{n.company_name}</span> · {when(n.at, ar)}</span></Link></li>))}</ul>
      </Sheet>}
      {team && <Sheet title={ar ? 'نشاط الفريق' : 'Team activity'}>
        <dl className="facts">{Object.entries(team.by_status).map(([k, n]) => <div key={k} style={{ display: 'contents' }}><dt>{statusName(k, ar)}</dt><dd className="num">{n}</dd></div>)}</dl>
        {team.by_resolution && Object.keys(team.by_resolution).length > 0 && <details><summary className="small">{ar ? 'النتائج المسجّلة عند الإغلاق (عدد الحالات، بيانات اصطناعية)' : 'Outcomes recorded at closing (cases, synthetic data)'}</summary>
          <dl className="facts">{Object.entries(team.by_resolution).map(([k, n]) => <div key={k} style={{ display: 'contents' }}><dt>{resolutionName(k, ar)}</dt><dd className="num">{n}</dd></div>)}</dl></details>}
        {Object.keys(team.by_manager).length > 0 && <details><summary className="small">{ar ? 'حسب المدير' : 'By manager'}</summary>
          {Object.entries(team.by_manager).map(([m, s]) => <p key={m} className="small"><b>{m}</b>: {Object.entries(s).map(([k, n]) => `${statusName(k, ar)} ${n}`).join(ar ? '، ' : ', ')}</p>)}</details>}
      </Sheet>}
    </div>
  )
}

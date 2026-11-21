import { NavLink, Navigate, useParams } from 'react-router-dom'
import { useT } from '../i18n'
import Evaluation from '../pages/Evaluation'
import Lab from '../pages/Lab'
import Live from '../pages/Live'
import Timeline from '../pages/Timeline'

// Monitoring and analytics: the four former top-level pages as tabs of one destination. Technical evaluation stays one click away, not in the way.
const TABS = [
  { id: 'trends', en: 'Trends over time', ar: 'اتجاهات النشاط' },
  { id: 'live', en: 'Live engine', ar: 'المحرك الحي' },
  { id: 'scenarios', en: 'Scenario analysis', ar: 'تحليل السيناريوهات' },
  { id: 'evaluation', en: 'Detection performance', ar: 'أداء الكشف' },
] as const

export default function Monitoring() {
  const { tab } = useParams()
  const { lang } = useT()
  const ar = lang === 'ar'
  if (!TABS.some((x) => x.id === tab)) return <Navigate to="/monitoring/trends" replace />
  return (
    <>
      <nav className="subtabs" aria-label={ar ? 'المتابعة والتحليلات' : 'Monitoring and analytics'}>
        {TABS.map((x) => <NavLink key={x.id} to={`/monitoring/${x.id}`} className={({ isActive }) => (isActive ? 'on' : '')}>{ar ? x.ar : x.en}</NavLink>)}
      </nav>
      {tab === 'trends' && <Timeline />}
      {tab === 'live' && <Live />}
      {tab === 'scenarios' && <Lab />}
      {tab === 'evaluation' && <Evaluation />}
    </>
  )
}

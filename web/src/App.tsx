import { useMemo, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { BarChart3, CalendarDays, FlaskConical, FolderKanban, LayoutDashboard, Lock, PanelLeftClose, PanelLeftOpen, Pause, Play, RadioTower, Users } from 'lucide-react'
import { fmtDate, fmtMonth, type CaseRow, type SimState } from './api'
import { useT, type Key } from './i18n'
import { useSim } from './sim'
import { useData } from './ui'
import { useUiV2 } from './uiv2'
import Overview from './pages/Overview'
import Live from './pages/Live'
import Timeline from './pages/Timeline'
import Cases from './pages/Cases'
import CaseView from './pages/CaseView'
import Customers from './pages/Customers'
import CustomerView from './pages/CustomerView'
import Lab from './pages/Lab'
import Evaluation from './pages/Evaluation'
import Runtime from './pages/Runtime'

const NAV: { group: Key; items: { to: string; key: Key; icon: React.ReactNode }[] }[] = [
  { group: 'g_work', items: [
    { to: '/', key: 'nav_overview', icon: <LayoutDashboard size={18} /> },
    { to: '/cases', key: 'nav_cases', icon: <FolderKanban size={18} /> },
    { to: '/customers', key: 'nav_customers', icon: <Users size={18} /> },
  ] },
  { group: 'g_know', items: [
    { to: '/live', key: 'nav_live', icon: <RadioTower size={18} /> },
    { to: '/timeline', key: 'nav_timeline', icon: <CalendarDays size={18} /> },
    { to: '/lab', key: 'nav_lab', icon: <FlaskConical size={18} /> },
    { to: '/evaluation', key: 'nav_eval', icon: <BarChart3 size={18} /> },
    { to: '/runtime', key: 'nav_runtime', icon: <Lock size={18} /> },
  ] },
]

export default function App() {
  const { t, lang, setLang } = useT()
  const { state, connected, control, toasts } = useSim()
  const loc = useLocation()
  const ui2 = useUiV2()
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('wj.rail') === '1' } catch { return false } })
  const toggleRail = () => { setCollapsed((c) => { try { localStorage.setItem('wj.rail', c ? '0' : '1') } catch { /* */ } return !c }) }
  const status = !connected ? 'offline' : state?.status ?? 'ready'
  const running = !!state?.running
  const { data: cs } = useData<{ cases: CaseRow[] }>('/api/cases')
  const waiting = useMemo(() => (cs?.cases || []).filter((c) => (c.concern === 'high_priority' || c.concern === 'early_warning') && c.status === 'open' && !c.decision).length, [cs])
  return (
    <div className={`shell${collapsed ? ' collapsed' : ''}${ui2 ? ' ui2' : ''}`}>
      <aside className="rail">
        <div className="mark"><span className="txt"><span className="w">WASHEEJ</span><span className="mark-sep">|</span><span className="ar">وشيج</span></span>
          {collapsed && <span className="ar" style={{ fontSize: 18 }}>و</span>}</div>
        <nav className="nav" aria-label={lang === 'ar' ? 'التنقل الرئيسي' : 'Main'}>
          {NAV.map((g, gi) => {
            const links = g.items.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.to === '/'} className={({ isActive }) =>
                isActive || (n.to === '/cases' && loc.pathname.startsWith('/cases')) || (n.to === '/customers' && loc.pathname.startsWith('/customers')) ? 'active' : ''}
                title={t(n.key)}>{n.icon}<span>{t(n.key)}</span>
                {n.to === '/cases' && waiting > 0 && <b className="badge" aria-label={`${waiting} ${lang === 'ar' ? 'بانتظار قرارك' : 'waiting for you'}`}>{waiting}</b>}</NavLink>
            ))
            // UI v2: the daily-work group stays visible; the evidence and system pages fold into one entry that opens by itself when you are inside it
            if (ui2 && !collapsed && gi === 1) {
              const inside = g.items.some((n) => loc.pathname.startsWith(n.to))
              return (
                <details key={g.group} className="navmore" open={inside || undefined}>
                  <summary>{lang === 'ar' ? 'الأدلة والنظام' : 'Evidence and system'}</summary>
                  <div>{links}</div>
                </details>)
            }
            return (
              <div key={g.group} style={{ display: 'contents' }}>
                <div className="group">{t(g.group)}</div>
                {links}
              </div>)
          })}
        </nav>
        <div className="rail-foot">
          <button onClick={toggleRail} aria-label={lang === 'ar' ? (collapsed ? 'توسيع القائمة' : 'طي القائمة') : (collapsed ? 'Expand navigation' : 'Collapse navigation')}>{collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}</button>
          <span className="txt">{t('tagline')}</span>
        </div>
      </aside>
      <header className="top">
        <span className="simlabel" role="note">{t('sim_label')}</span>
        {state && <TimeTrack s={state} />}
        <span className="status" aria-live="polite"><span className={`dot ${running ? 'running' : status}`} />{t(`st_${running ? 'running' : status}` as Key)}</span>
        <button className={`btn sm${running ? '' : ' primary'}`} onClick={() => control({ action: running ? 'pause' : 'start' })} disabled={!connected || state?.status === 'completed'}
          aria-label={running ? t('pause') : t('play')}>{running ? <Pause size={14} /> : <Play size={14} />}{running ? t('pause') : t('play')}</button>
        <div className="seg lang" role="group" aria-label={lang === 'ar' ? 'اللغة' : 'Language'}>
          <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
          <button className={lang === 'ar' ? 'on ar' : 'ar'} onClick={() => setLang('ar')} aria-pressed={lang === 'ar'}>عربي</button>
        </div>
      </header>
      <main className="main" key={loc.pathname.split('/')[1]}>
        {!connected && !state && <div className="page"><div className="gate block">{t('error')}</div></div>}
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/live" element={<Live />} />
          <Route path="/timeline" element={<Timeline />} />
          <Route path="/cases" element={<Cases />} />
          <Route path="/cases/:id" element={<CaseView />} />
          <Route path="/customers" element={<Customers />} />
          <Route path="/customers/:id" element={<CustomerView />} />
          <Route path="/lab" element={<Lab />} />
          <Route path="/evaluation" element={<Evaluation />} />
          <Route path="/runtime" element={<Runtime />} />
        </Routes>
      </main>
      <div className="toasts" aria-live="polite">{toasts.map((x) => <div className="toast" key={x.id}>{x.msg}</div>)}</div>
    </div>
  )
}

// The simulation clock: where "today" sits between the dataset's first and last day. Time is always visible.
function TimeTrack({ s }: { s: SimState }) {
  const { t, lang } = useT()
  const day = (x: string) => new Date(x + 'T00:00:00').getTime()
  const a = day(s.start), b = day(s.end), now = day(s.today)
  const pct = b > a ? Math.min(100, Math.max(0, ((now - a) / (b - a)) * 100)) : 0
  const years: { at: number; label: string }[] = []
  const d0 = new Date(s.start + 'T00:00:00')
  for (let y = d0.getFullYear() + 1; ; y++) {
    const at = new Date(y, 0, 1).getTime()
    if (at >= b) break
    years.push({ at: ((at - a) / (b - a)) * 100, label: String(y) })
  }
  return (
    <div className="timetrack" title={lang === 'ar' ? `${t('dataset')}: ${s.dataset} · من ${fmtMonth(s.start, lang)} إلى ${fmtMonth(s.end, lang)}` : `${t('dataset')}: ${s.dataset} · ${fmtMonth(s.start, lang)} to ${fmtMonth(s.end, lang)}`}>
      <div className="tt-date"><span className="lbl">{t('sim_date')}</span><span className="date num">{fmtDate(s.today, lang)}</span></div>
      <div className="tt-rail" role="progressbar" aria-label={t('sim_date')} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)}>
        <span className="tt-end num">{fmtMonth(s.start, lang)}</span>
        <div className="tt-track">
          <i className="tt-fill" style={{ inlineSize: `${pct}%` }} />
          {years.map((y) => <i key={y.label} className="tt-tick" style={{ insetInlineStart: `${y.at}%` }}><span className="num">{y.label}</span></i>)}
          <i className={`tt-now${s.running ? ' on' : ''}`} style={{ insetInlineStart: `${pct}%` }} />
        </div>
        <span className="tt-end num">{fmtMonth(s.end, lang)}</span>
      </div>
    </div>
  )
}

import { useLayoutEffect, useMemo, useState, type ReactElement } from 'react'
import { Link, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { BellRing, LayoutDashboard, LogOut, PanelLeftClose, PanelLeftOpen, Repeat, Settings as Cog, Users } from 'lucide-react'
import { fmtDate, type CaseRow } from '../api'
import { useT } from '../i18n'
import CaseV3 from './CaseV3'
import CasesV3 from './CasesV3'
import Logo from '../Brand'
import CustomerView from '../pages/CustomerView'
import Customers from '../pages/Customers'
import Overview from '../pages/Overview'
import { PlatformProvider, person, roleName, usePlatform } from '../platform'
import { SimProvider, useSim } from '../sim'
import { Empty, useData } from '../ui'
import { forceNewUi } from '../uiv2'
import { AuthProvider, introSeen, useAuth } from './auth'
import Login, { CHOOSE_KEY } from './Login'
import Monitoring from './Monitoring'
import Settings from './Settings'
import Walkthrough from './Walkthrough'
import Welcome from './Welcome'
import './v3.css'

// UI v3: exactly four destinations for every role: Overview, Cases, Customers, Settings. Monitoring and analytics are opened
// from the Overview, administration from Settings. What a role may see is decided by the server.
const NAV = [
  { to: '/', en: 'Overview', ar: 'نظرة عامة', icon: <LayoutDashboard size={18} />, match: (p: string) => p === '/' || p.startsWith('/monitoring') },
  { to: '/cases', en: 'Cases', ar: 'الحالات', icon: <BellRing size={18} />, match: (p: string) => p.startsWith('/cases') },
  { to: '/customers', en: 'Customers', ar: 'العملاء', icon: <Users size={18} />, match: (p: string) => p.startsWith('/customers') },
  { to: '/settings', en: 'Settings', ar: 'الإعدادات', icon: <Cog size={18} />, match: (p: string) => p.startsWith('/settings') },
]
const OLD: Record<string, string> = { '/live': '/monitoring/live', '/timeline': '/monitoring/trends', '/lab': '/monitoring/scenarios', '/evaluation': '/monitoring/evaluation', '/runtime': '/settings/system', '/work': '/cases', '/admin': '/settings/users' }

/** The administrator manages users and sees no customer data: say so instead of showing an empty or refused page. */
function NoCustomerData() {
  const { lang } = useT()
  const ar = lang === 'ar'
  return (
    <div className="page"><Empty title={ar ? 'مسؤول النظام لا يرى بيانات العملاء' : 'The administrator sees no customer data'}>
      <p className="small muted">{ar ? 'إدارة المستخدمين والصلاحيات في الإعدادات.' : 'Users, access and the audit log are in Settings.'}</p>
      <p className="row" style={{ justifyContent: 'center' }}><Link className="btn primary sm" to="/settings/users">{ar ? 'المستخدمون والصلاحيات' : 'Users and access'}</Link>
        <Link className="btn sm" to="/monitoring/live">{ar ? 'المراقبة وأدوات التشغيل' : 'Monitoring and replay controls'}</Link></p>
    </Empty></div>
  )
}

function Pages() {
  const { me, can, loading } = usePlatform()
  if (loading) return null          // the role decides what is shown: do not render before it is known
  const admin = !!me && can('manage_users')
  const data = (page: ReactElement) => (admin ? <NoCustomerData /> : page)
  return (
    <Routes>
      <Route path="/" element={data(<Overview />)} />
      <Route path="/customers" element={data(<Customers />)} />
      <Route path="/customers/:id" element={data(<CustomerView />)} />
      <Route path="/cases" element={data(<CasesV3 />)} />
      <Route path="/cases/:id" element={data(<CaseV3 />)} />
      <Route path="/monitoring/:tab?" element={<Monitoring />} />
      <Route path="/settings/:tab?" element={<Settings />} />
      {Object.entries(OLD).map(([from, to]) => <Route key={from} path={from} element={<Navigate to={to} replace />} />)}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function Shell() {
  const { lang, setLang } = useT()
  const ar = lang === 'ar'
  const loc = useLocation()
  const { state, connected } = useSim()
  const { user, required, logout } = useAuth()
  const { me } = usePlatform()
  const nav = NAV
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('wj.rail') === '1' } catch { return false } })
  const toggle = () => setCollapsed((c) => { try { localStorage.setItem('wj.rail', c ? '0' : '1') } catch { /* */ } return !c })
  const { data: cs } = useData<{ cases: CaseRow[] }>('/api/cases')
  const waiting = useMemo(() => (cs?.cases || []).filter((c) => (c.concern === 'high_priority' || c.concern === 'early_warning') && c.status === 'open' && !c.decision).length, [cs])
  const status = !connected ? 'offline' : state?.running ? 'running' : 'ready'
  const statusText = status === 'offline' ? (ar ? 'المحرك غير متصل' : 'Engine offline') : status === 'running' ? (ar ? 'قيد المعالجة' : 'Processing') : (ar ? 'جاهز' : 'Ready')
  return (
    <div className={`shell ui2${collapsed ? ' collapsed' : ''}`}>
      <a className="skip-link" href="#main">{ar ? 'انتقل إلى المحتوى' : 'Skip to content'}</a>
      <aside className="rail">
        <Link to="/" className="mark" aria-label="WASHEEJ | وشيج"><Logo size="sm" markOnly={collapsed} /></Link>
        <nav className="nav" aria-label={ar ? 'التنقل الرئيسي' : 'Main'}>
          {nav.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'} className={n.match(loc.pathname) ? 'active' : ''} title={ar ? n.ar : n.en} aria-current={n.match(loc.pathname) ? 'page' : undefined}>
              {n.icon}<span>{ar ? n.ar : n.en}</span>
              {n.to === '/cases' && waiting > 0 && <b className="badge" aria-label={ar ? `${waiting} بانتظار قرارك` : `${waiting} waiting for you`}>{waiting}</b>}
            </NavLink>))}
        </nav>
        <div className="rail-foot">
          <button onClick={toggle} aria-label={ar ? (collapsed ? 'توسيع القائمة' : 'طي القائمة') : (collapsed ? 'Expand navigation' : 'Collapse navigation')}>{collapsed ? <PanelLeftOpen size={16} className="flip" /> : <PanelLeftClose size={16} className="flip" />}</button>
          <span className="txt">{ar ? 'نفهم العلاقة قبل أن تتراجع' : 'Understand the relationship before it weakens'}</span>
        </div>
      </aside>
      <header className="top">
        <span className="simlabel" role="note">{ar ? 'بيانات اصطناعية · ليست بيانات بنك STC' : 'Synthetic data · not STC Bank data'}</span>
        {user?.demo && <span className="chip demo-chip">{ar ? 'عرض تجريبي' : 'Demo'}</span>}
        <span className="spacer" />
        {me && <span className="chip role-chip" title={roleName(me.role, ar)}>{person(me.name)}</span>}
        {state && <span className="top-date"><span className="lbl">{ar ? 'التاريخ المحاكى' : 'Simulated date'}</span><b className="num">{fmtDate(state.today, lang)}</b></span>}
        <span className="status" aria-live="polite"><span className={`dot ${status}`} />{statusText}</span>
        <div className="seg lang" role="group" aria-label={ar ? 'اللغة' : 'Language'}>
          <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
          <button className={lang === 'ar' ? 'on ar' : 'ar'} onClick={() => setLang('ar')} aria-pressed={lang === 'ar'}>عربي</button>
        </div>
        {required && user?.perspective && <button className="btn sm signout" onClick={() => { try { sessionStorage.setItem(CHOOSE_KEY, '1') } catch { /* */ } logout() }}
          title={ar ? 'تبديل المنظور' : 'Switch perspective'} aria-label={ar ? 'تبديل المنظور' : 'Switch perspective'}><Repeat size={15} /><span>{ar ? 'تبديل المنظور' : 'Switch perspective'}</span></button>}
        {required && user && !user.perspective && <button className="btn ghost sm signout" onClick={() => logout()} title={ar ? 'تسجيل الخروج' : 'Sign out'} aria-label={ar ? 'تسجيل الخروج' : 'Sign out'}><LogOut size={15} className="flip" /><span>{ar ? 'خروج' : 'Sign out'}</span></button>}
      </header>
      <main className="main" id="main" tabIndex={-1} key={loc.pathname.split('/')[1]}><Pages /></main>
    </div>
  )
}

function Gate() {
  const a = useAuth()
  const loc = useLocation()
  const embed = new URLSearchParams(loc.search).has('embed')
  if (a.loading) return <div className="splash" role="status" aria-label="Loading"><span className="spin" /></div>
  if (a.required && !a.authenticated) return <Login />
  if (a.required && !embed && loc.pathname === '/' && !introSeen(a.user)) return <Navigate to="/welcome" replace />
  return (
    <SimProvider>
      <PlatformProvider key={a.user?.email ?? 'local'}>
      {embed ? <div className="embed ui2"><Pages /></div> : (
        <Routes>
          <Route path="/welcome" element={<Welcome />} />
          <Route path="/tour" element={<Walkthrough />} />
          <Route path="*" element={<Shell />} />
        </Routes>)}
      </PlatformProvider>
    </SimProvider>
  )
}

export default function AppV3() {
  useLayoutEffect(() => { document.documentElement.classList.add('v3'); forceNewUi(true); return () => { document.documentElement.classList.remove('v3'); forceNewUi(false) } }, [])
  return <AuthProvider><Gate /></AuthProvider>
}

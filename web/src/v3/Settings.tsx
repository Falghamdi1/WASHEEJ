import { NavLink, Navigate, useNavigate, useParams } from 'react-router-dom'
import { LogOut, Presentation } from 'lucide-react'
import { useT } from '../i18n'
import Admin from '../pages/Admin'
import Runtime from '../pages/Runtime'
import { usePlatform } from '../platform'
import { Sheet } from '../ui'
import { setUiV2, useUiV2 } from '../uiv2'
import { useAuth } from './auth'

const TABS = [
  { id: 'system', en: 'System and data', ar: 'النظام والبيانات' },
  { id: 'interface', en: 'Language and interface', ar: 'اللغة والواجهة' },
  { id: 'tour', en: 'Guided demo', ar: 'الجولة التعريفية' },
  { id: 'account', en: 'Account', ar: 'الحساب' },
] as const

export default function Settings() {
  const { tab } = useParams()
  const { lang, setLang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const ui2 = useUiV2()
  const { user, required, logout } = useAuth()
  const { me, can, loading } = usePlatform()
  if (loading) return null
  const manages = !!me && can('manage_users')
  const tabs = manages ? [{ id: 'users', en: 'Users and access', ar: 'المستخدمون والصلاحيات' }, ...TABS] : TABS
  if (!tabs.some((x) => x.id === tab)) return <Navigate to={manages ? '/settings/users' : '/settings/system'} replace />
  return (
    <>
      <nav className="subtabs" aria-label={ar ? 'الإعدادات' : 'Settings'}>
        {tabs.map((x) => <NavLink key={x.id} to={`/settings/${x.id}`} className={({ isActive }) => (isActive ? 'on' : '')}>{ar ? x.ar : x.en}</NavLink>)}
      </nav>
      {tab === 'users' && manages && <Admin />}
      {tab === 'system' && <Runtime />}
      {tab === 'interface' && (
        <div className="page"><div className="page-head"><div><h1>{ar ? 'اللغة والواجهة' : 'Language and interface'}</h1></div></div>
          <div className="stack" style={{ maxWidth: 720 }}>
            <Sheet title={ar ? 'اللغة' : 'Language'}>
              <div className="seg" role="group" aria-label={ar ? 'اللغة' : 'Language'}>
                <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>English</button>
                <button className={lang === 'ar' ? 'on ar' : 'ar'} onClick={() => setLang('ar')} aria-pressed={lang === 'ar'}>العربية</button>
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>{ar ? 'يتغيّر اتجاه الصفحة بالكامل مع اللغة.' : 'The whole layout changes direction with the language.'}</p>
            </Sheet>
            {!required && <Sheet title={ar ? 'شكل الواجهة' : 'Interface'}>
              <div className="seg" role="group" aria-label={ar ? 'شكل الواجهة' : 'Interface'}>
                <button className={!ui2 ? 'on' : ''} aria-pressed={!ui2} onClick={() => { setUiV2(false); nav('/') }}>{ar ? 'الكلاسيكية' : 'Classic'}</button>
                <button className={ui2 ? 'on' : ''} aria-pressed={ui2} onClick={() => setUiV2(true)}>{ar ? 'الجديدة' : 'New'}</button>
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>{ar ? 'الواجهة الكلاسيكية هي الأصلية بلا تغيير. لا تتغير أي أرقام بين الواجهتين.' : 'Classic is the original interface, unchanged. No figure differs between the two.'}</p>
            </Sheet>}
          </div></div>)}
      {tab === 'tour' && (
        <div className="page"><div className="page-head"><div><h1>{ar ? 'الجولة التعريفية' : 'Guided demo'}</h1></div></div>
          <Sheet><p style={{ maxWidth: 560 }}>{ar ? 'عرض مقدَّم من سبع شرائح بصفحات وشيج الفعلية وبيانات العرض نفسها. يستغرق أقل من دقيقتين.' : "A seven-slide introduction using WASHEEJ's real pages and the demo's own records. It takes under two minutes."}</p>
            <button className="btn primary" style={{ marginTop: 12 }} onClick={() => nav('/tour')}><Presentation size={16} />{ar ? 'أعد تشغيل الجولة' : 'Replay the guided demo'}</button></Sheet></div>)}
      {tab === 'account' && (
        <div className="page"><div className="page-head"><div><h1>{ar ? 'الحساب' : 'Account'}</h1></div></div>
          <Sheet>
            {required && user ? <>
              <dl className="qa" style={{ maxWidth: 520 }}>
                <dt>{ar ? 'الاسم' : 'Name'}</dt><dd>{user.name}</dd>
                <dt>{ar ? 'الدور' : 'Role'}</dt><dd>{user.demo ? (ar ? 'وصول تجريبي (بيانات اصطناعية)' : 'Demo access (synthetic data)') : user.role}</dd>
                {user.email && <><dt>{ar ? 'البريد' : 'Email'}</dt><dd dir="ltr" className="num">{user.email}</dd></>}
              </dl>
              <button className="btn" style={{ marginTop: 14 }} onClick={() => logout()}><LogOut size={16} className="flip" />{ar ? 'تسجيل الخروج' : 'Sign out'}</button></>
              : <p className="muted">{ar ? 'تسجيل الدخول غير مفعّل في هذا التشغيل المحلي.' : 'Sign-in is not enabled in this local run.'}</p>}
          </Sheet></div>)}
    </>
  )
}

// Users, roles, grants and the audit trail. System administrator only (the server refuses everyone else).
import { useCallback, useEffect, useState } from 'react'
import { get } from '../api'
import { useT } from '../i18n'
import { roleName, send } from '../platform'
import { Sheet, SkelRows } from '../ui'

type User = { id: number; email: string; name: string; role: string; active: boolean; grants: { id: number; kind: string; value: string }[] }
type Entry = { at: string; by: string | null; event: string; object: string; ref: string; outcome: string; detail: string }
const KIND: Record<string, [string, string]> = { portfolio: ['Portfolio', 'محفظة'], sector: ['Sector', 'قطاع'], customer: ['Customer', 'عميل'] }

export default function Admin() {
  const { lang } = useT()
  const ar = lang === 'ar'
  const [data, setData] = useState<{ users: User[]; roles: string[]; grant_kinds: string[] } | null>(null)
  const [log, setLog] = useState<Entry[]>([])
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    get<{ users: User[]; roles: string[]; grant_kinds: string[] }>('/api/ops/admin/users').then(setData).catch((e) => setError(String(e)))
    get<{ entries: Entry[] }>('/api/ops/admin/audit?limit=100').then((d) => setLog(d.entries)).catch(() => setLog([]))
  }, [])
  useEffect(load, [load])
  const change = async (path: string, body: unknown) => {
    const r = await send(path, body, ar)
    setError(r.error); load()
  }
  const remove = async (grant: number) => { await fetch(`/api/ops/admin/grants/${grant}`, { method: 'DELETE' }); load() }
  const [form, setForm] = useState({ email: '', name: '', role: 'junior', password: '' })
  if (!data) return <div className="page">{error ? <p className="wf-error">{error}</p> : <SkelRows n={8} />}</div>
  return (
    <div className="page">
      <div className="page-head"><div><h1>{ar ? 'المستخدمون والصلاحيات' : 'Users and access'}</h1><div className="sub">{ar ? 'حسابات العرض التجريبي. مدير النظام لا يرى بيانات العملاء.' : 'Demonstration accounts. The administrator sees no customer data.'}</div></div></div>
      {error && <p className="wf-error" role="alert">{error}</p>}
      <Sheet title={ar ? 'المستخدمون' : 'Users'} flush>
        <div className="scroll-x"><table className="t">
          <thead><tr><th>{ar ? 'المستخدم' : 'User'}</th><th>{ar ? 'الدور' : 'Role'}</th><th>{ar ? 'ما يراه' : 'Sees'}</th><th>{ar ? 'الحساب' : 'Account'}</th></tr></thead>
          <tbody>{data.users.map((u) => (
            <tr key={u.id}>
              <td><b>{u.name}</b><div className="small muted"><bdi>{u.email}</bdi></div></td>
              <td><select value={u.role} aria-label={ar ? 'الدور' : 'Role'} onChange={(e) => change(`/api/ops/admin/users/${u.id}`, { role: e.target.value })}>{data.roles.map((r) => <option key={r} value={r}>{roleName(r, ar)}</option>)}</select></td>
              <td>{u.grants.map((g) => <button key={g.id} className="chip" title={ar ? 'إزالة' : 'Remove'} onClick={() => remove(g.id)}>{(KIND[g.kind] || [g.kind, g.kind])[ar ? 1 : 0]}: {g.value} ×</button>)}
                {u.role !== 'admin' && <AddGrant ar={ar} kinds={data.grant_kinds} add={(kind, value) => change(`/api/ops/admin/users/${u.id}/grants`, { kind, value })} />}</td>
              <td><button className="btn sm" onClick={() => change(`/api/ops/admin/users/${u.id}`, { active: !u.active })}>{u.active ? (ar ? 'تعطيل' : 'Disable') : (ar ? 'تفعيل' : 'Enable')}</button></td>
            </tr>))}</tbody>
        </table></div>
      </Sheet>
      <Sheet title={ar ? 'مستخدم جديد' : 'New user'}>
        <div className="row">
          <label className="f">{ar ? 'البريد' : 'Email'}<input type="text" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <label className="f">{ar ? 'الاسم' : 'Name'}<input type="text" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label className="f">{ar ? 'الدور' : 'Role'}<select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>{data.roles.map((r) => <option key={r} value={r}>{roleName(r, ar)}</option>)}</select></label>
          <label className="f">{ar ? 'كلمة المرور (10 أحرف على الأقل)' : 'Password (10+ characters)'}<input type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
          <button className="btn primary" onClick={() => change('/api/ops/admin/users', form)}>{ar ? 'أنشئ' : 'Create'}</button>
        </div>
      </Sheet>
      <details className="sheet contacts">
        <summary>{ar ? 'سجل التدقيق (آخر 100)' : 'Audit log (latest 100)'}</summary>
        <div className="bd scroll-x"><table className="t">
          <thead><tr><th>{ar ? 'الوقت' : 'Time (UTC)'}</th><th>{ar ? 'من' : 'Who'}</th><th>{ar ? 'الحدث' : 'Event'}</th><th>{ar ? 'على' : 'On'}</th><th>{ar ? 'النتيجة' : 'Result'}</th></tr></thead>
          <tbody>{log.map((e, i) => <tr key={i}><td className="num small">{e.at.slice(0, 19).replace('T', ' ')}</td><td className="small">{e.by || '-'}</td><td className="small">{e.event}</td><td className="small"><bdi>{e.object} {e.ref}</bdi></td><td className="small">{e.outcome} <span className="muted">{e.detail}</span></td></tr>)}</tbody>
        </table></div>
      </details>
    </div>
  )
}

function AddGrant({ ar, kinds, add }: { ar: boolean; kinds: string[]; add: (kind: string, value: string) => void }) {
  const [kind, setKind] = useState('sector')
  const [value, setValue] = useState('')
  return (
    <span className="row" style={{ marginTop: 4 }}>
      <select aria-label={ar ? 'نوع الصلاحية' : 'Grant type'} value={kind} onChange={(e) => setKind(e.target.value)}>{kinds.map((k) => <option key={k} value={k}>{(KIND[k] || [k, k])[ar ? 1 : 0]}</option>)}</select>
      <input type="text" aria-label={ar ? 'القيمة' : 'Value'} placeholder="retail / RM-001 / CL-00011" value={value} onChange={(e) => setValue(e.target.value)} />
      <button className="btn sm" disabled={!value.trim()} onClick={() => { add(kind, value.trim()); setValue('') }}>{ar ? 'أضف' : 'Add'}</button>
    </span>
  )
}

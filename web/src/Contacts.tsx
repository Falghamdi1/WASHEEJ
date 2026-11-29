// The customer's corporate representatives. The server decides which fields come back and records every read.
import { useEffect, useState } from 'react'
import { useT } from './i18n'
import { usePlatform } from './platform'

type Contact = { name: string; position: string; department: string; verified: boolean; email?: string; phone?: string }

export default function Contacts({ customerId, inline = false }: { customerId: string; inline?: boolean }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const { me, can } = usePlatform()
  const [open, setOpen] = useState(inline)
  const [data, setData] = useState<{ restricted: boolean; contacts: Contact[] } | null>(null)
  const allowed = !!me && can('contacts_basic')
  useEffect(() => {
    if (!open || !allowed) return
    fetch(`/api/ops/customers/${customerId}/contacts`).then(async (r) => setData(r.ok ? await r.json() : null))
  }, [open, allowed, customerId])
  if (!allowed) return null
  const body = (
    <>
      {data?.contacts.map((c) => (
        <div key={c.position} className="contact">
          <b dir="auto">{c.name}</b> <span className="muted small">{c.position} · {c.department}{c.verified ? (ar ? ' · موثّق' : ' · verified') : ''}</span>
          {c.email && <div className="small"><bdi>{c.email}</bdi> · <bdi>{c.phone}</bdi></div>}
        </div>))}
      {data?.restricted && <p className="small muted">{ar ? 'البريد والهاتف متاحان لمدير العلاقة والمشرف فقط.' : 'Email and phone are visible to relationship managers and supervisors only.'}</p>}
    </>
  )
  if (inline) return <div className="contacts-inline">{body}<p className="small muted">{ar ? 'بيانات اصطناعية · يُسجَّل الاطلاع' : 'Synthetic · each view is recorded'}</p></div>
  return (
    <details className="sheet contacts" onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary>{ar ? 'جهات الاتصال لدى العميل' : "Customer's representatives"} <span className="small muted">{ar ? '(بيانات اصطناعية · يُسجَّل الاطلاع)' : '(synthetic · each view is recorded)'}</span></summary>
      <div className="bd">{body}</div>
    </details>
  )
}

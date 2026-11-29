import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search } from 'lucide-react'
import { SECTOR, useT } from '../i18n'
import { Concern, Empty, SkelRows, useData } from '../ui'

type Cust = { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; products: string[]; latest_concern: string | null; latest_case: string | null; open_cases: number }

export default function Customers() {
  const { t, lang, v } = useT()
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const [sector, setSector] = useState('')
  const { data, loading } = useData<{ customers: Cust[] }>('/api/customers')
  const all = data?.customers || []
  const rows = useMemo(() => all.filter((c) => (!sector || c.sector === sector) &&
    (!q || `${c.customer_id} ${c.company_name}`.toLowerCase().includes(q.toLowerCase()))), [all, q, sector])
  const sectors = [...new Set(all.map((c) => c.sector))].sort()
  return (
    <div className="page">
      <div className="page-head"><div><h1>{t('portfolio_title')}</h1><div className="sub">{t('portfolio_sub')}</div></div>
        <div className="right">
          <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label={t('sector')}>
            <option value="">{t('sector')}: {t('any')}</option>{sectors.map((s) => <option key={s} value={s}>{(SECTOR[s] || [s, s])[lang === 'ar' ? 1 : 0]}</option>)}
          </select>
          <label className="row" style={{ gap: 6 }}><Search size={15} className="muted" />
            <input type="search" placeholder={t('search')} aria-label={t('search')} value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 220 }} /></label>
        </div>
      </div>
      <section className="sheet">
        <div className="tablewrap" style={{ maxHeight: 'calc(100vh - 170px)' }}>
          {loading ? <SkelRows n={12} /> : rows.length === 0 ? <Empty title={t('no_cases')} /> :
            <table className="t">
              <thead><tr><th>{t('col_customer')}</th><th>{t('sector')}</th><th>{t('size')}</th><th>{t('rm')}</th><th>{t('products')}</th><th>{t('latest')}</th><th className="r">{t('open_cases')}</th></tr></thead>
              <tbody>{rows.map((c) => (
                <tr key={c.customer_id} className="click" tabIndex={0} onClick={() => nav(`/customers/${c.customer_id}`)} onKeyDown={(e) => e.key === 'Enter' && nav(`/customers/${c.customer_id}`)}>
                  <td><div className="ar" style={{ fontWeight: 600 }}>{c.company_name}</div><div className="small muted num">{c.customer_id}</div></td>
                  <td>{(SECTOR[c.sector] || [c.sector, c.sector])[lang === 'ar' ? 1 : 0]}</td><td>{v(c.size_band)}</td><td className="num">{c.rm_id}</td>
                  <td><div className="row prods" style={{ gap: 4 }}>{c.products.map((p) => <span key={p} className="tag" title={p}>{v(p)}</span>)}
                    {c.products.length > 2 && <span className="tag prod-more" title={c.products.slice(2).map((p) => v(p)).join(lang === 'ar' ? '، ' : ', ')}>+{c.products.length - 2}</span>}</div></td>
                  <td><Concern c={c.latest_concern} /></td><td className="r num">{c.open_cases || ''}</td>
                </tr>))}</tbody>
            </table>}
        </div>
      </section>
    </div>
  )
}

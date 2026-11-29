// Demonstration scenarios: one current case per story, picked by the server from what the engine concluded
// (washeej/api/story.py). SYNTHETIC data; nothing here is a separate or scripted record.
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { fmtMonth, fmtNum, get } from '../api'
import { useT } from '../i18n'
import { measure } from '../plain'
import { Concern } from '../ui'

type Sc = { key: string; case_id: string; company_name: string; concern: string; data_month: string; drops: { measure: string; change_pct: number }[] }
export const STORY: Record<string, [string, string, string, string]> = {
  payroll_decline: ['Payroll decline with evidence', 'انخفاض الرواتب بأدلة', 'Staff paid through the bank fall and other signs agree.', 'ينخفض عدد الموظفين المدفوعين عبر البنك وتتفق معه مؤشرات أخرى.'],
  financing: ['Possible financing strain', 'احتمال ضغط تمويلي', 'Money coming in and balances fall: is the business under strain?', 'تنخفض الأموال الواردة والأرصدة: هل المنشأة تحت ضغط؟'],
  benign: ['A change with a normal reason', 'تغيّر له سبب معتاد', 'It looks unusual, but the season explains it.', 'يبدو غير معتاد، لكن الموسم يفسره.'],
  conflicting: ['Conflicting evidence', 'أدلة متعارضة', 'Two explanations fit about equally. Do not pick one yet.', 'تفسيران متقاربان. لا تحسم بعد.'],
  insufficient: ['Not enough evidence', 'أدلة غير كافية', 'Something moved, but nothing says why.', 'تغيّر شيء ما دون ما يبين السبب.'],
  multi_product: ['Changes across several products', 'تغيّرات في عدة منتجات', 'More than one product moved at once.', 'تحرك أكثر من منتج معاً.'],
}

export default function Scenarios({ current, compact = false }: { current?: string; compact?: boolean }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const [list, setList] = useState<Sc[]>([])
  useEffect(() => { get<{ scenarios: Sc[] }>('/api/scenarios').then((d) => setList(d.scenarios)).catch(() => setList([])) }, [current])
  if (!list.length) return null
  const title = (k: string) => (STORY[k] ? STORY[k][ar ? 1 : 0] : k)
  if (compact) return (
    <select className="scn-select" aria-label={ar ? 'سيناريو العرض' : 'Demo scenario'} value={list.some((s) => s.case_id === current) ? current : ''} onChange={(e) => e.target.value && nav(`/cases/${e.target.value}`)}>
      <option value="">{ar ? 'سيناريوهات العرض…' : 'Demo scenarios…'}</option>
      {list.map((s) => <option key={s.key} value={s.case_id}>{title(s.key)} · {s.company_name}</option>)}
    </select>)
  return (
    <section className="scn" aria-labelledby="scn-h">
      <div className="scn-head"><h2 id="scn-h">{ar ? 'سيناريوهات العرض' : 'Demo scenarios'}</h2>
        <p className="small muted">{ar ? 'حالات حقيقية من محرك وشيج على بيانات اصطناعية. اختر واحدة.' : 'Real cases from the WASHEEJ engine on synthetic data. Open one.'}</p></div>
      <ul>{list.map((s) => (
        <li key={s.key}><Link to={`/cases/${s.case_id}`}>
          <span className="scn-title">{title(s.key)}<ArrowRight size={14} className="flip" /></span>
          <span className="small">{STORY[s.key]?.[ar ? 3 : 2]}</span>
          <span className="scn-meta"><bdi className="ar">{s.company_name}</bdi><Concern c={s.concern} /></span>
          <span className="small muted">{fmtMonth(s.data_month, lang)}{s.drops.length > 0 && ` · ${s.drops.slice(0, 2).map((d) => `${measure(d.measure, lang)} ${fmtNum(d.change_pct, 0)}%`).join(ar ? '، ' : ', ')}`}</span>
        </Link></li>))}</ul>
    </section>
  )
}

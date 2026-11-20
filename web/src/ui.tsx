import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Activity, AlertTriangle, BellRing, CheckCircle2, Database, FileSearch, Gauge, Inbox, MessageSquare, Pause, Play, RotateCcw, Scale, ShieldCheck, Sparkles, XCircle } from 'lucide-react'
import { fmtDate, get, type EngineEvent } from './api'
import { EXPL, useT, type Key } from './i18n'
import { useSim } from './sim'

echarts.use([BarChart, LineChart, GridComponent, TooltipComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, SVGRenderer])

export const CONCERN_ORDER = ['high_priority', 'early_warning', 'monitor', 'inconclusive', 'contextual_change'] as const
export const CONCERN_COLOR: Record<string, string> = {
  high_priority: '#a3241a', early_warning: '#d9574a', monitor: '#f0b4ac', inconclusive: '#a7b3c2', contextual_change: '#5fbcb0', normal: '#e3e8ef',
}
export const VERDICT_COLOR: Record<string, string> = {
  seasonal: '#0e9384', contraction: '#b86e00', deterioration: '#c0392b', inconclusive: '#5b6b80',
}

export function Concern({ c, lg }: { c: string | null | undefined; lg?: boolean }) {
  const { t } = useT()
  if (!c) return <span className="pill normal">{t('no_case')}</span>
  return <span className={`pill ${c}${lg ? ' lg' : ''}`}>{t(c as Key)}</span>
}
export function Verdict({ v }: { v: string }) {
  const { t } = useT()
  return <span className="vdot" style={{ ['--c' as string]: VERDICT_COLOR[v] }}>{t(`v_${v}` as Key)}</span>
}
export function Expl({ e }: { e: string | null | undefined }) {
  const { lang } = useT()
  if (!e) return <span className="muted">-</span>
  return <span>{(EXPL[e] || [e, e])[lang === 'ar' ? 1 : 0]}</span>
}
export function Breadth({ n }: { n: number | null | undefined }) {
  const { lang } = useT()
  const k = n ?? 0
  const label = lang === 'ar' ? `${k} من 5 عائلات إشارات مستقلة` : `${k} of 5 independent signal families`
  return (
    <span className="breadth" title={label} aria-label={label}>
      {Array.from({ length: 5 }).map((_, i) => <i key={i} className={i < k ? 'on' : ''} />)}
    </span>
  )
}
export function Skel({ h = 16, w = '100%' }: { h?: number; w?: number | string }) {
  return <div className="skel" style={{ height: h, width: w }} />
}
export function SkelRows({ n = 6 }: { n?: number }) {
  return <div className="stack" style={{ gap: 10, padding: 16 }}>{Array.from({ length: n }).map((_, i) => <Skel key={i} h={14} w={`${90 - i * 7}%`} />)}</div>
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><b>{title}</b>{children}</div>
}
export function Sheet({ title, meta, children, flush, id }: { title?: ReactNode; meta?: ReactNode; children: ReactNode; flush?: boolean; id?: string }) {
  return (
    <section className={`sheet${flush ? ' flush' : ''}`} id={id}>
      {title && <div className="hd"><h2>{title}</h2>{meta && <div className="meta">{meta}</div>}</div>}
      <div className="bd">{children}</div>
    </section>
  )
}

// data hook that refetches whenever the engine produced something new (sim.version)
export function useData<T>(path: string | null, deps: unknown[] = [], staticData = false): { data: T | null; error: string | null; loading: boolean } {
  const { version } = useSim()
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const seq = useRef(0)        // only the newest request may write; an older one finishing late is ignored
  const shownPath = useRef<string | null>(null)
  useEffect(() => {
    if (!path) return
    if (shownPath.current !== path) { shownPath.current = path; setLoading(true) }
    const my = ++seq.current
    const go = () => {
      get<T>(path).then((d) => { if (my === seq.current) { setData(d); setError(null) } })
        .catch((e) => { if (my === seq.current) setError(String(e)) })
        .finally(() => { if (my === seq.current) setLoading(false) })
    }
    const h = window.setTimeout(go, data ? 150 : 0) // light debounce while the engine runs
    return () => window.clearTimeout(h)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...(staticData ? [] : [version]), ...deps])
  return { data, error, loading: loading && (!data || shownPath.current !== path) }
}

// ---------------------------------------------------------------- chart
export function Chart({ option, height = 240 }: { option: echarts.EChartsCoreOption; height?: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const inst = useRef<echarts.ECharts | null>(null)
  useEffect(() => {
    if (!ref.current) return
    inst.current = echarts.init(ref.current, undefined, { renderer: 'svg' })
    const ro = new ResizeObserver(() => inst.current?.resize())
    ro.observe(ref.current)
    return () => { ro.disconnect(); inst.current?.dispose() }
  }, [])
  useEffect(() => {
    inst.current?.setOption({
      animationDuration: 350, animationEasing: 'cubicOut', textStyle: { fontFamily: 'IBM Plex Sans, IBM Plex Sans Arabic, sans-serif', color: '#334155' },
      tooltip: { trigger: 'axis', backgroundColor: '#0b1f3a', borderWidth: 0, textStyle: { color: '#fff', fontSize: 12 }, confine: true },
      ...option,
    }, true)
  }, [option])
  return <div ref={ref} className="chart" style={{ height }} />
}
export const axisStyle = {
  axisLine: { lineStyle: { color: '#d9e0ea' } }, axisTick: { show: false }, axisLabel: { color: '#6b7a8f', fontSize: 11 },
  splitLine: { lineStyle: { color: '#eef1f6' } },
}

// ---------------------------------------------------------------- events
const ICON: Record<string, ReactNode> = {
  'record.snapshot': <Database size={15} />, 'record.interaction': <MessageSquare size={15} />, 'baseline.updated': <Gauge size={15} />,
  'detection.candidate': <Activity size={15} />, 'investigation.started': <FileSearch size={15} />, 'investigation.hypotheses': <Scale size={15} />,
  'investigation.contradiction': <Scale size={15} />, 'gate.checked': <ShieldCheck size={15} />, 'concern.assessed': <Sparkles size={15} />,
  'case.created': <BellRing size={15} />, 'case.suppressed': <XCircle size={15} />, 'recommendation.generated': <Inbox size={15} />,
  'dq.missing_month': <AlertTriangle size={15} />, 'dq.coverage_unknown': <AlertTriangle size={15} />, 'sim.running': <Play size={15} />,
  'sim.paused': <Pause size={15} />, 'sim.reset': <RotateCcw size={15} />, 'sim.completed': <CheckCircle2 size={15} />, 'rm.decision': <CheckCircle2 size={15} />,
}
export function EventRow({ e, compact }: { e: EngineEvent; compact?: boolean }) {
  const { t, lang, tx } = useT()
  return (
    <div className={`ev ${e.severity}${compact ? ' compact' : ''}`}>
      <div className="when">{e.sim_date}</div>
      <div className="ic">{ICON[e.type] || <Activity size={15} />}</div>
      <div className="msg">
        <div>{tx(e.message)}</div>
        {!compact && (
          <div className="src">
            {e.data_date && <>{t('dataset_date')} {fmtDate(e.data_date, lang)}</>}
            {e.type === 'record.interaction' && typeof e.data.text_ar === 'string' && (
              <div className="ar" dir="rtl" lang="ar" style={{ color: 'var(--ink-2)', fontSize: 13, marginTop: 2, textAlign: lang === 'ar' ? 'right' : 'right' }}>{e.data.text_ar}</div>
            )}
          </div>
        )}
      </div>
      <div className="refs">
        {e.customer_id && <Link className="tag link" to={`/customers/${e.customer_id}`}>{e.customer_id}</Link>}
        {e.case_id && <Link className="tag link" to={`/cases/${e.case_id}`}>{e.case_id}</Link>}
      </div>
    </div>
  )
}

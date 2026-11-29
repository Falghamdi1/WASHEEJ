import { useEffect, useMemo, useState } from 'react'
import { ChevronsRight, FastForward, Pause, Play, RotateCcw, SkipForward, Square } from 'lucide-react'
import { fmtDate, fmtMonth, fmtNum, get } from '../api'
import { useT } from '../i18n'
import { useSim } from '../sim'
import { usePlatform } from '../platform'
import { axisStyle, Chart, CONCERN_COLOR, CONCERN_ORDER, Empty, EventRow, Sheet } from '../ui'

const SPEEDS: [number, 'slow' | 'normal_speed' | 'fast' | 'faster' | 'max'][] = [[1, 'slow'], [4, 'normal_speed'], [15, 'fast'], [60, 'faster'], [0, 'max']]
const STAGE_OF: Record<string, number> = {
  'record.snapshot': 0, 'record.interaction': 0, 'baseline.updated': 1, 'detection.candidate': 2, 'investigation.started': 3,
  'investigation.hypotheses': 3, 'investigation.contradiction': 3, 'gate.checked': 4, 'concern.assessed': 5, 'case.created': 6,
  'case.suppressed': 6, 'recommendation.generated': 6,
}

export default function Live() {
  const { t, lang, tx, v } = useT()
  const { state, events, control, connected } = useSim()
  const { me, can } = usePlatform()
  const controls = !me || can('run_replay')        // the server refuses the rest; don't offer buttons that cannot work
  const [filter, setFilter] = useState<'all' | 'cases' | 'records' | 'dq'>('all')
  const [datasets, setDatasets] = useState<string[]>([])
  const [ds, setDs] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  useEffect(() => { get<{ datasets: string[] }>('/api/meta').then((m) => setDatasets(m.datasets)).catch(() => {}) }, [])
  useEffect(() => { if (state && !ds) { setDs(state.dataset); setFrom(state.start); setTo(state.end) } }, [state, ds])

  const s = state?.stats
  const hot = events.length ? STAGE_OF[events[events.length - 1].type] : -1
  const shown = useMemo(() => {
    const f = events.filter((e) => filter === 'all' ? true : filter === 'cases' ? (e.case_id != null) : filter === 'records' ? e.type.startsWith('record.') || e.type === 'baseline.updated' : e.type.startsWith('dq.'))
    return f.slice(-250).reverse()
  }, [events, filter])
  // cases per month and concern, built from the live events only
  const perMonth = useMemo(() => {
    const m: Record<string, Record<string, number>> = {}
    for (const e of events) if (e.type === 'concern.assessed' && e.data_date) {
      const k = e.data_date.slice(0, 7)
      m[k] = m[k] || {}
      const c = String(e.data.concern)
      m[k][c] = (m[k][c] || 0) + 1
    }
    return m
  }, [events])
  const months = Object.keys(perMonth).sort()
  const opt = {
    grid: { left: 30, right: 8, top: 10, bottom: 22 },
    xAxis: { type: 'category', data: months.map((m) => fmtMonth(m, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', minInterval: 1, ...axisStyle },
    series: [...CONCERN_ORDER].reverse().map((c) => ({ type: 'bar', stack: 'c', barMaxWidth: 16, itemStyle: { color: CONCERN_COLOR[c] }, data: months.map((m) => perMonth[m][c] || 0) })),
  }
  const running = !!state?.running
  const done = state?.status === 'completed'
  const dqEvents = events.filter((e) => e.type.startsWith('dq.')).slice(-6).reverse()
  const stages = [
    ['p_records', s?.records_processed, `${fmtNum(s?.snapshots)} ${lang === 'ar' ? 'أشهر' : 'months'}, ${fmtNum(s?.interactions)} ${lang === 'ar' ? 'رسالة' : 'messages'}`],
    ['p_baselines', s?.checks, lang === 'ar' ? 'مقارنة كل رقم بالمتوقع' : 'each figure vs expected'],
    ['p_detect', s?.candidates, lang === 'ar' ? 'تحتاج تحقيقاً' : 'need a closer look'],
    ['p_invest', s?.candidates, lang === 'ar' ? '11 فحصاً لكل حالة' : '11 checks per case'],
    ['p_gate', s?.candidates, lang === 'ar' ? 'كل رقم موثّق' : 'every number backed'],
    ['p_concern', s?.candidates, lang === 'ar' ? '8 تفسيرات مقارنة' : '8 explanations compared'],
    ['p_cases', s?.cases_open, `${fmtNum((s?.cases_suppressed || 0) + (s?.cases_inconclusive || 0))} ${lang === 'ar' ? 'لا تحتاج إجراء' : 'need no action'}`],
  ] as const
  return (
    <div className="page">
      <div className="page-head">
        <div><h1>{t('live_title')}</h1><div className="sub">{t('live_sub')}</div></div>
      </div>
      <div className="stack">
        {!controls && <p className="small muted">{lang === 'ar' ? 'هذه هي تغذية المحرك المشترك للمنتج، للقراءة فقط. التحكم فيه للمسؤول؛ ومختبر المحاكاة متاح للمحلل والمشرف.' : "This is the product's shared engine feed, read only. Its controls are for the administrator; the simulation lab is for analysts and supervisors."}</p>}
        {controls && <section className="sheet" aria-label={lang === 'ar' ? 'أدوات التحكم في المحاكاة' : 'Simulation controls'}>
          <div className="bd transport">
            <div className="row" style={{ gap: 6 }}>
              <button className="btn primary play" disabled={!connected || done} onClick={() => control({ action: running ? 'pause' : 'start' })}>
                {running ? <Pause size={15} /> : <Play size={15} />}{running ? t('pause') : t('play')}</button>
              <button className="btn" disabled={!connected || done || running} onClick={() => control({ action: 'step', days: 1 })}><SkipForward size={15} />{t('step_day')}</button>
              <button className="btn" disabled={!connected || done || running} onClick={() => {
                const d = new Date((state?.today || '') + 'T00:00:00'); const n = new Date(d.getFullYear(), d.getMonth() + 1, 1)
                control({ action: 'run_to', until: `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-01` })
              }}><ChevronsRight size={15} />{t('step_month')}</button>
              <button className="btn" disabled={!connected || done || running} onClick={() => control({ action: 'run_all' })}><FastForward size={15} />{t('run_all')}</button>
              <button className="btn ghost" disabled={!connected || !running} onClick={() => control({ action: 'stop' })}><Square size={14} />{t('stop')}</button>
            </div>
            <div className="sep" />
            <label className="row" style={{ gap: 8, fontSize: 12, color: 'var(--slate)' }}>{t('speed')}
              <div className="seg">{SPEEDS.map(([v, k]) => <button key={v} title={v ? `${v} ${t('days_per_s')}` : ''} className={state?.speed === v ? 'on' : ''} onClick={() => control({ action: 'speed', speed: v })}>{t(k)}</button>)}</div>
            </label>
            <details className="settings">
              <summary className="btn ghost">{lang === 'ar' ? 'إعدادات المحاكاة' : 'Simulation settings'}</summary>
              <div className="row" style={{ gap: 10, alignItems: 'flex-end', marginTop: 10 }}>
                <label className="f">{t('dataset')}<select value={ds} onChange={(e) => setDs(e.target.value)}>{datasets.map((d) => <option key={d} value={d}>{v(d)}</option>)}</select></label>
                <label className="f">{t('from')}<input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
                <label className="f">{t('to')}<input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
                <button className="btn" onClick={() => control({ action: 'load', dataset: ds, start: from || undefined, end: to || undefined })}><RotateCcw size={15} />{t('reset')}</button>
              </div>
            </details>
          </div>
        </section>}

        <div className="pipe" aria-label={lang === 'ar' ? 'مراحل المعالجة' : 'Pipeline'}>
          {stages.map(([k, v, d], i) => (
            <div key={k} className={running && hot === i ? 'hot' : ''}>
              <div className="k">{t(k)}</div><div className="v num">{fmtNum(v as number)}</div><div className="d">{d}</div>
            </div>
          ))}
        </div>

        <div className="grid g-2-1">
          <Sheet flush title={t('feed')} meta={
            <div className="seg">{(['all', 'cases', 'records', 'dq'] as const).map((f) =>
              <button key={f} className={filter === f ? 'on' : ''} onClick={() => setFilter(f)}>{t(f === 'all' ? 'filter_all' : f === 'cases' ? 'filter_cases' : f === 'records' ? 'filter_records' : 'filter_dq')}</button>)}</div>}>
            <div className="feed" style={{ height: 'calc(100vh - 360px)', minHeight: 420 }}>
              {shown.length ? shown.map((e) => <EventRow key={e.seq} e={e} />) : <Empty title={t('feed_empty')} />}
            </div>
          </Sheet>
          <div className="stack">
            <Sheet title={lang === 'ar' ? 'الآن' : 'Right now'} meta={<span className="num">{fmtDate(state?.today, lang)}</span>}>
              {state?.last_event ? <p className="nowline">{tx(state.last_event.message)}</p> : <p className="nowline muted">{t('feed_empty')}</p>}
              <div className="provenance" style={{ marginTop: 10 }}>
                <span>{t('delivered_to')} <b>{fmtMonth(state?.last_delivered_month, lang)}</b></span>
                <span>{t('throughput')} <b className="num">{fmtNum(state?.records_per_second)} {lang === 'ar' ? 'سجل/ث' : 'rec/s'}</b></span>
                <span><b className="num">{fmtNum(s?.days_processed)}</b> {lang === 'ar' ? 'يوماً عولجت' : 'days processed'}</span>
              </div>
            </Sheet>
            <Sheet title={t('trend')}>{months.length ? <Chart option={opt} height={170} /> : <Empty title={t('feed_empty')} />}</Sheet>
            <Sheet title={t('dq')} meta={fmtNum(s?.dq_warnings)} flush>
              {dqEvents.length ? <div className="feed">{dqEvents.map((e) => <EventRow key={e.seq} e={e} compact />)}</div> : <Empty title="-" />}
            </Sheet>
          </div>
        </div>
      </div>
    </div>
  )
}

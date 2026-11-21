// Scene timeline per language, built from the MEASURED narration durations (src/data/timing_*.json).
import ar from './data/timing_ar.json'
import en from './data/timing_en.json'
import { FPS, Lang } from './design'

export type Sentence = { file: string; text: string; sub: string; seconds: number; start: number; end: number }
export type SceneT = { id: number; start: number; dur: number; sents: Sentence[] }
export type Timeline = { scenes: SceneT[]; total: number; frames: number; sentences: Sentence[] }

const GAP = 0.22
// lead = silence before the first sentence, tail = after the last, min = shortest scene the visuals need
const CFG: Record<number, { lead: number; tail: number; min: number }> = {
  1: { lead: 0.7, tail: 0.3, min: 13.5 }, 2: { lead: 0.4, tail: 0.3, min: 15.5 }, 3: { lead: 0.7, tail: 0.3, min: 13.5 },
  4: { lead: 0.4, tail: 1.8, min: 35 }, 5: { lead: 0.5, tail: 0.3, min: 19 }, 6: { lead: 0.6, tail: 2.8, min: 9.5 },
}

export function buildTimeline(lang: Lang): Timeline {
  const raw = (lang === 'ar' ? ar : en) as { id: number; sentences: { file: string; text: string; sub: string; seconds: number }[] }[]
  let t = 0
  const scenes: SceneT[] = raw.map((sc) => {
    const c = CFG[sc.id]
    let cur = t + c.lead
    const sents: Sentence[] = sc.sentences.map((s) => {
      const out = { ...s, start: cur, end: cur + s.seconds }
      cur += s.seconds + GAP
      return out
    })
    const narrEnd = sents[sents.length - 1].end
    const dur = Math.max(c.min, narrEnd + c.tail - t)
    const sceneT: SceneT = { id: sc.id, start: t, dur, sents }
    t += dur
    return sceneT
  })
  return { scenes, total: t, frames: Math.ceil(t * FPS), sentences: scenes.flatMap((s) => s.sents) }
}

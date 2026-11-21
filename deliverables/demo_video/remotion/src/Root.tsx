import React from 'react'
import { AbsoluteFill, Composition, Sequence } from 'remotion'
import { AudioBed, FontLoader, Fade, Ground, Sfx, Subtitles } from './components'
import { FPS, H, Lang, W } from './design'
import { buildTimeline } from './timeline'
import { Scene1Hook } from './scenes/Scene1Hook'
import { Scene2Problem } from './scenes/Scene2Problem'
import { Scene3Reveal } from './scenes/Scene3Reveal'
import { Scene4Product } from './scenes/Scene4Product'
import { Scene5Agentic } from './scenes/Scene5Agentic'
import { Scene6Close } from './scenes/Scene6Close'

const Demo: React.FC<{ lang: Lang }> = ({ lang }) => {
  const tl = buildTimeline(lang)
  const sc = (i: number) => tl.scenes[i]
  // sound cues, relative to the video start (scene starts and sentence starts are measured)
  const cues: { t: number; name: string; v?: number }[] = []
  const s1 = sc(0), s2 = sc(1), s3 = sc(2), s4 = sc(3), s5 = sc(4), s6 = sc(5)
  cues.push({ t: 0.2, name: 'swell', v: 0.5 })
  ;[0.9, 2.6, 4.3, 6.0].forEach((x) => cues.push({ t: s1.start + x, name: 'tick', v: 0.45 }))
  cues.push({ t: s1.start + 9.2, name: 'hit', v: 0.55 })
  ;[0.6, 1.3, 2.0].forEach((x) => cues.push({ t: s2.start + x, name: 'click', v: 0.5 }))
  cues.push({ t: s2.sents[1].start, name: 'hit', v: 0.45 }, { t: s2.sents[2].start, name: 'tick', v: 0.5 })
  cues.push({ t: s3.start + 0.3, name: 'hit', v: 0.7 }, { t: s3.start + 1.4, name: 'whoosh', v: 0.4 })
  ;[0, 1, 2, 3].forEach((i) => cues.push({ t: s3.sents[1].start + i * 0.55, name: 'node', v: 0.45 }))
  s4.sents.forEach((s, i) => { if (i > 0) cues.push({ t: s.start - 0.05, name: 'click', v: 0.5 }); cues.push({ t: s.start + 0.55, name: 'tick', v: 0.4 }) })
  ;[0, 1, 2, 3, 4, 5].forEach((i) => cues.push({ t: s5.start + 0.6 + i * 0.5 + (i >= 3 ? 0.2 : 0), name: 'node', v: 0.38 }))
  cues.push({ t: s6.start + 0.4, name: 'end', v: 0.55 })
  const frag = (id: number, el: React.ReactNode) => (
    <Sequence key={id} from={Math.round(sc(id - 1).start * FPS)} durationInFrames={Math.ceil(sc(id - 1).dur * FPS)}>
      <Fade dur={sc(id - 1).dur}>{el}</Fade>
    </Sequence>
  )
  return (
    <AbsoluteFill>
      <FontLoader />
      <Ground />
      {frag(1, <Scene1Hook lang={lang} />)}
      {frag(2, <Scene2Problem lang={lang} sc={s2} />)}
      {frag(3, <Scene3Reveal lang={lang} sc={s3} />)}
      {frag(4, <Scene4Product lang={lang} sc={s4} />)}
      {frag(5, <Scene5Agentic lang={lang} sc={s5} />)}
      {frag(6, <Scene6Close lang={lang} />)}
      <Subtitles lang={lang} sentences={tl.sentences} />
      <AudioBed tl={tl} />
      <Sfx cues={cues} />
    </AbsoluteFill>
  )
}

export const Root: React.FC = () => (
  <>
    <Composition id="DemoAR" component={Demo} defaultProps={{ lang: 'ar' as Lang }} width={W} height={H} fps={FPS} durationInFrames={buildTimeline('ar').frames} />
    <Composition id="DemoEN" component={Demo} defaultProps={{ lang: 'en' as Lang }} width={W} height={H} fps={FPS} durationInFrames={buildTimeline('en').frames} />
  </>
)

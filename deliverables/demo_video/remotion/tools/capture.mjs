// Captures REAL screens of the running WASHEEJ app (synthetic demo data) at 1920x1080 in Arabic and English.
// usage: node tools/capture.mjs <base url>   (a server with auth off, engine at 2026-01-02)
import puppeteer from 'puppeteer-core'
const base = process.argv[2] || 'http://127.0.0.1:8610'
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const SHOTS = [
  ['overview', '/', async (p) => { await p.waitForSelector('.qrow') }],
  ['cases', '/cases', async (p) => { await p.waitForSelector('table, .qrow, .row') }],
  ['case_top', '/cases/ALM-00026', async (p) => { await p.waitForSelector('.case-hero') }],
  ['case_chart', '/cases/ALM-00026', async (p) => { await p.waitForSelector('.case-hero'); await p.evaluate(() => window.scrollTo(0, 560)) }],
  ['case_evidence', '/cases/ALM-00026?tab=evidence&focus=evidence', async (p) => { await p.waitForSelector('#evidence') }],
  ['case_explanations', '/cases/ALM-00026?tab=explanations&focus=evidence', async (p) => { await p.waitForSelector('#evidence .bars') }],
  ['case_decision', '/cases/ALM-00026?focus=step', async (p) => { await p.waitForSelector('#step') }],
  ['case_seasonal', '/cases/ALM-00005', async (p) => { await p.waitForSelector('.case-hero') }],
]
const BOX = {
  overview: { row: '.qrow', queue: '.queue' },
  case_top: { changed: '.case-three > div:nth-child(1) li', why: '.case-three > div:nth-child(2)', other: '.case-three > div:nth-child(3)', journey: '.journey', hero: '.case-hero' },
  case_chart: { chart: '.page .grid.g-2-1 > section.sheet:nth-child(1)', steps: '.page .grid.g-2-1 > section.sheet:nth-child(2)' },
  case_explanations: { lead: '#evidence .bar.lead', bars: '#evidence .bars' },
  case_decision: { decide: '.decide-bar', step: '#step' },
  case_seasonal: { hero: '.case-hero', title: '.case-title' },
}
import { writeFileSync } from 'node:fs'
const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox', '--hide-scrollbars', '--force-device-scale-factor=1'] })
for (const lang of ['ar', 'en']) {
  const boxes = {}
  for (const [name, path, ready] of SHOTS) {
    const page = await browser.newPage()
    await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 })
    await page.evaluateOnNewDocument((l) => { try { localStorage.setItem('wj.lang', l); localStorage.setItem('wj.rail', '0'); localStorage.setItem('wj.ui', 'v2') } catch (e) {} }, lang)
    await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 90000 })
    await ready(page)
    await new Promise((r) => setTimeout(r, 2500))
    await page.screenshot({ path: `public/footage/${lang}/${name}.png`, type: 'png' })
    boxes[name] = await page.evaluate((sel) => Object.fromEntries(Object.entries(sel).map(([k, q]) => { const e = document.querySelector(q); if (!e) return [k, null]; const r = e.getBoundingClientRect(); return [k, { x: r.x, y: r.y, w: r.width, h: r.height }] })), BOX[name] || {})
    console.log(lang, name, JSON.stringify(boxes[name]).slice(0, 90))
    await page.close()
  }
  writeFileSync(`public/footage/${lang}/boxes.json`, JSON.stringify(boxes, null, 1))
}
await browser.close()

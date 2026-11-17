// Builds the WASHEEJ explainer deck. Usage: node build.js <en|ar> <out.pptx>
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const SKILL = "/root/.claude/skills/synced/cb9452b8-2e2d-474b-88ce-cebaa0285265_efd40937-081a-4fbd-b886-a8f9e5617bde/pptx";
const { applyTheme } = require(SKILL + "/scripts/apply_theme.js");
const STR = require("./strings.js");
const POS = JSON.parse(fs.readFileSync(path.join(__dirname, "pos_chart.json"), "utf8"));

const LANG = process.argv[2] || "en";
const OUT = process.argv[3] || `WASHEEJ_${LANG}.pptx`;
let TIM = null; try { TIM = JSON.parse(fs.readFileSync(path.join(__dirname, `timings_${LANG}.json`), "utf8")); } catch (e) {}
const note = (i) => (TIM ? `[${TIM[i]}] ` : "") + L.notes[i];
const L = STR[LANG];
const AR = LANG === "ar";
const FONT = AR ? "IBM Plex Sans Arabic" : "Arial";
const W = 13.333, H = 7.5, M = 0.6, CW = W - 2 * M;
const START = AR ? "right" : "left";

const THEME = {
  name: "WASHEEJ Navy",
  headFontFace: FONT, bodyFontFace: FONT,
  colors: {
    dk1: "0F172A", lt1: "FFFFFF", dk2: "0B1F3A", lt2: "F3F5F8",
    accent1: "2F6FDE", accent2: "0E9384", accent3: "B86E00", accent4: "C0392B",
    accent5: "5B6B80", accent6: "D6E4FB", hlink: "2F6FDE", folHlink: "5B6B80",
  },
};
const HX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = "وشيج | WASHEEJ";
pres.author = "WASHEEJ team";
if (AR) pres.rtlMode = true;
const C = pres.SchemeColor;
const CH = AR ? FONT : "+mn-lt";

const mx = (x, w) => (AR ? W - x - w : x);
function T(s, text, x, y, w, h, o = {}) {
  const opt = Object.assign({ x: mx(x, w), y, w, h, margin: 0, isTextBox: true, valign: "top", align: START, fontSize: 14, color: C.text1 }, o);
  if (o.center) { opt.align = "center"; delete opt.center; }
  if (AR) { opt.fontFace = FONT; opt.lang = "ar-SA"; if (opt.rtlMode === undefined) opt.rtlMode = true; }
  s.addText(text, opt);
}
function card(s, x, y, w, h, color, transparency, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: mx(x, w), y, w, h, rectRadius: 0.1, fill: { color, transparency: transparency || 0 }, objectName: name || "Card" });
}
function chip(s, text, x, y, w, h, color, fs) {
  const o = { shape: pres.shapes.ROUNDED_RECTANGLE, x: mx(x, w), y, w, h, rectRadius: h / 2, fill: { color }, color: C.background1, bold: true, fontSize: fs || 12, align: "center", valign: "middle", margin: 0, objectName: "Chip" };
  if (AR) { o.fontFace = FONT; o.rtlMode = true; o.lang = "ar-SA"; }
  s.addText(text, o);
}
function num(s, n, x, y, d, color) {
  s.addText(String(n), { shape: pres.shapes.OVAL, x: mx(x, d), y, w: d, h: d, fill: { color }, color: C.background1, bold: true, fontSize: Math.round(d * 30), align: "center", valign: "middle", margin: 0, fontFace: AR ? FONT : undefined, objectName: "Step number" });
}
function arrow(s, x, y, w, color) {
  s.addShape(pres.shapes.LINE, { x: mx(x, w), y, w, h: 0, line: { color: color || HX.accent5, width: 1.5, endArrowType: "triangle" }, flipH: AR, objectName: "Arrow" });
}
const lines = (text, w, fs) => Math.max(1, Math.ceil((text.length * (fs / 72) * (AR ? 0.43 : 0.47) * 1.05) / w));
function list(s, items, x, y, w, o = {}) {
  const fs = o.fontSize || 14, gap = o.gap || 0.14, dot = o.dotColor || C.accent1;
  let cy = y;
  items.forEach((it) => {
    const h = lines(it, w - 0.28, fs) * (fs / 72) * 1.28;
    s.addShape(pres.shapes.OVAL, { x: mx(x, 0.1), y: cy + (fs / 72) * 0.45, w: 0.1, h: 0.1, fill: { color: dot }, objectName: "Bullet" });
    T(s, it, x + 0.28, cy, w - 0.28, h + 0.05, { fontSize: fs, color: o.color || C.text1 });
    cy += h + gap;
  });
  return cy;
}
const axis = { catAxisLabelFontSize: 10, valAxisLabelFontSize: 10, catAxisLabelColor: HX.accent5, valAxisLabelColor: HX.accent5, catAxisLabelFontFace: CH, valAxisLabelFontFace: CH, legendFontFace: CH, legendFontSize: 10, legendColor: HX.accent5, titleFontFace: CH, valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" } };

// ---- layouts
const titlePh = (color) => ({ placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.85, fontSize: 32, bold: true, color, align: START, valign: "middle", margin: 0, fontFace: FONT }, text: "" } });
const footerTxt = (color) => ({ text: { text: L.footer, options: { x: mx(M, 8), y: 6.98, w: 8, h: 0.3, fontSize: 10, color, align: START, margin: 0, fontFace: FONT, rtlMode: AR } } });
const slideNo = (color) => ({ x: mx(W - M - 0.6, 0.6), y: 6.98, w: 0.6, h: 0.3, fontSize: 10, color, align: AR ? "left" : "right", fontFace: FONT });
pres.defineSlideMaster({ title: "COVER", background: { color: HX.dk2 }, objects: [] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: HX.lt1 }, objects: [titlePh(C.text2), footerTxt(C.accent5)], slideNumber: slideNo(HX.accent5) });
pres.defineSlideMaster({ title: "CLOSING", background: { color: HX.dk2 }, objects: [titlePh(C.background1), footerTxt(C.accent6)], slideNumber: slideNo(HX.accent6) });
const setTitle = (s, t) => s.addText(t, Object.assign({ placeholder: "title" }, AR ? { rtlMode: true, lang: "ar-SA" } : {}));
const VERDICT = [C.accent2, C.accent3, C.accent4, C.accent5];
const VHEX = [HX.accent2, HX.accent3, HX.accent4, HX.accent5];

// ---- synthetic series (seeded, illustrative only)
let seed = 7; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648 - 0.5);
const wk = Array.from({ length: 26 }, (_, i) => String(i + 1));
const dip = (i) => (i >= 9 && i <= 13 ? [0.8, 0.66, 0.62, 0.64, 0.78][i - 9] : 1);
const A_exp = wk.map((_, i) => Math.round(100 * dip(i)));
const A_act = A_exp.map((v) => Math.round(v + rnd() * 6));
const B_in = wk.map((_, i) => Math.round(100 - Math.max(0, i - 7) * 2.1 + rnd() * 5));
const B_out = wk.map((_, i) => Math.round(98 - Math.max(0, i - 7) * 1.9 + rnd() * 5));
const C_in = wk.map((_, i) => Math.round(100 - Math.max(0, i - 8) * 2.5 + rnd() * 5));
const C_out = wk.map(() => Math.round(97 + rnd() * 6));
function miniChart(s, x, y, w, h, names, a, b, colors, extra) {
  s.addChart(pres.charts.LINE, [{ name: names[0], labels: wk, values: a }, { name: names[1], labels: wk, values: b }],
    Object.assign({ x: mx(x, w), y, w, h, chartColors: colors, lineSize: 2, lineDataSymbol: "none", showLegend: true, legendPos: "b", catAxisHidden: true, valAxisMinVal: 40, valAxisMaxVal: 120, valAxisMajorUnit: 20, objectName: "Synthetic activity chart" }, axis, extra || {}));
}

// ================= 1 Cover
pres.addSection({ title: L.sections[0] });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: L.sections[0] });
  T(s, L.s1.label, M, 1.15, 7.4, 0.4, { fontSize: 14, color: C.accent6 });
  const ARF = "IBM Plex Sans Arabic";
  const lock = [{ text: L.s1.title, options: { fontFace: AR ? ARF : FONT } }, { text: "  |  ", options: { color: C.accent1 } }, { text: L.s1.name2, options: { fontFace: ARF } }];
  T(s, lock, M, 1.6, 7.4, 1.0, { fontSize: 50, bold: true, color: C.background1, valign: "middle" });
  T(s, L.s1.meaning, M, 2.72, 7.2, 0.7, { fontSize: 14, color: C.accent6 });
  T(s, L.s1.sub, M, 3.7, 7.2, 1.2, { fontSize: 20, color: C.background1 });
  T(s, L.s1.challenge, M, 5.35, 7.4, 0.4, { fontSize: 14, color: C.background1 });
  T(s, L.s1.note, M, 6.45, 7.4, 0.35, { fontSize: 12, color: C.accent6 });
  card(s, 8.55, 1.5, 4.18, 4.5, C.background1, 92, "Answers panel");
  T(s, L.s1.panel, 8.9, 1.8, 3.5, 0.4, { fontSize: 16, bold: true, color: C.background1 });
  L.s1.chips.forEach((c, i) => chip(s, c, 8.9, 2.45 + i * 0.82, 3.48, 0.56, VERDICT[i], 14));
  s.addNotes(note(0));
}
// ================= 2 Problem
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[0] });
  setTitle(s, L.s2.title);
  L.s2.rows.forEach((r, i) => {
    const y = 1.7 + i * 1.55;
    num(s, i + 1, M, y, 0.55, C.text2);
    T(s, r[0], M + 0.8, y - 0.02, 5.6, 0.4, { fontSize: 18, bold: true, color: C.text2 });
    T(s, r[1], M + 0.8, y + 0.42, 5.6, 0.9, { fontSize: 14 });
  });
  const sw = 2.465;
  L.s2.stats.forEach((st, i) => {
    const x = 7.6 + i * (sw + 0.2);
    card(s, x, 1.55, sw, 1.95, C.background2, 0, "Stat card");
    T(s, st[0], x + 0.2, 1.63, sw - 0.4, 0.6, { fontSize: AR ? 20 : 36, bold: true, color: C.accent1, valign: "middle" });
    T(s, st[1], x + 0.2, 2.27, sw - 0.4, 0.9, { fontSize: 11.5 });
    T(s, st[2], x + 0.2, 3.2, sw - 0.4, 0.24, { fontSize: 10, bold: true, color: C.accent5 });
  });
  card(s, 7.6, 3.65, 5.13, 2.62, C.accent1, 92, "Context card");
  T(s, L.s2.ctxHead, 7.85, 3.76, 4.63, 0.32, { fontSize: 14, bold: true, color: C.text2 });
  list(s, L.s2.ctx, 7.85, 4.14, 4.63, { fontSize: 11, gap: 0.1 });
  T(s, L.s2.source, M, 6.4, CW, 0.45, { fontSize: 10, color: C.accent5 });
  s.addNotes(note(1));
}
// ================= 3 Not a diagnosis
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[0] });
  setTitle(s, L.s3.title);
  L.s3.cards.forEach((c, i) => {
    const y = 1.55 + i * 1.62;
    card(s, M, y, 4.9, 1.46, VERDICT[i], 90, "Cause card");
    s.addShape(pres.shapes.OVAL, { x: mx(M + 0.25, 0.2), y: y + 0.24, w: 0.2, h: 0.2, fill: { color: VERDICT[i] }, objectName: "Cause marker" });
    T(s, c[0], M + 0.6, y + 0.14, 4.1, 0.38, { fontSize: 16, bold: true, color: C.text2 });
    T(s, c[1], M + 0.25, y + 0.54, 4.45, 0.52, { fontSize: 12 });
    T(s, c[2], M + 0.25, y + 1.08, 4.45, 0.28, { fontSize: 12, bold: true, color: VERDICT[i] });
  });
  const labels = POS.map((p) => p.d);
  s.addChart([
    { type: pres.charts.BAR, data: [{ name: L.s3.series[1], labels, values: POS.map((p) => (p.e ? p.v : 0)) }], options: { chartColors: ["F1C27D"], barGapWidthPct: 0 } },
    { type: pres.charts.LINE, data: [{ name: L.s3.series[0], labels, values: POS.map((p) => p.v) }], options: { chartColors: [HX.accent1], lineSize: 2, lineDataSymbol: "none" } },
  ], Object.assign({ x: mx(5.8, 6.93), y: 1.5, w: 6.93, h: 3.05, showTitle: true, title: L.s3.chartTitle, titleFontSize: 12, titleColor: HX.dk2, showLegend: true, legendPos: "b", catAxisLabelFrequency: 9, valAxisMinVal: 0, valAxisMaxVal: 22, valAxisMajorUnit: 5, objectName: "Real weekly POS chart" }, axis));
  L.s3.stats.forEach((st, i) => {
    const x = 5.8 + i * 3.555;
    card(s, x, 4.68, 3.375, 1.7, C.background2, 0, "Stat card");
    T(s, st[0], x + 0.2, 4.78, 2.98, 0.5, { fontSize: AR ? 21 : 24, bold: true, color: C.accent1, rtlMode: i === 0 ? AR : false, align: START, valign: "middle" });
    T(s, st[1], x + 0.2, 5.3, 2.98, 1.02, { fontSize: 10.5 });
  });
  T(s, L.s3.source, M, 6.5, CW, 0.3, { fontSize: 10, color: C.accent5 });
  s.addNotes(note(2));
}
// ================= 4 Workflow
pres.addSection({ title: L.sections[1] });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[1] });
  setTitle(s, L.s4.title);
  const cw = 2.85, gap = 0.24; let n = 0;
  const pc = [C.text2, C.accent1, C.accent1, C.text2];
  L.s4.phases.forEach((p, i) => {
    const x = M + i * (cw + gap);
    chip(s, p, x, 1.55, cw, 0.5, pc[i], 15);
    if (i < 3) arrow(s, x + cw + 0.03, 1.8, gap - 0.06, HX.accent5);
    card(s, x, 2.25, cw, 4.0, C.background2, 0, "Phase card");
    let y = 2.5;
    L.s4.steps[i].forEach((st) => {
      n += 1;
      num(s, n, x + 0.2, y, 0.42, i === 2 ? C.accent1 : C.text2);
      const h = lines(st, cw - 0.95, 14) * 0.25 + 0.05;
      T(s, st, x + 0.75, y + 0.02, cw - 0.95, h, { fontSize: 14 });
      y += Math.max(0.62, h + 0.2);
    });
  });
  T(s, L.s4.caption, M, 6.42, CW, 0.35, { fontSize: 14, bold: true, color: C.text2 });
  s.addNotes(note(3));
}
// ================= 5 Three scenarios
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[1] });
  setTitle(s, L.s5.title);
  const cw = 3.88, gap = 0.24;
  const data = [[L.s5.seriesA, A_act, A_exp, [HX.accent1, "9AA7B8"]], [L.s5.seriesBC, B_in, B_out, [HX.accent1, HX.accent3]], [L.s5.seriesBC, C_in, C_out, [HX.accent1, HX.accent3]]];
  L.s5.clients.forEach((c, i) => {
    const x = M + i * (cw + gap);
    card(s, x, 1.5, cw, 4.85, C.background2, 0, "Scenario card");
    const nm = c.split(" · ");
    T(s, nm[0], x + 0.25, 1.64, cw - 0.5, 0.34, { fontSize: 16, bold: true, color: C.text2 });
    T(s, nm[1], x + 0.25, 1.98, cw - 0.5, 0.28, { fontSize: 12, color: C.accent5 });
    miniChart(s, x + 0.12, 2.3, cw - 0.24, 2.08, data[i][0], data[i][1], data[i][2], data[i][3], { showTitle: true, title: L.s5.sub, titleFontSize: 10, titleColor: HX.accent5 });
    chip(s, L.s5.chips[i], x + 0.25, 4.45, cw - 0.5, 0.44, VERDICT[i], 12.5);
    T(s, L.s5.texts[i], x + 0.25, 5.02, cw - 0.5, 1.25, { fontSize: 13 });
  });
  T(s, L.s5.caption, M, 6.48, CW, 0.3, { fontSize: 11, bold: true, color: C.accent5 });
  s.addNotes(note(4));
}
// ================= 6 Evidence table
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[1] });
  setTitle(s, L.s6.title);
  const base = { fontSize: 12, fontFace: FONT, valign: "middle", align: START, color: C.text1 };
  if (AR) base.rtlMode = true;
  const cell = (t, o) => ({ text: t, options: Object.assign({}, base, o || {}) });
  const ord = (a) => (AR ? a.slice().reverse() : a);
  const rows = [ord(L.s6.head.map((h, j) => cell(h, { bold: true, color: C.background1, fill: { color: j === 0 ? HX.dk2 : VHEX[j - 1] }, fontSize: 13 })))];
  L.s6.rows.forEach((r, ri) => {
    rows.push(ord(r.map((t, j) => {
      if (j === 0) return cell(t, { bold: true, color: C.text2, fill: { color: HX.lt2 } });
      const strong = ri === 0 || ri === 4;
      return cell(t, strong ? { bold: true, color: VERDICT[j - 1] } : {});
    })));
  });
  const colW = ord([2.4, 3.243, 3.243, 3.243]);
  s.addTable(rows, { x: M, y: 1.5, w: CW, colW, rowH: [0.42, 0.5, 1.2, 0.85, 0.45, 0.6, 0.7], border: { type: "solid", color: "D5DBE4", pt: 0.75 }, objectName: "Scenario evidence table" });
  T(s, L.s6.caption, M, 6.48, CW, 0.3, { fontSize: 11, bold: true, color: C.accent5 });
  s.addNotes(note(5));
}
// ================= 7 Agent
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[1] });
  setTitle(s, L.s7.title);
  const bw = 2.1, gap = 0.4;
  const fills = [C.background2, C.accent1, C.background2, C.text2, C.background2];
  L.s7.boxes.forEach((b, i) => {
    const x = M + i * (bw + gap), dark = i === 1 || i === 3;
    card(s, x, 1.55, bw, 1.3, fills[i], 0, "Flow box");
    T(s, b[0], x + 0.12, 1.68, bw - 0.24, 0.4, { fontSize: 14, bold: true, color: dark ? C.background1 : C.text2, center: true });
    T(s, b[1], x + 0.12, 2.1, bw - 0.24, 0.65, { fontSize: 11, color: dark ? C.background1 : C.accent5, center: true });
    if (i < 4) arrow(s, x + bw + 0.05, 2.2, gap - 0.1, HX.accent5);
  });
  const pw = (CW - 0.3) / 2;
  [[L.s7.toolsHead, L.s7.tools, C.accent1], [L.s7.rulesHead, L.s7.rules, C.text2]].forEach((p, i) => {
    const x = M + i * (pw + 0.3);
    card(s, x, 3.1, pw, 3.1, C.background2, 0, "Panel");
    T(s, p[0], x + 0.3, 3.24, pw - 0.6, 0.38, { fontSize: 16, bold: true, color: C.text2 });
    list(s, p[1], x + 0.3, 3.72, pw - 0.6, { fontSize: 12.5, gap: 0.1, dotColor: p[2] });
  });
  T(s, L.s7.foot, M, 6.36, CW, 0.32, { fontSize: 12, color: C.accent5 });
  s.addNotes(note(6));
}
// ================= 8 Interface mockup
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[1] });
  setTitle(s, L.s8.title);
  const x0 = M, y0 = 1.45, fw = CW, fh = 4.95, sb = 1.75;
  s.addShape(pres.shapes.RECTANGLE, { x: x0, y: y0, w: fw, h: fh, fill: { color: C.background2 }, line: { color: "CBD3DF", width: 1 }, objectName: "App frame" });
  s.addShape(pres.shapes.RECTANGLE, { x: mx(x0, sb), y: y0, w: sb, h: fh, fill: { color: C.text2 }, objectName: "Sidebar" });
  T(s, AR ? "وشيج" : "WASHEEJ", x0 + 0.25, y0 + 0.22, sb - 0.5, 0.4, { fontSize: 18, bold: true, color: C.background1 });
  L.s8.nav.forEach((n, i) => {
    const y = y0 + 0.95 + i * 0.5;
    if (i === 2) s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: mx(x0 + 0.15, sb - 0.3), y: y - 0.08, w: sb - 0.3, h: 0.42, rectRadius: 0.06, fill: { color: C.accent1 }, objectName: "Active nav" });
    T(s, n, x0 + 0.3, y, sb - 0.6, 0.3, { fontSize: 12, color: C.background1, bold: i === 2 });
  });
  const mxX = x0 + sb + 0.25, mw = fw - sb - 0.5;
  T(s, L.s8.client, mxX, y0 + 0.2, 4.6, 0.36, { fontSize: 15, bold: true, color: C.text2 });
  chip(s, L.s8.chip, mxX + 4.75, y0 + 0.19, 2.55, 0.38, C.accent4, 11.5);
  T(s, L.s8.conf, mxX + 7.45, y0 + 0.24, mw - 7.45, 0.3, { fontSize: 11.5, color: C.accent5 });
  const panel = (x, y, w, h, head) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: mx(x, w), y, w, h, rectRadius: 0.06, fill: { color: C.background1 }, line: { color: "DDE3EB", width: 0.75 }, objectName: "UI panel" });
    T(s, head, x + 0.18, y + 0.1, w - 0.36, 0.28, { fontSize: 11.5, bold: true, color: C.text2 });
  };
  const r1 = y0 + 0.75, h1 = 2.15, r2 = r1 + h1 + 0.15, h2 = fh - 0.75 - h1 - 0.15 - 0.2;
  const cwid = 5.2, hw = mw - cwid - 0.2;
  panel(mxX, r1, cwid, h1, L.s8.chartTitle);
  miniChart(s, mxX + 0.05, r1 + 0.36, cwid - 0.1, h1 - 0.4, L.s8.series, C_in, C_out, [HX.accent1, HX.accent3], { legendFontSize: 9, valAxisLabelFontSize: 9 });
  panel(mxX + cwid + 0.2, r1, hw, h1, L.s8.hypHead);
  L.s8.hyps.forEach((hy, i) => {
    const hx = mxX + cwid + 0.38, y = r1 + 0.5 + i * 0.52, tw = hw - 0.36;
    T(s, hy[0], hx, y, tw * 0.62, 0.24, { fontSize: 10.5, bold: i === 0, color: C.text1 });
    T(s, hy[1], hx + tw * 0.62, y, tw * 0.38, 0.24, { fontSize: 10, color: VERDICT[[2, 1, 3][i]], align: AR ? "left" : "right" });
    s.addShape(pres.shapes.RECTANGLE, { x: mx(hx, tw), y: y + 0.28, w: tw, h: 0.09, fill: { color: "E6EAF0" }, objectName: "Bar track" });
    s.addShape(pres.shapes.RECTANGLE, { x: mx(hx, tw * hy[2]), y: y + 0.28, w: tw * hy[2], h: 0.09, fill: { color: VERDICT[[2, 1, 3][i]] }, objectName: "Bar fill" });
  });
  const ew = 6.3, aw = mw - ew - 0.2;
  panel(mxX, r2, ew, h2, L.s8.evHead);
  const ecol = (ew - 0.36) / 3, ecolr = [C.accent2, C.accent4, C.accent5];
  L.s8.evCols.forEach((c, i) => {
    const ex = mxX + 0.18 + i * ecol;
    T(s, c, ex, r2 + 0.42, ecol - 0.1, 0.24, { fontSize: 10.5, bold: true, color: ecolr[i] });
    let ey = r2 + 0.7;
    L.s8.ev[i].forEach((e) => { const eh = lines(e, ecol - 0.15, 10) * 0.18 + 0.03; T(s, e, ex, ey, ecol - 0.15, eh, { fontSize: 10 }); ey += eh + 0.07; });
  });
  panel(mxX + ew + 0.2, r2, aw, h2, L.s8.actHead);
  T(s, L.s8.act, mxX + ew + 0.38, r2 + 0.42, aw - 0.36, 0.72, { fontSize: 10.5 });
  const bw = (aw - 0.36 - 0.2) / 3;
  L.s8.btns.forEach((b, i) => {
    const o = { shape: pres.shapes.ROUNDED_RECTANGLE, x: mx(mxX + ew + 0.38 + i * (bw + 0.1), bw), y: r2 + h2 - 0.46, w: bw, h: 0.32, rectRadius: 0.06, fill: { color: i === 0 ? C.accent1 : C.background1 }, line: { color: i === 0 ? HX.accent1 : "B8C2D0", width: 0.75 }, color: i === 0 ? C.background1 : C.text2, bold: true, fontSize: 10, align: "center", valign: "middle", margin: 0, objectName: "Button" };
    if (AR) { o.fontFace = FONT; o.rtlMode = true; }
    s.addText(b, o);
  });
  T(s, L.s8.caption, M, 6.48, CW, 0.3, { fontSize: 11, bold: true, color: C.accent5 });
  s.addNotes(note(7));
}
// ================= 9 Architecture
pres.addSection({ title: L.sections[2] });
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[2] });
  setTitle(s, L.s9.title);
  const bw = 1.3, gap = (CW - 8 * bw) / 7;
  L.s9.boxes.forEach((b, i) => {
    const x = M + i * (bw + gap);
    const fill = i === 7 ? C.text2 : i === 1 ? C.accent2 : C.accent1;
    card(s, x, 1.6, bw, 1.0, fill, i === 7 ? 0 : 86, "Pipeline box");
    T(s, b, x + 0.06, 1.6, bw - 0.12, 1.0, { fontSize: 12, bold: true, color: i === 7 ? C.background1 : C.text2, center: true, valign: "middle" });
    if (i < 7) arrow(s, x + bw + 0.02, 2.1, gap - 0.04, HX.accent5);
  });
  const cw = (CW - 0.6) / 3, cc = [C.accent2, C.accent1, C.accent5];
  L.s9.cols.forEach((c, i) => {
    const x = M + i * (cw + 0.3);
    card(s, x, 2.95, cw, 3.4, C.background2, 0, "Status column");
    chip(s, c[0], x + 0.25, 3.12, cw - 0.5, 0.42, cc[i], 13);
    list(s, c[1], x + 0.25, 3.75, cw - 0.5, { fontSize: 12.5, gap: 0.12, dotColor: cc[i] });
  });
  s.addNotes(note(8));
}
// ================= 10 Validation
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[2] });
  setTitle(s, L.s10.title);
  const pw = (CW - 0.3) / 2;
  card(s, M, 1.5, pw, 3.0, C.background2, 0, "Limits panel");
  T(s, L.s10.limHead, M + 0.3, 1.66, pw - 0.6, 0.38, { fontSize: 16, bold: true, color: C.text2 });
  list(s, L.s10.lims, M + 0.3, 2.16, pw - 0.6, { fontSize: 14, gap: 0.12, dotColor: C.accent4 });
  const x2 = M + pw + 0.3;
  card(s, x2, 1.5, pw, 3.0, C.background2, 0, "Test panel");
  T(s, L.s10.testHead, x2 + 0.3, 1.66, pw - 0.6, 0.38, { fontSize: 16, bold: true, color: C.text2 });
  let y = 2.16;
  L.s10.tests.forEach((t, i) => {
    num(s, i + 1, x2 + 0.3, y, 0.36, C.accent1);
    const h = lines(t, pw - 1.2, 14) * 0.25 + 0.05;
    T(s, t, x2 + 0.8, y + 0.03, pw - 1.2, h, { fontSize: 14 });
    y += Math.max(0.5, h + 0.12);
  });
  card(s, M, 4.7, pw, 1.7, C.accent3, 90, "First result");
  T(s, L.s10.firstHead, M + 0.3, 4.82, pw - 0.6, 0.34, { fontSize: 14, bold: true, color: C.accent3 });
  T(s, L.s10.first, M + 0.3, 5.2, pw - 0.6, 1.15, { fontSize: 12.5 });
  card(s, x2, 4.7, pw, 1.7, C.accent2, 90, "Strengthen");
  T(s, L.s10.strongHead, x2 + 0.3, 4.82, pw - 0.6, 0.34, { fontSize: 14, bold: true, color: C.accent2 });
  T(s, L.s10.strong, x2 + 0.3, 5.2, pw - 0.6, 1.15, { fontSize: 14 });
  s.addNotes(note(9));
}
// ================= 11 Differentiation
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: L.sections[2] });
  setTitle(s, L.s11.title);
  const base = { fontSize: 11.5, fontFace: FONT, valign: "middle", align: "center", color: C.text1 };
  if (AR) base.rtlMode = true;
  const cell = (t, o) => ({ text: t, options: Object.assign({}, base, o || {}) });
  const ord = (a) => (AR ? a.slice().reverse() : a);
  const markColor = (m) => (m === "—" ? C.accent5 : m === L.s11.rows[4][1][0] ? C.accent2 : C.accent3);
  const rows = [ord([cell("", { fill: { color: HX.dk2 } })].concat(L.s11.cols.map((c) => cell(c, { bold: true, color: C.background1, fill: { color: HX.dk2 }, fontSize: 11 }))))];
  L.s11.rows.forEach((r, ri) => {
    const hi = ri === 4;
    rows.push(ord([cell(r[0], { bold: true, align: START, color: C.text2, fill: { color: hi ? HX.accent6 : HX.lt2 } })].concat(r[1].map((m) => cell(m, { bold: m !== "—", color: markColor(m), fill: { color: hi ? HX.accent6 : HX.lt1 } })))));
  });
  const colW = ord([2.6].concat(Array(6).fill((CW - 2.6) / 6)));
  s.addTable(rows, { x: M, y: 1.5, w: CW, colW, rowH: [0.5, 0.46, 0.46, 0.46, 0.46, 0.5], border: { type: "solid", color: "D5DBE4", pt: 0.75 }, objectName: "Comparison table" });
  card(s, M, 4.55, CW, 1.5, C.background2, 0, "Fit panel");
  T(s, L.s11.fitHead, M + 0.3, 4.72, 2.5, 1.1, { fontSize: 15, bold: true, color: C.text2 });
  const fcw = (CW - 3.3) / 2;
  list(s, L.s11.fit.slice(0, 2), M + 3.0, 4.74, fcw - 0.2, { fontSize: 12.5, gap: 0.16 });
  list(s, L.s11.fit.slice(2), M + 3.0 + fcw, 4.74, fcw - 0.2, { fontSize: 12.5, gap: 0.16 });
  T(s, L.s11.foot, M, 6.22, CW, 0.5, { fontSize: 12, color: C.accent5 });
  s.addNotes(note(10));
}
// ================= 12 Join
pres.addSection({ title: L.sections[3] });
{
  const s = pres.addSlide({ masterName: "CLOSING", sectionTitle: L.sections[3] });
  setTitle(s, L.s12.title);
  const cw = 2.85, gap = 0.24;
  L.s12.roles.forEach((r, i) => {
    const x = M + i * (cw + gap);
    card(s, x, 1.55, cw, 2.75, C.background1, 92, "Role card");
    num(s, i + 1, x + 0.25, 1.78, 0.46, C.accent1);
    T(s, r[0], x + 0.25, 2.4, cw - 0.5, 0.72, { fontSize: 16, bold: true, color: C.background1 });
    T(s, r[1], x + 0.25, 3.12, cw - 0.5, 1.1, { fontSize: 13, color: C.accent6 });
  });
  const tw = CW / 5;
  s.addShape(pres.shapes.LINE, { x: M + 0.2, y: 4.98, w: CW - 0.4, h: 0, line: { color: HX.accent6, width: 1 }, objectName: "Timeline" });
  L.s12.timeline.forEach((t, i) => {
    const x = M + i * tw;
    s.addShape(pres.shapes.OVAL, { x: mx(x + tw / 2 - 0.09, 0.18), y: 4.89, w: 0.18, h: 0.18, fill: { color: C.accent1 }, line: { color: HX.lt1, width: 1 }, objectName: "Milestone" });
    T(s, t[0], x, 5.2, tw, 0.34, { fontSize: AR ? 14 : 15, bold: true, color: C.background1, center: true });
    T(s, t[1], x, 5.56, tw, 0.32, { fontSize: 12, color: C.accent6, center: true });
  });
  T(s, L.s12.caption, M, 6.3, CW, 0.5, { fontSize: 12, color: C.accent6 });
  s.addNotes(note(11));
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error("BUILD FAILED:", e.message); process.exit(1); });

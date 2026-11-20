// WASHEEJ — Data foundation team meeting, short version (9 slides, 16:9 wide).
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const { applyTheme } = require("C:/Users/falgh/AppData/Local/Claude-Data/anthropicpbc.claude_fnn82j28hfe8t/local-agent-mode-sessions/skills-plugin/cb9452b8-2e2d-474b-88ce-cebaa0285265/efd40937-081a-4fbd-b886-a8f9e5617bde/skills/pptx/scripts/apply_theme.js");

const REPO = "C:/Users/falgh/Washeej/WASHEEJ_HANDOVER";
const OUT = path.join(REPO, "deliverables/team_meeting/WASHEEJ_Data_Foundation_Team_Meeting.pptx");
const D = JSON.parse(fs.readFileSync(path.join(REPO, "deliverables/team_meeting/visuals/chart_data.json"), "utf8"));

const INK = "0F172A", NAVY = "0B1F3A", WHITE = "FFFFFF", PANEL = "F3F5F8", LINE = "DCE2EA";
const BLUE = "2F6FDE", TEAL = "0E9384", AMBER = "B86E00", RED = "C0392B", SLATE = "5B6B80", GOLD = "C9A227";
const ICE = "C9D6EA", MUTED = "64748B", FONT = "Arial";
const THEME = { name: "WASHEEJ Navy", headFontFace: FONT, bodyFontFace: FONT,
  colors: { dk1: INK, lt1: WHITE, dk2: NAVY, lt2: PANEL, accent1: BLUE, accent2: TEAL, accent3: AMBER, accent4: RED,
            accent5: SLATE, accent6: GOLD, hlink: BLUE, folHlink: SLATE } };

const W = 13.333, M = 0.6, CW = W - 2 * M;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.author = "WASHEEJ team";
pres.title = "WASHEEJ data foundation working session";

pres.defineSlideMaster({
  title: "CONTENT", background: { color: WHITE },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.72, w: CW, h: 0.75, fontFace: FONT, fontSize: 30,
      bold: true, color: NAVY, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "WASHEEJ  ·  Data foundation working session  ·  Internal", options: { x: M, y: 7.05, w: 8, h: 0.3, fontFace: FONT, fontSize: 10, color: SLATE, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.05, w: 0.6, h: 0.3, fontFace: FONT, fontSize: 10, color: SLATE, align: "right" },
});
pres.defineSlideMaster({ title: "DARK", background: { color: NAVY }, objects: [] });

const T = (o) => Object.assign({ isTextBox: true, fontFace: FONT, margin: 0, valign: "top", color: INK }, o);
const KICK = { done: ["STAGE 1 · COMPLETED", TEAL], finding: ["STAGE 1 · FINDING", BLUE], why: ["WHY IT MATTERS", BLUE],
  disc: ["FOR TEAM DISCUSSION", AMBER], next: ["NEXT STAGE · NOT YET STARTED", SLATE], data: ["DATA EVIDENCE", TEAL], illus: ["WORKED EXAMPLE", AMBER] };
function content(section, kick, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  const [k, c] = KICK[kick];
  s.addText(k, T({ x: M, y: 0.38, w: 6, h: 0.28, fontSize: 11, bold: true, color: c, charSpacing: 1 }));
  s.addText(title, { placeholder: "title" });
  return s;
}
const PILL = { REAL: [TEAL, "REAL · public aggregate"], SYNTHETIC: [BLUE, "SYNTHETIC · fictional companies"], ILLUSTRATIVE: [AMBER, "ILLUSTRATIVE · hypothetical"] };
function pill(s, kind, x, y, w) {
  const [c, t] = PILL[kind]; w = w || 2.7;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.28, fill: { color: WHITE }, line: { color: c, width: 1 }, rectRadius: 0.14 });
  s.addText(t, T({ x, y: y + 0.01, w, h: 0.26, fontSize: 10, bold: true, color: c, align: "center", valign: "middle" }));
}
const card = (s, x, y, w, h, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill || PANEL }, line: { color: fill || PANEL }, rectRadius: 0.08 });
function badge(s, x, y, n, c, d = 0.42) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: c }, line: { color: c } });
  s.addText(String(n), T({ x, y, w: d, h: d, fontSize: 14, bold: true, color: WHITE, align: "center", valign: "middle" }));
}
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const lab = (iso) => { const [y, m] = iso.split("-"); return `${MON[+m - 1]} ${y.slice(2)}`; };
const chartBase = (extra) => Object.assign({ catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
  catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, valGridLine: { color: "E5E9F0", size: 0.5 }, catGridLine: { style: "none" },
  catAxisLineShow: false, valAxisLineShow: false, legendFontSize: 11, legendFontFace: FONT, legendColor: INK,
  titleFontFace: FONT, titleFontSize: 13, titleColor: INK }, extra);

// 1 · Title -------------------------------------------------------------------------------------
pres.addSection({ title: "Opening" });
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
  s.addText([{ text: "WASHEEJ ", options: { color: WHITE, bold: true } }, { text: "| ", options: { color: BLUE, bold: true } },
    { text: "وشيج", options: { color: WHITE, bold: true } }], T({ x: M, y: 0.6, w: 5, h: 0.45, fontSize: 18 }));
  s.addText("Data foundation\nworking session", T({ x: M, y: 1.55, w: 9, h: 1.9, fontSize: 48, bold: true, color: WHITE }));
  s.addText("What we found, what we propose, and what we need to decide together", T({ x: M, y: 3.55, w: 10, h: 0.5, fontSize: 20, color: ICE }));
  s.addText("Faisal · Ahmed · Randa · Dana   ·   November 2026", T({ x: M, y: 4.2, w: 10, h: 0.35, fontSize: 14, color: ICE }));
  const plan = [["Where we are", "6 min"], ["Blueprint and data", "12 min"], ["Scenarios — discussion", "12 min"], ["Next steps and owners", "5 min"]];
  const pw = (CW - 3 * 0.25) / 4;
  plan.forEach(([a, b], i) => {
    const x = M + i * (pw + 0.25);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.45, w: pw, h: 1.0, fill: { color: "142C4F" }, line: { color: "1E3A63" }, rectRadius: 0.08 });
    badge(s, x + 0.22, 5.74, i + 1, BLUE);
    s.addText(a, T({ x: x + 0.8, y: 5.66, w: pw - 0.9, h: 0.32, fontSize: 15, bold: true, color: WHITE }));
    s.addText(b, T({ x: x + 0.8, y: 5.98, w: pw - 0.9, h: 0.28, fontSize: 12, color: ICE }));
  });
  s.addText("About 35 minutes · a working session, not a pitch", T({ x: M, y: 5.05, w: 8, h: 0.3, fontSize: 12, color: ICE }));
  s.addNotes(`(1 min) This is a working session. Faisal and Ahmed did the groundwork on the data; we want to show it, hear where you disagree, and leave with decisions and owners. Most of the time is for the scenario discussion. Ground rule: anything synthetic is labelled synthetic — nothing here is STC Bank data or STC performance.`);
}

// 2 · Stage 1 + finding ---------------------------------------------------------------------------
pres.addSection({ title: "Where we are" });
{
  const s = content("Where we are", "finding", "Stage 1 is done — and it showed we detect decline late");
  s.addText("What we did", T({ x: M, y: 1.7, w: 5.6, h: 0.35, fontSize: 16, bold: true, color: NAVY }));
  const did = [["F", BLUE, "Faisal", "Audited the built system (all 7 stages), designed the target data structure, reviewed 10 data sources"],
    ["A", TEAL, "Ahmed", "Grew STC's 5 categories into a category guide, then 19 categories with a worked example"],
    ["+", AMBER, "Together", "The Program Blueprint: 24 categories, 21 indicators, 8 screens, 42 records"]];
  did.forEach(([b, c, n, t], i) => {
    const y = 2.2 + i * 1.15;
    badge(s, M, y + 0.03, b, c);
    s.addText(n, T({ x: M + 0.6, y, w: 5, h: 0.3, fontSize: 15, bold: true }));
    s.addText(t, T({ x: M + 0.6, y: y + 0.33, w: 5, h: 0.65, fontSize: 13 }));
  });
  s.addText("Findings and proposals only — nothing rebuilt yet.", T({ x: M, y: 5.75, w: 5.6, h: 0.4, fontSize: 14, italic: true, color: SLATE }));
  // finding
  const rx = 6.85, rw = W - M - rx;
  card(s, rx, 1.65, rw, 5.2);
  pill(s, "SYNTHETIC", rx + rw - 3.0, 1.82, 2.8);
  s.addText("Declining customers flagged, by days after the change started", T({ x: rx + 0.3, y: 1.82, w: rw - 3.4, h: 0.6, fontSize: 13, bold: true }));
  s.addChart(pres.charts.BAR, [{ name: "Flagged", labels: ["≤ 30 days", "≤ 60 days", "≤ 90 days"], values: [1, 31, 59] }],
    chartBase({ x: rx + 0.2, y: 2.5, w: rw - 0.4, h: 3.0, barDir: "col", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd",
      dataLabelFormatCode: '0"%"', dataLabelColor: INK, dataLabelFontSize: 16, dataLabelFontBold: true, valAxisMaxVal: 100, valAxisMinVal: 0,
      valAxisHidden: true, valGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 70, catAxisLabelColor: INK, catAxisLabelFontSize: 13 }));
  s.addText("Why: in our current synthetic data every decline starts as a visible drop — there is no early-warning stage to find.",
    T({ x: rx + 0.3, y: 5.7, w: rw - 0.6, h: 0.9, fontSize: 14, bold: true, color: AMBER }));
  s.addNotes(`(5 min) Left: what Stage 1 covered. Faisal audited the system — all seven stages are built and run offline — designed the target data structure and reviewed the data sources. Ahmed turned STC's five categories into a guide and then 19 categories with a worked example. Together that became the Program Blueprint.
Right: the honest finding. On our synthetic benchmark (118 customers that should be flagged), only 1% were caught within 30 days of the change, 31% within 60, 59% within 90 — median about 10 weeks. Reason: our current synthetic data has no early-warning stage; every decline starts as a drop. That is why the data foundation is the priority. Synthetic results, not STC performance.`);
}

// 3 · Blueprint ----------------------------------------------------------------------------------
pres.addSection({ title: "Blueprint and data" });
{
  const s = content("Blueprint and data", "done", "From STC's five categories to a full relationship blueprint");
  const cols = [["5", "STC starting point", "Account name, local transfers, payroll, internal transfers, POS", SLATE],
    ["16", "Ahmed's category guide", "Adds balance, e-commerce, usual payers, bulk payments, fees, service quality, complaints, context", TEAL],
    ["19", "Guide + worked example", "Adds company changes, why the alert fired, data completeness — and two companies read signal by signal", BLUE],
    ["24 · 21 · 8 · 42", "Program Blueprint", "Categories · indicators · screens · records, plus the case lifecycle", NAVY]];
  const cw = (CW - 3 * 0.35) / 4;
  cols.forEach(([n, h, b, c], i) => {
    const x = M + i * (cw + 0.35), y = 1.75;
    card(s, x, y, cw, 3.9);
    s.addText(n, T({ x: x + 0.25, y: y + 0.25, w: cw - 0.5, h: 0.8, fontSize: i === 3 ? 24 : 44, bold: true, color: c, valign: "middle" }));
    s.addText(h, T({ x: x + 0.25, y: y + 1.15, w: cw - 0.5, h: 0.7, fontSize: 16, bold: true, color: NAVY }));
    s.addText(b, T({ x: x + 0.25, y: y + 1.95, w: cw - 0.5, h: 2.0, fontSize: 14 }));
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + cw + 0.06, y: y + 0.5, w: 0.23, h: 0.3, fill: { color: LINE }, line: { color: LINE } });
  });
  card(s, M, 5.95, CW, 0.75, "EEF3FB");
  s.addText("Why more than transactions: a 40% POS drop alone proves nothing. Only the other signals tell a channel shift, a season or a problem apart from a real decline.",
    T({ x: M + 0.25, y: 5.95, w: CW - 0.5, h: 0.75, fontSize: 14, bold: true, color: NAVY, valign: "middle" }));
  s.addNotes(`(3 min, Ahmed can present) The challenge owner gave us five categories and said we can add, remove and innovate. Ahmed turned them into a guide — what each means, why it helps, where we use it — then 19 categories with a worked example. That became the Program Blueprint: 24 categories, 21 indicators, 8 screens, 42 records.
Key idea at the bottom: transactions alone can't explain a change. 'Account name' also moved out of the transaction list — it identifies the company and its accounts.
(Confirm with Ahmed that ahm.xlsx is his 16-category version.)`);
}

// 4 · Company A vs B -----------------------------------------------------------------------------
{
  const s = content("Blueprint and data", "illus", "Same POS drop, different story");
  pill(s, "ILLUSTRATIVE", W - M - 2.7, 0.36);
  s.addChart(pres.charts.BAR, [
    { name: "POS (branches)", labels: ["Company A", "Company B"], values: [550, 550] },
    { name: "E-commerce via STC", labels: ["Company A", "Company B"], values: [450, 100] }],
    chartBase({ x: M, y: 1.65, w: 4.2, h: 4.9, barDir: "col", barGrouping: "stacked", chartColors: [NAVY, BLUE], showValue: true,
      dataLabelPosition: "ctr", dataLabelColor: WHITE, dataLabelFontSize: 13, dataLabelFontBold: true, valAxisMaxVal: 1100, valAxisMinVal: 0,
      showLegend: true, legendPos: "b", showTitle: true, title: "Monthly collections, thousand SAR (usual 1,000)", barGapWidthPct: 55, valAxisLabelFormatCode: "#,##0",
      catAxisLabelColor: INK, catAxisLabelFontSize: 13 }));
  const cols = [["Company A", TEAL, "Channel shift inside STC → routine monitoring", ["Total collections normal (gap 0%)", "All 12 usual payers paid", "Settlements on time"]],
    ["Company B", RED, "High priority → RM investigates before concluding", ["Total down 35%, second month", "Only 9 of 15 usual payers paid", "6 of 10 settlements late; complaints open"]]];
  const cw = (W - M - 5.1 - 0.3) / 2;
  cols.forEach(([h, c, r, items], i) => {
    const x = 5.1 + i * (cw + 0.3), y = 1.65;
    card(s, x, y, cw, 4.9);
    s.addText(h, T({ x: x + 0.3, y: y + 0.25, w: cw - 0.6, h: 0.4, fontSize: 20, bold: true, color: c }));
    s.addText(items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })),
      T({ x: x + 0.3, y: y + 0.85, w: cw - 0.6, h: 2.3, fontSize: 15, paraSpaceAfter: 10 }));
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.25, y: y + 3.6, w: cw - 0.5, h: 1.05, fill: { color: WHITE }, line: { color: c, width: 1.5 }, rectRadius: 0.06 });
    s.addText(r, T({ x: x + 0.4, y: y + 3.6, w: cw - 0.8, h: 1.05, fontSize: 15, bold: true, color: c, valign: "middle" }));
  });
  s.addText("Hypothetical companies (Riwaq and Sufra) from Ahmed's 19-category workbook. Even for B, “moved to a competitor” stays a hypothesis until evidence confirms it.",
    T({ x: M, y: 6.6, w: CW, h: 0.4, fontSize: 11, italic: true, color: SLATE }));
  s.addNotes(`(3 min, Ahmed) Two hypothetical companies, same POS drop to 550 thousand. Company A: e-commerce through STC's own gateway filled the gap, payers paid, settlements on time → a channel shift inside the bank, no alert. Company B: e-commerce didn't fill the gap, total down 35% for a second month, a third of usual payers didn't pay, settlements late, complaints → high priority for the RM. Even then WASHEEJ does not say 'moved to a competitor' without evidence. Ask: does this match how an RM reads it?`);
}

// 5 · Data sources -------------------------------------------------------------------------------
{
  const s = content("Blueprint and data", "done", "Ten data sources reviewed — each helps with one part");
  const rows = [["Saudi POS (SAMA via KAPSARC)", "REAL", "Ramadan, Eid and sector patterns", "Individual companies"],
    ["STC Bank public pages and terms", "REAL", "Which products, rails and fees exist", "How customers behave"],
    ["MBD-mini (corporate events)", "REAL", "Timing and regularity of corporate activity", "Whether a customer is leaving"],
    ["Berka and UCI (historical)", "REAL", "Decline base rate (~8%); how regular buyers stop", "Saudi corporate banking"],
    ["LabX synthetic bank (Estonia)", "SYNTHETIC", "Design ideas only", "Saudi or corporate behaviour (no licence)"],
    ["WASHEEJ v1 synthetic ledger", "SYNTHETIC", "Running the full system; benchmark", "Early-warning stages"]];
  const tc = (t) => (t === "REAL" ? TEAL : BLUE);
  const hdr = ["Source", "Type", "Good for", "Can't tell us"].map((h) => ({ text: h, options: { bold: true, color: WHITE, fill: { color: NAVY }, fontSize: 14 } }));
  const data = [hdr].concat(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { fontSize: 14, bold: j < 2, color: j === 1 ? tc(c) : INK,
    fill: { color: i % 2 ? WHITE : PANEL } } }))));
  s.addTable(data, { x: M, y: 1.7, w: CW, colW: [3.6, 1.6, 3.8, 3.13], fontFace: FONT, border: { type: "solid", color: WHITE, pt: 1 },
    margin: [0.08, 0.14, 0.08, 0.14], valign: "middle", rowH: 0.6 });
  s.addText("Our approach: real-data-informed synthetic modelling. No synthetic record comes from a real bank customer.",
    T({ x: M, y: 6.25, w: CW, h: 0.45, fontSize: 15, bold: true, color: NAVY }));
  s.addNotes(`(2 min) Synthetic data isn't random rows — each source teaches one thing. SAMA POS is real but national totals, great for seasons. STC's pages tell us the real products and rails. MBD-mini is real corporate data but its labels are about buying products, not leaving. Berka gives a realistic decline rate (~8%), UCI how regular buyers repeat or stop. LabX: only the retail part is downloadable, Estonian, no licence — ideas only. Our current ledger runs the whole system but lacks early-warning stages. Licences for SAMA/KAPSARC and Berka are unconfirmed, so the repo stays private.`);
}

// 6 · Data evidence --------------------------------------------------------------------------------
{
  const s = content("Blueprint and data", "data", "What the data shows us");
  const gw = (CW - 0.5) / 2;
  // left: real
  pill(s, "REAL", M, 1.65, 2.4);
  const sc = D.sector_contrast;
  const secs = ["Clothing & Footwear", "Total", "Restaurants & Cafes"];
  const nice = { "Clothing & Footwear": "Clothing", Total: "All sectors", "Restaurants & Cafes": "Restaurants" };
  s.addChart(pres.charts.BAR, [{ name: "Ramadan 2024", labels: secs.map((k) => nice[k]), values: secs.map((k) => sc["2024"][k]) },
    { name: "Ramadan 2025", labels: secs.map((k) => nice[k]), values: secs.map((k) => sc["2025"][k]) }],
    chartBase({ x: M, y: 2.05, w: gw, h: 3.9, barDir: "col", chartColors: [NAVY, BLUE], showValue: true, dataLabelPosition: "outEnd",
      dataLabelFormatCode: '+0"%";-0"%";0', dataLabelColor: INK, dataLabelFontSize: 12, dataLabelFontBold: true, showLegend: true, legendPos: "b",
      showTitle: true, title: "Saudi POS: first 4 Ramadan weeks vs 4 weeks before", valAxisMinVal: -40, valAxisMaxVal: 90, valAxisHidden: true,
      catAxisLabelPos: "low", catAxisLabelColor: INK, catAxisLabelFontSize: 13, barGapWidthPct: 50 }));
  s.addText("Seasons hit sectors in opposite directions — so “down in Ramadan” is not a warning sign by itself.",
    T({ x: M, y: 6.05, w: gw, h: 0.6, fontSize: 13, bold: true, color: NAVY }));
  // right: synthetic
  const rx = M + gw + 0.5;
  pill(s, "SYNTHETIC", rx, 1.65, 2.9);
  const tmp = D.behaviours.temporary, det = D.behaviours.deteriorating;
  s.addChart(pres.charts.LINE, [{ name: "Clinic: temporary dip, then recovery", labels: tmp.labels.map(lab), values: tmp.index },
    { name: "Hotel: gradual deterioration", labels: tmp.labels.map(lab), values: det.index },
    { name: "Usual level", labels: tmp.labels.map(lab), values: tmp.labels.map(() => 100) }],
    chartBase({ x: rx, y: 2.05, w: gw, h: 3.9, chartColors: [AMBER, RED, "AAB4C3"], lineSize: 2.5, lineDataSymbol: "none", showLegend: true, legendPos: "b",
      showTitle: true, title: "Collections as % of each company's usual level", valAxisMinVal: 0, valAxisMaxVal: 200, valAxisMajorUnit: 50, catAxisLabelFrequency: 8 }));
  s.addText("Both drop sharply — only one is a relationship problem. The data must let WASHEEJ tell them apart early.",
    T({ x: rx, y: 6.05, w: gw, h: 0.6, fontSize: 13, bold: true, color: NAVY }));
  s.addNotes(`(2 min) Left is real national data (SAMA via KAPSARC): in the first weeks of Ramadan clothing rises about +71% (2024) and +64% (2025) while restaurants fall about −26% and −20%. A detector that ignores sector and season raises false alerts. These are national totals, not companies.
Right is our synthetic ledger (fictional companies): a clinic with a temporary dip that recovers, and a hotel that slides to a fifth of normal. Both drop sharply at first. Note the hotel's first sign IS the drop — there's no earlier signal in today's data. Stage 2 adds that.`);
}

// 7 · Data quality --------------------------------------------------------------------------------
{
  const s = content("Blueprint and data", "why", "Weak data leads to wrong alerts — the AI can't fix that");
  const cons = [["False alerts", "a season or a channel shift read as decline"], ["Missed early warnings", "only totals tracked, small early changes invisible"],
    ["Wrong RM action", "calling a client about a problem that isn't there"]];
  cons.forEach(([h, b], i) => {
    const y = 1.8 + i * 1.45;
    badge(s, M, y + 0.05, i + 1, i === 2 ? RED : NAVY, 0.5);
    s.addText(h, T({ x: M + 0.75, y, w: 5.1, h: 0.4, fontSize: 18, bold: true }));
    s.addText(b, T({ x: M + 0.75, y: y + 0.45, w: 5.1, h: 0.6, fontSize: 14 }));
  });
  const rx = 6.85, rw = W - M - rx;
  card(s, rx, 1.65, rw, 5.2);
  pill(s, "ILLUSTRATIVE", rx + rw - 2.9, 1.82, 2.7);
  s.addText("Zero, missing and late are not the same", T({ x: rx + 0.3, y: 1.85, w: rw - 3.3, h: 0.6, fontSize: 15, bold: true, color: NAVY }));
  const rowsI = [["Genuine zero", "Shop closed for Eid — data says 0", ["v", "v", "v", "0", "0", "v", "v", "v", "v", "v"], SLATE],
    ["Missing", "No file arrived — value unknown", ["v", "v", "v", "?", "?", "?", "?", "v", "v", "v"], AMBER],
    ["Late", "Data will arrive — today's view incomplete", ["v", "v", "v", "v", "v", "v", "v", "v", "…", "…"], BLUE]];
  rowsI.forEach(([h, d, cells, c], i) => {
    const y = 2.65 + i * 1.08;
    s.addText(h, T({ x: rx + 0.3, y, w: 1.6, h: 0.3, fontSize: 14, bold: true, color: c }));
    s.addText(d, T({ x: rx + 1.9, y, w: rw - 2.2, h: 0.3, fontSize: 12 }));
    cells.forEach((v, k) => {
      const x = rx + 0.3 + k * 0.53;
      const fill = v === "v" ? "D9E6F7" : v === "0" ? "E2E8F0" : v === "?" ? WHITE : "EEF2F7";
      s.addShape(pres.shapes.RECTANGLE, { x, y: y + 0.42, w: 0.45, h: 0.38, fill: { color: fill }, line: { color: v === "?" ? AMBER : "C7D2E0", width: 1, dashType: v === "?" ? "dash" : "solid" } });
      if (v !== "v") s.addText(v, T({ x, y: y + 0.42, w: 0.45, h: 0.38, fontSize: 12, bold: true, color: c, align: "center", valign: "middle" }));
    });
  });
  s.addText("Proposed rule: missing is never zero. Only the signal that depends on it pauses.",
    T({ x: rx + 0.3, y: 5.95, w: rw - 0.6, h: 0.7, fontSize: 14, bold: true, color: AMBER }));
  s.addNotes(`(2 min) A clever AI on top of unrealistic data gives confident wrong answers: false alerts, missed early warnings, and in the end the RM calls a client about a problem that isn't there.
Right: three things a naive chart shows the same way. A genuine zero (closed for Eid), missing data (no file — we don't know), late data (it will arrive). Today our pipeline turns all three into zero. Proposed rule: missing is never zero; only the affected signal pauses.
We have not measured a quality score for any new dataset — none exists yet.`);
}

// 8 · Scenarios -----------------------------------------------------------------------------------
pres.addSection({ title: "Scenarios" });
{
  const s = content("Scenarios", "disc", "Scenarios: what should trigger a warning?");
  const role = { C: ["Should stay quiet", SLATE], F: ["Looks bad, isn't", TEAL], E: ["Warn early", RED], A: ["Say “not sure”", AMBER] };
  const list = [["Healthy, stable customer", "C"], ["Seasonal change (Ramadan, Eid, summer)", "F"], ["Temporary dip, then recovery", "F"],
    ["One product falls, the rest stays healthy", "F"], ["Usual payers stop paying through STC", "E"],
    ["Payroll changes (e.g. one branch stops)", "E"], ["Incomplete or late data", "A"]];
  const lw = 7.1;
  s.addText("Proposed first set (draft — 12 candidates, 7 shown)", T({ x: M, y: 1.6, w: lw, h: 0.35, fontSize: 15, bold: true, color: NAVY }));
  list.forEach(([t, r], i) => {
    const y = 2.05 + i * 0.66;
    card(s, M, y, lw, 0.56);
    s.addText(t, T({ x: M + 0.2, y, w: lw - 2.4, h: 0.56, fontSize: 14, valign: "middle" }));
    const [rt, rc] = role[r];
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M + lw - 2.05, y: y + 0.12, w: 1.9, h: 0.32, fill: { color: WHITE }, line: { color: rc, width: 1 }, rectRadius: 0.16 });
    s.addText(rt, T({ x: M + lw - 2.05, y: y + 0.13, w: 1.9, h: 0.3, fontSize: 11, bold: true, color: rc, align: "center", valign: "middle" }));
  });
  const qx = M + lw + 0.4, qw = W - M - qx;
  card(s, qx, 1.6, qw, 5.25, "FDF3E3");
  s.addText("Decide today", T({ x: qx + 0.3, y: 1.8, w: qw - 0.6, h: 0.4, fontSize: 18, bold: true, color: AMBER }));
  const qs = ["Are these realistic for Saudi companies? What's missing?", "What evidence is enough to call it a warning?",
    "Channel shift or decline: how do we tell?", "When data is incomplete, does WASHEEJ say “not sure” and flag the data?"];
  qs.forEach((q, k) => {
    const y = 2.4 + k * 1.08;
    badge(s, qx + 0.3, y, k + 1, AMBER, 0.38);
    s.addText(q, T({ x: qx + 0.85, y: y - 0.02, w: qw - 1.15, h: 0.95, fontSize: 14 }));
  });
  s.addNotes(`(12 min — the main discussion; Ahmed leads the challenge.)
Seven of the twelve draft scenarios, by what WASHEEJ should do: stay quiet (healthy), recognise things that look bad but aren't (seasons, temporary dips, one product falling — e.g. POS down while STC e-commerce rises), warn early (usual payers stop paying, payroll moving branch by branch), or say 'not sure' when data is incomplete.
Next wave (not shown): growing customer, internal transfers between own accounts, settlement delays, decline across several services, possible move outside the bank where evidence supports it.
Prompts if quiet: (2) two independent signal families weakening, or one strong early signal for two cycles? (3) if the total across STC channels is stable it's a shift; if it falls, possible decline? (4) abstain, flag the data owner, keep other signals running?
Record every answer in the decision log (guide section 9). Per-scenario detail is in the facilitator guide.`);
}

// 9 · Next steps ----------------------------------------------------------------------------------
pres.addSection({ title: "Next steps" });
{
  const s = content("Next steps", "next", "Next: Stage 2 starts after today's decisions");
  const steps = ["Refine the agreed data structure", "Strengthen dataset and scenarios", "Check quality and timing", "Measure: do we warn early enough?",
    "Connect to the existing system", "Test the full RM experience"];
  const sw = (CW - 5 * 0.12) / 6;
  steps.forEach((t, i) => {
    const x = M + i * (sw + 0.12);
    card(s, x, 1.65, sw, 1.0);
    s.addText(`${i + 1}`, T({ x: x + 0.15, y: 1.75, w: 0.4, h: 0.35, fontSize: 16, bold: true, color: BLUE }));
    s.addText(t, T({ x: x + 0.15, y: 2.08, w: sw - 0.25, h: 0.55, fontSize: 12, bold: true }));
  });
  const rows = [["Faisal", "Turn today's decisions into the data structure and interfaces", "Data contract + sample data"],
    ["Ahmed", "Review scenarios; list false alarms and the evidence each warning needs", "Annotated scenario sheet"],
    ["Randa", "Plan validation: data tests, AI output and evidence checks, failure cases", "Test plan + first test cases"],
    ["Dana", "Map the RM journey; design dashboard and alert detail; list needed fields", "Journey map + wireframes"]];
  const nc = [BLUE, TEAL, AMBER, NAVY];
  const hdr = ["Owner", "First task", "Delivers"].map((h) => ({ text: h, options: { bold: true, color: WHITE, fill: { color: NAVY }, fontSize: 14 } }));
  const data = [hdr].concat(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { fontSize: j === 0 ? 15 : 14, bold: j === 0, color: j === 0 ? nc[i] : INK,
    fill: { color: i % 2 ? WHITE : PANEL } } }))));
  s.addTable(data, { x: M, y: 2.95, w: CW, colW: [1.6, 6.9, 3.63], fontFace: FONT, border: { type: "solid", color: WHITE, pt: 1 },
    margin: [0.08, 0.14, 0.08, 0.14], valign: "middle", rowH: [0.45, 0.68, 0.68, 0.68, 0.68] });
  s.addText("Close: read back the decisions, confirm owners, set the next check-in. Technical choices stay with the owners.",
    T({ x: M, y: 6.35, w: CW, h: 0.45, fontSize: 14, bold: true, color: NAVY }));
  s.addNotes(`(5 min) Stage 2 only starts after today's agreement. Six high-level steps; the existing system stays and Stage 2 is measured against it. No technical details today — those stay with the owners and are checked through tests and the benchmark.
Get a yes from each owner: Faisal — data structure, interfaces and a sample data pack so nobody is blocked. Ahmed — the business check on scenarios and evidence. Randa — validation plan; full integration testing once structures are stable. Dana — RM journey and screens; she can start now with the current app.
Close: read back the decision log, confirm owners, set the next check-in, thank everyone.`);
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();

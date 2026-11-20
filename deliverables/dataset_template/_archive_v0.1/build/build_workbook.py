"""Build WASHEEJ_Dataset_Template.xlsx (empty structure + design sheets).

Table sheets hold a header row only (row 1); data is loaded from row 2.
The only pre-filled table sheets are reference catalogues (products, indicators).
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).parent))
import template_content as C  # noqa: E402
from template_spec import LOOKUP_NOTES, LOOKUPS, TABLES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
import os
OUT = Path(os.environ.get("TPL_OUT", ROOT / "WASHEEJ_Dataset_Template.xlsx"))
FLAGS = set(os.environ.get("TPL_OFF", "").split(","))
ER_PNG = ROOT / "WASHEEJ_Dataset_ER_Diagram.png"

FONT = "Arial"
NAVY, BLUE, TEAL, AMBER, RED, SLATE, TEXT, PANEL = "0B1F3A", "2F6FDE", "0E9384", "B86E00", "C0392B", "5B6B80", "0F172A", "F3F5F8"
LAYER_FILL = {"1": BLUE, "2": TEAL, "3": AMBER, "4": NAVY, "5": RED}
REQ_FILL = {"Required": NAVY, "Conditional": "3B5A85", "Optional": "8A97A8"}
thin = Side(style="thin", color="D5DBE3")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="top")
DATA_ROWS = 5000  # rows covered by drop-down validation on table sheets



_orig_cell = None


def _safe_text(ws_cell_method):
    """Wrap Worksheet.cell so strings starting with '=' are stored as text, not formulas."""
    def cell(self, row, column, value=None):
        c_ = ws_cell_method(self, row=row, column=column)
        if value is not None:
            c_.value = value
            if isinstance(value, str) and value.startswith("="):
                c_.data_type = "s"
                c_.quotePrefix = True
        return c_
    return cell


from openpyxl.worksheet.worksheet import Worksheet  # noqa: E402
Worksheet.cell = _safe_text(Worksheet.cell)

wb = Workbook()
wb.remove(wb.active)


def f(bold=False, color=TEXT, size=10, italic=False):
    return Font(name=FONT, bold=bold, color=color, size=size, italic=italic)


def fill(hex_):
    return PatternFill("solid", start_color=hex_, end_color=hex_)


def header(ws, row, values, color=NAVY, height=30):
    for i, v in enumerate(values, 1):
        cell = ws.cell(row=row, column=i, value=v)
        cell.font = f(True, "FFFFFF")
        cell.fill = fill(color)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
    ws.row_dimensions[row].height = height


def grid(ws, start_row, rows, widths, zebra=True):
    for r, values in enumerate(rows, start_row):
        for c_, v in enumerate(values, 1):
            cell = ws.cell(row=r, column=c_, value=v)
            cell.font = f()
            cell.alignment = WRAP
            cell.border = BORDER
            if zebra and (r - start_row) % 2 == 1:
                cell.fill = fill(PANEL)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = f(True, NAVY, 14)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = f(False, SLATE, 10, italic=True)
    ws.sheet_view.showGridLines = False


def design_sheet(name, ttl, sub, cols, rows, widths, color=NAVY):
    ws = wb.create_sheet(name)
    title(ws, ttl, sub)
    header(ws, 4, cols, color)
    grid(ws, 5, rows, widths)
    ws.freeze_panes = "B5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(cols))}{4 + len(rows)}"
    return ws


n_cols = sum(len(t["cols"]) for t in TABLES)
n_ess = sum(t["scope"] == "essential" for t in TABLES)

# ---------------------------------------------------------------------------
# README
# ---------------------------------------------------------------------------
ws = wb.create_sheet("README")
title(ws, "WASHEEJ  ·  Corporate relationship early-detection dataset template")
ws["A2"] = "وشيج"
ws["A2"].font = f(True, BLUE, 13)
lines = [
    ("Status", "PROPOSAL v0.1, 20 Nov 2026. Draft for team review. NOT a locked schema: Stage 2 (implementation) is not approved."),
    ("What this is", f"An EMPTY dataset template: {len(TABLES)} tables ({n_ess} essential, {len(TABLES) - n_ess} optional) and {n_cols} fields, plus the design sheets that justify them. No customer or transaction records are included."),
    ("Data policy", "All records loaded into this structure must be SYNTHETIC and labelled (customers.data_origin = SYNTHETIC). No real names, IBANs, CR numbers or employee data. Public SAMA aggregates may only go into sector_benchmarks (REAL_PUBLIC_AGGREGATE)."),
    ("Challenge", "STC Bank, AgentX Finance & Business track: 'Early Detection of Corporate Relationship Decline'. Official text is quoted on the Sources_Assumptions sheet (SRC-01)."),
    ("", ""),
    ("HOW TO FILL", ""),
    ("Table sheets", "Sheets named in lower case (customers, accounts ... outcomes) are the tables. Row 1 holds the column names. Load data from ROW 2 down; do not rename or reorder columns. Hover a header to see its definition, type, format and an example."),
    ("Header colours", "Dark navy = Required · mid blue = Conditional (required when its rule applies) · grey = Optional."),
    ("Drop-downs", f"Enum columns have drop-down validation (first {DATA_ROWS} rows) fed by the Lookups sheet. Extend a list on Lookups to allow a new value."),
    ("Examples", "Example values are in Data_Dictionary column 'Example (format only)' and in header comments. They show the FORMAT only and are not records."),
    ("Pre-filled sheets", "products and indicators are reference catalogues (design content), already filled. All other table sheets are empty."),
    ("Hidden tables", "gt_scenarios and gt_scenario_events (red tabs) hold simulated ground truth. Store them in a separate hidden folder. Only evaluation code may read them, after predictions are frozen."),
    ("", ""),
    ("SHEET GUIDE", ""),
    ("Tables_Overview", "Every table: layer, grain, purpose, primary key, essential / optional, who writes it, who reads it."),
    ("ER_Diagram", "Logical entity-relationship diagram and the full foreign-key list."),
    ("Data_Dictionary", "Every field: type, required status, definition, allowed values / format, example, validation, origin (bank source / derived / simulated / system output / hidden truth), components and UI screens using it."),
    ("Lookups", "Allowed values for every enum."),
    ("Validation_Rules", "Cross-table integrity and data-quality rules."),
    ("Classification", "The six proposed RM-facing classifications and when each applies."),
    ("Indicator_Specs", "22 detection indicators: what is measured, against which baseline, needed context, false-positive causes and guards."),
    ("Scenario_Catalogue", "18 scenarios with expected detection, alternative explanation, classification, confidence, evidence, UI and action. Proposed, not approved business definitions."),
    ("Scenario_Indicator_Map", "Which indicators each scenario should move (S), which provide counter-evidence (C) and which are context (X)."),
    ("UI_Field_Mapping", "Every RM screen element and the exact fields that feed it."),
    ("Banking_Categories", "Corporate banking services assessed, why they matter, and the include / exclude decision."),
    ("Evaluation_Plan", "How the synthetic dataset and the detector are evaluated, and what cannot be validated without real bank data."),
    ("Sources_Assumptions", "Sources with links and verification status; assumptions that need confirmation."),
    ("", ""),
    ("FIELD ORIGIN", ""),
    ("Bank source", "A field a bank system would normally hold. In this project its values are SIMULATED by the generator."),
    ("Derived", "Computed from other fields (never entered by hand)."),
    ("Simulated", "Exists only because the data is synthetic (e.g. dataset_id)."),
    ("Reference", "Public or design reference content (calendar, catalogues, SAMA aggregates)."),
    ("System output", "Written by WASHEEJ (DETECT → INVESTIGATE → EXPLAIN → RECOMMEND → MEASURE) or by the RM in the UI."),
    ("Hidden truth", "Simulated ground truth, kept away from detection, agent and UI."),
    ("", ""),
    ("UI SCREENS", "P1 Portfolio overview · P2 Customer profile · P3 Early-warning dashboard · P4 Investigation workspace · P5 Recommendations · P6 Outcome tracking"),
]
for i, (k, v) in enumerate(lines, 3):
    a, b = ws.cell(row=i, column=1, value=k), ws.cell(row=i, column=2, value=v)
    is_section = k and not v
    a.font = f(True, BLUE if is_section else NAVY, 11 if is_section else 10)
    b.font = f()
    b.alignment = WRAP
ws.column_dimensions["A"].width = 24
ws.column_dimensions["B"].width = 130

# ---------------------------------------------------------------------------
# Tables_Overview
# ---------------------------------------------------------------------------
rows = [(t["name"], t["layer"], t["scope"], t["grain"], t["purpose"], t["pk"], len(t["cols"]),
         t["writer"], t["readers"], t["rows_hint"]) for t in TABLES]
design_sheet("Tables_Overview", "Tables overview", "Layers: 1 Reference · 2 Activity · 3 Context & quality · 4 System outputs · 5 Hidden evaluation. Row volumes are estimates for one synthetic split of ≈500 customers × 4 years.",
             ["Table", "Layer", "Scope", "Grain (one row per …)", "Purpose", "Primary key", "Fields", "Written by", "Read by", "Rows (estimate)"],
             rows, [24, 18, 11, 38, 60, 26, 8, 30, 34, 22])

# ---------------------------------------------------------------------------
# ER_Diagram (+ FK list)
# ---------------------------------------------------------------------------
ws = wb.create_sheet("ER_Diagram")
title(ws, "Entity-relationship diagram", "Foreign keys are listed below the picture. Every table with customer_id references customers.customer_id.")
img = XLImage(str(ER_PNG))
scale = 1180 / img.width
img.width, img.height = int(img.width * scale), int(img.height * scale)
if "img" not in FLAGS:
    ws.add_image(img, "A4")
fk_rows = []
for t in TABLES:
    for col in t["cols"]:
        if "FK ->" in col["key"]:
            target = col["key"].split("FK ->")[1].strip()
            fk_rows.append((t["name"], col["name"], target, "many-to-one", col["req"]))
start = 4 + int(img.height / 20) + 3
ws.cell(row=start - 1, column=1, value="Foreign keys").font = f(True, NAVY, 12)
header(ws, start, ["Child table", "Child column", "Parent table.column", "Cardinality", "Required?"])
grid(ws, start + 1, fk_rows, [26, 26, 36, 14, 14])

# ---------------------------------------------------------------------------
# Data_Dictionary
# ---------------------------------------------------------------------------
dd_rows = []
for t in TABLES:
    for i, col in enumerate(t["cols"], 1):
        fmt = col["fmt"]
        allowed = ""
        if fmt.startswith("enum: "):
            lk = fmt[6:]
            allowed = f"Lookups › {lk}: " + ", ".join(LOOKUPS[lk][:12]) + (" …" if len(LOOKUPS[lk]) > 12 else "")
            fmt = "enum"
        dd_rows.append((t["name"], i, col["name"], col["dtype"], col["req"], col["key"], col["definition"],
                        allowed or fmt, col["example"], col["rule"], col["origin"], col["comp"], col["ui"]))
ws = design_sheet("Data_Dictionary", "Data dictionary",
                  "Examples show the FORMAT only (fictional, not records). Types: STRING, INTEGER, DECIMAL(p,s), BOOLEAN, DATE (YYYY-MM-DD), TIMESTAMP (ISO 8601, Asia/Riyadh +03:00), ENUM.",
                  ["Table", "#", "Column", "Type", "Required", "Key", "Definition", "Allowed values / format", "Example (format only)", "Validation rule", "Origin", "Used by component", "UI screen"],
                  dd_rows, [22, 5, 26, 15, 12, 30, 60, 42, 26, 36, 14, 24, 24])
ws.freeze_panes = "D5"

# ---------------------------------------------------------------------------
# Lookups (+ named ranges)
# ---------------------------------------------------------------------------
ws = wb.create_sheet("Lookups")
ws.sheet_view.showGridLines = False
named = {}
for ci, (name, values) in enumerate(LOOKUPS.items(), 1):
    col = get_column_letter(ci)
    h = ws.cell(row=1, column=ci, value=name)
    h.font = f(True, "FFFFFF")
    h.fill = fill(NAVY)
    h.border = BORDER
    for ri, v in enumerate(values, 2):
        cell = ws.cell(row=ri, column=ci, value=v)
        cell.font = f()
        cell.border = BORDER
    ws.column_dimensions[col].width = max(14, min(36, max(len(str(v)) for v in values + [name]) + 2))
    rng = f"Lookups!${col}$2:${col}${len(values) + 1}"
    dn = f"lk_{name}"
    if "names" not in FLAGS:
        wb.defined_names[dn] = DefinedName(dn, attr_text=rng)
    named[name] = dn
    if name in LOOKUP_NOTES:
        h.comment = Comment(LOOKUP_NOTES[name], "WASHEEJ")
ws.freeze_panes = "A2"

# ---------------------------------------------------------------------------
# Other design sheets
# ---------------------------------------------------------------------------
design_sheet("Validation_Rules", "Validation rules", "block = reject the load or build; warn = load and report. Stage: build (generator), ingest (load), derive (feature / output computation).",
             ["Rule", "Table(s)", "Rule", "Severity", "Stage"], C.RULES, [9, 26, 100, 10, 10])

design_sheet("Classification", "Classifications (proposed)", "A warning that triggers investigation is not a confirmed deterioration. Confirmation only comes from outcomes (P6). INCONCLUSIVE is always allowed.",
             ["Classification", "When it applies", "RM alert?", "What the RM sees", "Example scenarios", "Maps to current v1 verdict"],
             C.CLASSIFICATIONS, [20, 70, 22, 34, 30, 24])

design_sheet("Indicator_Specs", "Detection indicators (22)", "Leading / lagging labels are HYPOTHESES to be tested on synthetic data, not findings. Baselines: B1 same period last year · B2 pooled sector × size with Hijri features · B3 customer rolling median ± robust spread · B4 cycle model. No universal % threshold: bands are customer-specific.",
             ["Code", "Indicator", "Family", "Type", "What is measured", "Unit", "Grain (native → monitoring)", "Source fields", "Applicable when", "Compared with (baseline)", "Context needed", "False-positive causes", "Guard against misclassification", "Missing data", "Scenarios"],
             C.INDICATORS, [7, 26, 12, 13, 50, 11, 18, 44, 22, 30, 26, 30, 40, 26, 16])

design_sheet("Scenario_Catalogue", "Scenario catalogue (18): proposed, not approved business definitions",
             "Ground truth lives only in gt_scenarios / gt_scenario_events and is never an input to detection. All parameters are simulation assumptions to be validated by the banking lead.",
             ["Scenario ID", "Scenario name", "Customer profile", "Initial state", "Behavioural changes", "Relevant data", "Expected detection", "Alternative explanation", "Expected classification", "Confidence", "Evidence (supports / contradicts)", "UI presentation", "Recommended action", "Ground truth (hidden)"],
             C.SCENARIOS, [9, 24, 24, 22, 44, 28, 34, 30, 22, 16, 40, 30, 26, 32])

codes = [i[0] for i in C.INDICATORS]
mrows = []
for s in C.SCENARIOS:
    m = C.MATRIX.get(s[0], {})
    mrows.append([s[0], s[1]] + [m.get(code, "") for code in codes])
ws = design_sheet("Scenario_Indicator_Map", "Scenario × indicator map",
                  "S = should move / support the expected classification · C = counter-evidence or compensation (argues against deterioration) · X = context check.",
                  ["Scenario", "Name"] + codes, mrows, [9, 34] + [5.5] * len(codes))
for r in range(5, 5 + len(mrows)):
    for c_ in range(3, 3 + len(codes)):
        cell = ws.cell(row=r, column=c_)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        v = cell.value
        if v == "S":
            cell.fill, cell.font = fill("FCE3E0"), f(True, RED)
        elif v == "C":
            cell.fill, cell.font = fill("DDF3EF"), f(True, TEAL)
        elif v == "X":
            cell.fill, cell.font = fill("FFF1DB"), f(True, AMBER)
ws.cell(row=4 + len(mrows) + 2, column=1, value="Indicator names").font = f(True, NAVY)
for k, ind in enumerate(C.INDICATORS):
    ws.cell(row=4 + len(mrows) + 3 + k, column=1, value=ind[0]).font = f()
    ws.cell(row=4 + len(mrows) + 3 + k, column=2, value=f"{ind[1]} ({ind[3]})").font = f()

design_sheet("UI_Field_Mapping", "UI field mapping", "Every element is backed by fields in this template. Nothing on screen needs data the template does not hold.",
             ["Screen", "UI element", "Fields (table.column)", "Derivation"], C.UI, [26, 32, 70, 50])

design_sheet("Banking_Categories", "Corporate banking categories assessed",
             "STC Bank status: VERIFIED = found on STC Bank's own pages or Corporate Channels terms. Peer-bank services (Al Rajhi, SAB) are context only and are not assumed for STC Bank.",
             ["Category", "What it is in banking operations", "Why its behaviour matters", "Changes that may indicate deterioration", "Other explanations for the same change", "Decision for v1", "STC Bank evidence", "Table(s)"],
             C.CATEGORIES, [28, 36, 40, 36, 32, 20, 32, 26])

design_sheet("Evaluation_Plan", "Dataset quality and evaluation plan",
             "Synthetic results show the system works on data built to our assumptions. They do not show performance on STC Bank customers.",
             ["Area", "Question", "How", "Data", "Caveat"], C.EVALUATION, [24, 44, 60, 30, 36])

ws = design_sheet("Sources_Assumptions", "Sources and assumptions", "Accessed 18–20 Nov 2026. Peer-bank and dataset sources are context; only SRC-01 to SRC-08 describe STC Bank or its challenge.",
                  ["ID", "Source", "Link", "What it supports", "Status"], C.SOURCES, [8, 44, 50, 70, 30])
r0 = 5 + len(C.SOURCES) + 2
ws.cell(row=r0 - 1, column=1, value="Assumptions (need confirmation)").font = f(True, NAVY, 12)
header(ws, r0, ["ID", "Assumption", "Why / basis", "Fields affected"])
grid(ws, r0 + 1, C.ASSUMPTIONS, [8, 44, 50, 70])
q = r0 + 2 + len(C.ASSUMPTIONS) + 1
ws.cell(row=q, column=1, value="Official challenge text (SRC-01, verbatim)").font = f(True, NAVY, 12)
quote = [
    "Overview: A corporate customer can remain on the bank's books while progressively moving its day-to-day financial activity elsewhere. Shifts in payment flows, collections, operating balances, and product usage may signal that the bank is losing its role in the customer's business before the relationship is formally at risk. However, these changes can be difficult to distinguish from normal business seasonality. Without an early understanding of what is changing and why, banks risk intervening only after transaction flows, revenue, and opportunities to deepen the relationship have already moved elsewhere.",
    "Ready for the challenge? Develop an AI-powered solution that helps banks identify early signs of declining corporate customer relationships, with the ability to: Identify Activity Shifts (detect changes in payment flows, collections, operating balances, and product usage); Distinguish Normal Fluctuations (differentiate signs of relationship decline from normal business seasonality); Understand the Changes (identify what is changing in the customer's financial activity and why); Enable Timely Actions (support relevant interventions to retain and grow the corporate banking relationship).",
    "Criteria: Business Impact (potential to improve customer retention); Feasibility & Scalability (ease of implementation and expansion); Innovation & Creativity (originality of the proposed solution); AI Effectiveness (accuracy in detecting relationship decline).",
]
for k, txt in enumerate(quote):
    cell = ws.cell(row=q + 1 + k, column=2, value=txt)
    cell.font = f(italic=True)
    cell.alignment = WRAP
    ws.merge_cells(start_row=q + 1 + k, start_column=2, end_row=q + 1 + k, end_column=4)
    ws.row_dimensions[q + 1 + k].height = 75

# ---------------------------------------------------------------------------
# Table sheets
# ---------------------------------------------------------------------------
FILLED = {
    "products": [list(p) for p in C.PRODUCTS],
    "indicators": [[i[0], i[1], i[2], i[3]] for i in C.INDICATORS],
}
for t in TABLES:
    ws = wb.create_sheet(t["name"])
    ws.sheet_properties.tabColor = LAYER_FILL[t["layer"][0]]
    for ci, col in enumerate(t["cols"], 1):
        cell = ws.cell(row=1, column=ci, value=col["name"])
        cell.font = f(True, "FFFFFF")
        cell.fill = fill(REQ_FILL[col["req"]])
        cell.border = BORDER
        cell.alignment = Alignment(vertical="center")
        note = f"{col['definition']}\n\nType: {col['dtype']} · {col['req']}"
        if col["fmt"]:
            note += f"\nFormat: {col['fmt']}"
        if col["example"]:
            note += f"\nExample (format only): {col['example']}"
        if col["rule"]:
            note += f"\nRule: {col['rule']}"
        if col["key"]:
            note += f"\nKey: {col['key']}"
        cm = Comment(note, "WASHEEJ")
        cm.width, cm.height = 320, 200
        if "comments" not in FLAGS:
            cell.comment = cm
        ws.column_dimensions[get_column_letter(ci)].width = max(14, min(34, len(col["name"]) + 4))
        col_letter = get_column_letter(ci)
        if "dv" in FLAGS:
            pass
        elif col["fmt"].startswith("enum: "):
            dv = DataValidation(type="list", formula1=f"={named[col['fmt'][6:]]}", allow_blank=True,
                                showErrorMessage=True, errorTitle="Not in list",
                                error=f"Use a value from Lookups › {col['fmt'][6:]}")
            ws.add_data_validation(dv)
            dv.add(f"{col_letter}2:{col_letter}{DATA_ROWS}")
        elif col["dtype"] == "BOOLEAN":
            dv = DataValidation(type="list", formula1="=lk_yes_no", allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col_letter}2:{col_letter}{DATA_ROWS}")
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"
    if t["name"] in FILLED:
        for ri, row in enumerate(FILLED[t["name"]], 2):
            for ci, v in enumerate(row, 1):
                c_ = ws.cell(row=ri, column=ci, value=v)
                c_.font = f()
                c_.border = BORDER
        if t["name"] == "indicators":
            ws.column_dimensions["B"].width = 44

wb.active = 0
wb.save(OUT)
print("saved", OUT, "sheets:", len(wb.sheetnames), "tables:", len(TABLES), "fields:", n_cols)

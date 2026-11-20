"""WASHEEJ simple dataset template (v0.2).

Builds WASHEEJ_Dataset.xlsx (empty tables + guide sheets) and WASHEEJ_Dataset_Diagram.png.
PROPOSAL for team review: not a locked schema, Stage 2 not approved. No records included.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
XLSX, PNG = ROOT / "WASHEEJ_Dataset.xlsx", ROOT / "WASHEEJ_Dataset_Diagram.png"

# ---------------------------------------------------------------------------
# Allowed values
# ---------------------------------------------------------------------------
LISTS = {
    "sector": ["restaurants_cafes", "retail_clothing", "grocery", "wholesale", "construction", "logistics",
               "healthcare", "professional_services"],
    "size": ["micro", "small", "medium", "large"],
    "city": ["riyadh", "jeddah", "dammam", "makkah", "madinah", "other"],
    "split": ["dev", "test"],
    "product": ["CURRENT_ACCOUNT", "LOCAL_TRANSFERS", "PAYROLL", "POS", "ECOMMERCE", "SADAD", "INTL_TRANSFERS", "FINANCING"],
    "product_status": ["active", "closed"],
    "account_type": ["operating", "collection", "payroll"],
    "direction": ["in", "out"],
    "category": ["customer_payment", "card_settlement", "supplier_payment", "payroll", "bill_payment",
                 "internal_transfer", "other"],
    "channel": ["instant_local", "rtgs_local", "internal", "swift", "sadad", "card"],
    "counterparty_bank": ["same_bank", "other_bank"],
    "is_own_account": ["yes", "no", "unknown"],
    "txn_status": ["completed", "rejected", "reversed"],
    "sales_channel": ["pos", "online"],
    "event": ["none", "ramadan", "eid_al_fitr", "eid_al_adha", "national_day", "founding_day"],
    "source": ["transactions", "card_sales_daily", "daily_balances", "all"],
    "gap_type": ["missing", "late"],
    "scenario": ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"],
    "outcome": ["none", "product_moved", "relationship_moved", "business_shrank", "recovered"],
    "label": ["healthy", "normal_change", "watch", "early_warning", "inconclusive"],
    "reason": ["none", "seasonal", "channel_shift", "business_shrinking", "temporary_dip", "product_loss",
               "relationship_drift", "data_gap", "short_history"],
    "confidence": ["low", "medium", "high"],
    "priority": ["high", "medium", "low"],
    "action": ["no_action", "monitor", "rm_check_in_call", "product_review", "relationship_review", "fix_data_feed"],
    "rm_decision": ["pending", "accepted", "rejected"],
    "result": ["open", "confirmed", "false_alarm", "recovered"],
    "yes_no": ["TRUE", "FALSE"],
}

# ---------------------------------------------------------------------------
# Tables: (name, kind, one-row-per, purpose, [fields])
# field = (name, type, required, meaning, list_or_format, example)
# ---------------------------------------------------------------------------
R, O = "Required", "Optional"
TABLES = [
    ("customers", "input", "company",
     "Who the company is. Sector and size give the right seasonal pattern and peer group.",
     [("customer_id", "text", R, "Unique fictional ID.", "CUS-0001", "CUS-0042"),
      ("company_name", "text", R, "Fictional name. Never a real company.", "text", "Riwaq Trading (fictional)"),
      ("sector", "list", R, "Business sector.", "sector", "restaurants_cafes"),
      ("size", "list", R, "Company size.", "size", "small"),
      ("city", "list", R, "Head-office city.", "city", "riyadh"),
      ("n_branches", "number", R, "Number of outlets or branches.", ">= 1", "3"),
      ("customer_since", "date", R, "Start of the banking relationship.", "YYYY-MM-DD", "2021-09-14"),
      ("rm_id", "text", R, "Relationship manager.", "RM-01", "RM-04"),
      ("split", "list", R, "dev = build and tune on it; test = score once at the end.", "split", "dev"),
      ("data_origin", "text", R, "Always SYNTHETIC.", "SYNTHETIC", "SYNTHETIC")]),
    ("customer_products", "input", "customer × product",
     "Which products each company actually uses and since when, so nobody is flagged for a product they never had.",
     [("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("product", "list", R, "Product.", "product", "PAYROLL"),
      ("start_date", "date", R, "First day the product was active.", "YYYY-MM-DD", "2022-01-10"),
      ("end_date", "date", O, "Last day (empty while active).", "YYYY-MM-DD", ""),
      ("status", "list", R, "Current status.", "product_status", "active")]),
    ("transactions", "input", "money movement",
     "Every transfer and payment in or out: customer payments, supplier payments, payroll, bills, internal moves, card settlements.",
     [("txn_id", "text", R, "Unique ID.", "TXN-0000001", "TXN-0004521"),
      ("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("date", "date", R, "Value date.", "YYYY-MM-DD", "2025-03-02"),
      ("account_type", "list", R, "Which of the company's accounts.", "account_type", "operating"),
      ("direction", "list", R, "Money in or out.", "direction", "in"),
      ("category", "list", R, "What the payment is for. card_settlement = card sales paid out (already counted in card_sales_daily, so not counted again as collections).", "category", "customer_payment"),
      ("channel", "list", R, "Payment rail.", "channel", "instant_local"),
      ("counterparty_id", "text", O, "Fictional ID of the other party (empty for card settlements).", "CP-00001", "CP-00318"),
      ("counterparty_bank", "list", O, "Is the other party at this bank or another bank?", "counterparty_bank", "other_bank"),
      ("is_own_account", "list", O, "Is the other account the company's own? 'yes' only when the bank has verified it. Never guessed.", "is_own_account", "no"),
      ("amount_sar", "number", R, "Amount in SAR, always positive.", "> 0", "12500.00"),
      ("employee_count", "number", O, "Payroll only: employees paid in this payroll.", ">= 0", "42"),
      ("status", "list", R, "Only completed rows count as activity.", "txn_status", "completed")]),
    ("card_sales_daily", "input", "terminal × day (or online × day)",
     "Card sales per POS terminal per day, plus online (e-commerce) sales per day. Shows silent terminals and POS-to-online shifts.",
     [("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("date", "date", R, "Sales date.", "YYYY-MM-DD", "2025-03-01"),
      ("sales_channel", "list", R, "pos or online.", "sales_channel", "pos"),
      ("terminal_id", "text", O, "POS terminal (empty for online).", "T-0001", "T-0107"),
      ("branch_id", "text", O, "Outlet the terminal is in.", "B-01", "B-02"),
      ("sales_count", "number", R, "Number of card payments (0 is a real zero).", ">= 0", "86"),
      ("sales_sar", "number", R, "Value of card payments.", ">= 0", "7450.00"),
      ("refunds_sar", "number", R, "Refunds that day.", ">= 0", "120.00")]),
    ("daily_balances", "input", "customer × account type × day",
     "End-of-day balance, for the operating-balance signal.",
     [("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("date", "date", R, "Day.", "YYYY-MM-DD", "2025-03-01"),
      ("account_type", "list", R, "Account.", "account_type", "operating"),
      ("balance_sar", "number", R, "End-of-day balance.", "number", "184220.55")]),
    ("data_gaps", "input", "missing or late data period",
     "Periods when data did not arrive. During a gap, activity is unknown, not zero, so no alert is raised from it.",
     [("customer_id", "text", R, "Company, or ALL.", "CUS-0001 / ALL", "ALL"),
      ("source", "list", R, "Which table is affected.", "source", "card_sales_daily"),
      ("start_date", "date", R, "First day affected.", "YYYY-MM-DD", "2025-02-10"),
      ("end_date", "date", R, "Last day affected.", "YYYY-MM-DD", "2025-02-16"),
      ("gap_type", "list", R, "Missing or arrived late.", "gap_type", "missing")]),
    ("calendar", "reference", "day",
     "Gregorian and Hijri dates with Ramadan, Eid and national days, so seasonal dips are expected, not alarming.",
     [("date", "date", R, "Day.", "YYYY-MM-DD", "2025-03-01"),
      ("week_start", "date", R, "Sunday of that week.", "YYYY-MM-DD", "2025-02-23"),
      ("hijri_month", "number", R, "Hijri month 1–12 (Umm al-Qura).", "1–12", "9"),
      ("event", "list", R, "Seasonal event on that day.", "event", "ramadan"),
      ("is_business_day", "list", R, "FALSE on Friday, Saturday and bank holidays.", "yes_no", "FALSE"),
      ("is_salary_window", "list", R, "TRUE around payday (27th: assumption).", "yes_no", "FALSE")]),
    ("scenarios", "hidden", "company",
     "HIDDEN answer key: what the generator did to each company. Only the evaluation script reads it, never the detector, the AI agent or the screens.",
     [("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("scenario", "list", R, "Scenario code from the Scenario_Guide sheet.", "scenario", "S07"),
      ("severity", "number", R, "How strong, 0–1.", "0–1", "0.6"),
      ("warning_start", "date", O, "When early signs begin (totals still look normal).", "YYYY-MM-DD", "2024-11-03"),
      ("decline_start", "date", O, "When totals start to fall.", "YYYY-MM-DD", "2025-01-12"),
      ("outcome_date", "date", O, "When the activity has moved (or the business shrank).", "YYYY-MM-DD", "2025-04-27"),
      ("outcome", "list", R, "What finally happened.", "outcome", "relationship_moved"),
      ("rm_action_date", "date", O, "S09 only: when the simulated RM call happened.", "YYYY-MM-DD", ""),
      ("expected_label", "list", R, "What WASHEEJ should say.", "label", "early_warning")]),
    ("alerts", "output", "company × assessment date",
     "What WASHEEJ concludes, why, what to do, and what the RM decided. Feeds every screen.",
     [("alert_id", "text", R, "Unique ID.", "AL-00001", "AL-00217"),
      ("customer_id", "text", R, "Company.", "CUS-0001", "CUS-0042"),
      ("alert_date", "date", R, "Date of the assessment (uses only data available by then).", "YYYY-MM-DD", "2025-03-02"),
      ("label", "list", R, "Conclusion.", "label", "early_warning"),
      ("reason", "list", R, "Most likely explanation.", "reason", "relationship_drift"),
      ("confidence", "list", R, "How sure.", "confidence", "medium"),
      ("priority", "list", R, "Queue order.", "priority", "high"),
      ("signals", "text", R, "Signals that fired, comma-separated.", "K2,K4", "K2,K4,K5"),
      ("evidence_for", "text", R, "Facts supporting it. Every number comes from the data, not the AI.", "text", "Payroll paid 31 employees vs usual 42"),
      ("evidence_against", "text", O, "Facts against it.", "text", "Total collections still in normal range"),
      ("missing_info", "text", O, "What we could not check.", "text", ""),
      ("recommended_action", "list", R, "Suggested next step.", "action", "relationship_review"),
      ("rm_decision", "list", R, "RM accepts or rejects.", "rm_decision", "pending"),
      ("rm_note", "text", O, "RM's comment.", "text", ""),
      ("result", "list", R, "What happened afterwards.", "result", "open")]),
]

# ---------------------------------------------------------------------------
# Signals
# (code, name, early?, how it is measured, compared with, what else could cause it, uses)
# ---------------------------------------------------------------------------
SIGNALS = [
    ("K1", "Collections vs normal", "Late", "Customer payments in + card sales, weekly.", "Same weeks last year (Hijri-aligned) and the company's own recent level.", "Ramadan / Eid, sector slowdown, business shrinking.", "transactions, card_sales_daily, calendar"),
    ("K2", "Regular payers still paying", "Early", "Share of the company's regular payers (paid ≥ 3 times) who paid when expected.", "Each payer's own usual gap between payments.", "A client lost by the business; longer payment terms.", "transactions (counterparty_id)"),
    ("K3", "POS terminals active", "Early", "Share of terminals with sales on normal trading days.", "Each terminal's own usual days.", "Branch renovation, terminal swap, holiday closing.", "card_sales_daily"),
    ("K4", "Payroll here", "Early", "Employees paid and payday, per month.", "Last 6 payrolls.", "Real layoffs, seasonal staff, payday policy change.", "transactions (payroll, employee_count)"),
    ("K5", "Money moving to own accounts elsewhere", "Early", "Share of incoming money sent on to the company's own verified accounts at other banks.", "The company's own usual share.", "Group cash pooling, one-off investment.", "transactions (is_own_account = yes, counterparty_bank = other_bank)"),
    ("K6", "Operating balance", "Early", "Average end-of-day operating balance, weekly.", "Same weeks last year and the recent level.", "Big purchase, payday, dividend.", "daily_balances"),
    ("K7", "Supplier payments", "Context", "Supplier payments made from here, monthly.", "Recent level.", "If suppliers fall WITH sales, the business is shrinking; if they fall ALONE, payments may be moving.", "transactions (supplier_payment)"),
    ("K8", "Online vs POS mix", "Context", "Online sales share of card sales.", "Recent mix.", "If POS falls and online rises at this bank, it is a channel shift, not a loss.", "card_sales_daily"),
    ("Gate", "Data complete?", "Check first", "Is any data_gaps row covering the period?", "—", "—", "data_gaps"),
]

RULES = [
    ("1", "Check data: If data is missing for the period, or the company has < 6 months of history → inconclusive. No alert from missing data."),
    ("2", "Explain normal change: Dip matches last year's season (K1 vs calendar) → normal_change / seasonal. POS down but online up (K8) → normal_change / channel_shift. Sales, suppliers and payroll all down together, no money leaving (K7, K4, K5) → normal_change / business_shrinking."),
    ("3", "Count early signals: Early signals K2–K6 that are weak and not explained by step 2."),
    ("4", "Label: One early signal → watch. Two or more from different areas → early_warning. Never say a company moved to another bank unless K5 shows verified own accounts."),
    ("5", "Prioritise: Priority by how much money flows through the company, and how many signals fired."),
]

# (id, name, company, what happens, signals that should fire, expected label / reason, what the RM sees and does)
SCENARIOS = [
    ("S01", "Healthy", "Any company", "Normal noise and seasons only.", "None", "healthy", "Green. No action."),
    ("S02", "Seasonal dip", "Restaurant (Ramadan dip) or clothing shop (Eid peak, then dip)", "Sales fall in the season, recover after.", "K1 only, explained by last year", "normal_change / seasonal", "Chart with Ramadan shading. No action."),
    ("S03", "Temporary dip", "Restaurant with 3 branches", "One branch closes for 2–6 weeks (renovation), then reopens.", "K3 for one branch", "watch / temporary_dip", "Amber. Monitor; closes itself on recovery."),
    ("S04", "Business shrinking", "Small shop", "Sales, supplier payments and payroll all fall together. No money leaving.", "K1, K4, K7 together; K5 flat", "normal_change / business_shrinking", "Business-health check-in call."),
    ("S05", "Channel shift", "Clothing retailer", "POS sales fall, online sales at this bank rise. Total stable.", "K3 down, K8 up", "normal_change / channel_shift", "No action."),
    ("S06", "One product lost", "Construction company", "Payroll moves to another bank (employees paid here drop); everything else normal.", "K4 only, persistent", "early_warning / product_loss", "Product review: payroll service."),
    ("S07", "Relationship drift (main case)", "Medium restaurant group", "Early stage (totals still normal): regular payers slip, money starts moving to own account elsewhere, balance shrinks, one payroll branch missing. Later: collections fall, terminals go quiet.", "K2, K5, K6, K4 early; K1, K3 later", "early_warning / relationship_drift (priority rises as it progresses)", "Relationship review with evidence for and against."),
    ("S08", "Data gap", "Any company", "Card data missing for 1–2 weeks; real sales normal.", "Gate", "inconclusive / data_gap", "Data banner, no RM alert. Fix data feed."),
    ("S09", "Warning, then recovery", "Small clinic", "Early signs as S07, RM calls, behaviour returns to normal within 4–8 weeks.", "K2, K3, then back to normal", "early_warning → healthy", "Alert, RM action, recovery recorded."),
    ("S10", "New customer", "Micro business, joined 2–4 months ago", "Irregular early activity.", "Gate (short history)", "inconclusive / short_history", "Insufficient history. Monitor."),
]

SCREENS = [
    ("Portfolio", "Counts by label; high-priority list; what changed this week", "alerts, customers"),
    ("Customer profile", "Company, products used, 2-year trends of collections, payroll and balance", "customers, customer_products, transactions, card_sales_daily, daily_balances"),
    ("Early warning", "Label, reason, confidence, signals with actual vs normal, season shading", "alerts, calendar, signal calculations"),
    ("Investigation", "Evidence for and against, missing info, drill-down to rows", "alerts + source tables"),
    ("Recommendation", "Suggested action, RM accept / reject, note", "alerts"),
    ("Outcome", "Was it right? Recovered? False alarm?", "alerts.result (+ scenarios in evaluation only)"),
]

# ---------------------------------------------------------------------------
# Diagram
# ---------------------------------------------------------------------------
NAVY, BLUE, TEAL, AMBER, RED, SLATE, TEXT = "#0B1F3A", "#2F6FDE", "#0E9384", "#B86E00", "#C0392B", "#5B6B80", "#0F172A"
KIND = {"input": (TEAL, "Input data (synthetic)"), "reference": (AMBER, "Reference"), "hidden": (RED, "Hidden answer key"),
        "output": (NAVY, "WASHEEJ output")}


def diagram():
    pos = {"customers": (5.0, 6.2), "customer_products": (0.4, 7.6), "transactions": (0.4, 5.6),
           "card_sales_daily": (0.4, 3.6), "daily_balances": (0.4, 1.6), "data_gaps": (9.6, 7.6),
           "calendar": (9.6, 5.6), "scenarios": (9.6, 1.6), "alerts": (5.0, 3.0)}
    W, H = 3.6, 1.25
    fig, ax = plt.subplots(figsize=(14, 8.6), dpi=120)
    ax.set_xlim(0, 13.6); ax.set_ylim(-0.6, 9.6); ax.axis("off")
    ax.text(0.4, 9.25, "WASHEEJ  ·  Simple dataset (9 tables)", fontsize=18, fontweight="bold", color=TEXT, fontfamily="Arial")
    ax.text(0.4, 8.85, "Every table links to customers by customer_id. All records are SYNTHETIC. The red answer key is compared with alerts only during evaluation.", fontsize=11, color=SLATE, fontfamily="Arial")
    T = {t[0]: t for t in TABLES}
    for n, (x, y) in pos.items():
        col, _ = KIND[T[n][1]]
        ax.add_patch(FancyBboxPatch((x, y - H), W, H, boxstyle="round,pad=0.02,rounding_size=0.1", lw=2, ec=col, fc="white", zorder=3))
        ax.add_patch(FancyBboxPatch((x, y - 0.42), W, 0.42, boxstyle="round,pad=0.02,rounding_size=0.1", lw=0, fc=col, zorder=4))
        ax.text(x + 0.12, y - 0.21, n, fontsize=12.5, fontweight="bold", color="white", va="center", zorder=5, fontfamily="Arial")
        ax.text(x + 0.12, y - 0.62, f"one row per {T[n][2]}", fontsize=9.5, color=TEXT, va="center", zorder=5, fontfamily="Arial")
        ax.text(x + 0.12, y - 0.95, f"{len(T[n][4])} fields", fontsize=9.5, color=SLATE, va="center", zorder=5, fontfamily="Arial")

    def arrow(a, b, color="#8A97A8", ls="-", text=None):
        (ax_, ay), (bx, by) = a, b
        ax.add_patch(FancyArrowPatch((ax_, ay), (bx, by), arrowstyle="-|>", mutation_scale=14, lw=1.5, color=color, linestyle=ls, zorder=2))
        if text:
            ax.text((ax_ + bx) / 2 + 0.15, (ay + by) / 2, text, fontsize=9.5, color=color, ha="left", va="center", fontfamily="Arial", bbox=dict(fc="white", ec="none", pad=1))
    cx, cy = pos["customers"]
    for n in ("customer_products", "transactions", "card_sales_daily", "daily_balances"):
        x, y = pos[n]
        arrow((x + W, y - H / 2), (cx, cy - H / 2))
    arrow((pos["data_gaps"][0], pos["data_gaps"][1] - H / 2), (cx + W, cy - H / 2))
    arrow((pos["alerts"][0] + W / 2, pos["alerts"][1]), (cx + W / 2, cy - H), NAVY, text="customer_id")
    arrow((pos["calendar"][0], pos["calendar"][1] - H / 2), (pos["alerts"][0] + W, pos["alerts"][1] - 0.3), AMBER, "--", "joins on date")
    arrow((pos["scenarios"][0], pos["scenarios"][1] - H / 2), (pos["alerts"][0] + W, pos["alerts"][1] - H + 0.1), RED, "--")
    for i, (k, (col, lab)) in enumerate(KIND.items()):
        ax.add_patch(FancyBboxPatch((0.4 + i * 3.25, -0.45), 0.3, 0.3, boxstyle="round,pad=0.01", fc=col, lw=0))
        ax.text(0.85 + i * 3.25, -0.3, lab, fontsize=10.5, color=TEXT, va="center", fontfamily="Arial")
    fig.savefig(PNG, bbox_inches="tight", facecolor="white")


# ---------------------------------------------------------------------------
# Workbook
# ---------------------------------------------------------------------------
FONT = "Arial"
thin = Side(style="thin", color="D5DBE3")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="top")
TAB = {"input": "0E9384", "reference": "B86E00", "hidden": "C0392B", "output": "0B1F3A"}


def font(bold=False, color="0F172A", size=10, italic=False):
    return Font(name=FONT, bold=bold, color=color, size=size, italic=italic)


def put(ws, r, c, v, **kw):
    cell = ws.cell(row=r, column=c)
    cell.value = v
    if isinstance(v, str) and v.startswith("="):  # store as text, never as a formula
        cell.data_type = "s"
    for k, val in kw.items():
        setattr(cell, k, val)
    return cell


def table_block(ws, r0, head, rows, widths, color="0B1F3A"):
    for i, h in enumerate(head, 1):
        put(ws, r0, i, h, font=font(True, "FFFFFF"), fill=PatternFill("solid", start_color=color), border=BORDER, alignment=WRAP)
    for r, row in enumerate(rows, r0 + 1):
        for i, v in enumerate(row, 1):
            put(ws, r, i, v, font=font(), border=BORDER, alignment=WRAP)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    return r0 + len(rows) + 1


def guide_sheet(wb, name, title, sub):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    put(ws, 1, 1, title, font=font(True, "0B1F3A", 14))
    put(ws, 2, 1, sub, font=font(False, "5B6B80", 10, True))
    return ws


def workbook():
    wb = Workbook()
    wb.remove(wb.active)
    n_fields = sum(len(t[4]) for t in TABLES)

    ws = guide_sheet(wb, "README", "WASHEEJ  ·  Simple dataset template", "PROPOSAL v0.2, 20 Nov 2026 · for team review · not locked · Stage 2 not approved")
    put(ws, 3, 1, "وشيج", font=font(True, "2F6FDE", 13))
    rows = [
        ("What", f"9 tables, {n_fields} fields. Empty: no customer or transaction records."),
        ("Story it supports", "A company keeps its accounts but slowly moves payments, payroll and money to another bank. WASHEEJ spots early signs, tells them apart from seasons, channel shifts and a shrinking business, explains why, and suggests an action. The RM decides."),
        ("Data rule", "Everything loaded here is SYNTHETIC and fictional (data_origin = SYNTHETIC). No real names, IBANs or employee data."),
        ("How to fill", "Each table sheet has column names in row 1. Load data from row 2. Hover a header for its meaning and an example. Dropdowns come from the Lists sheet."),
        ("Header colours", "Navy = required · grey = optional."),
        ("Tab colours", "Green = input data · amber = reference · navy = WASHEEJ output · red = hidden answer key (evaluation only)."),
        ("Sheets", "Tables (overview + diagram) · Signals (8 signals + how labels are decided) · Scenario_Guide (10 scenarios) · Dictionary (every field) · Lists (allowed values) · Screens (what each screen reads) · the 9 table sheets."),
    ]
    table_block(ws, 5, ["Item", "Detail"], rows, [20, 120])

    ws = guide_sheet(wb, "Tables", "The 9 tables", "Input data is what a bank would have. The answer key is what the generator did. Alerts are what WASHEEJ says.")
    end = table_block(ws, 4, ["Table", "Type", "One row per", "Why it exists", "Fields"],
                      [(t[0], t[1], t[2], t[3], len(t[4])) for t in TABLES], [22, 12, 30, 90, 8])
    img = XLImage(str(PNG))
    s = 900 / img.width
    img.width, img.height = int(img.width * s), int(img.height * s)
    ws.add_image(img, f"A{end + 2}")

    ws = guide_sheet(wb, "Signals", "8 signals and how a label is decided", "Every signal compares the company with ITS OWN normal (same season last year and recent level), not with a fixed % threshold.")
    end = table_block(ws, 4, ["Code", "Signal", "Early or late", "Measured as", "Compared with", "What else could cause it", "Data"],
                      SIGNALS, [7, 30, 12, 44, 36, 46, 34])
    put(ws, end + 2, 1, "How the label is decided (in this order)", font=font(True, "0B1F3A", 12))
    table_block(ws, end + 3, ["Step", "Rule"], RULES, [7, 30])
    ws.column_dimensions["B"].width = 30
    for r in range(end + 4, end + 4 + len(RULES)):
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=7)
        ws.row_dimensions[r].height = 32

    ws = guide_sheet(wb, "Scenario_Guide", "10 scenarios (proposed, to be checked by our banking lead)",
                     "The answer for each company is stored only in the hidden 'scenarios' table. S07 is the main story; S02–S05 are the look-alikes WASHEEJ must NOT alarm on.")
    table_block(ws, 4, ["ID", "Scenario", "Example company", "What happens", "Signals that should fire", "Expected label / reason", "What the RM sees and does"],
                SCENARIOS, [6, 22, 28, 52, 28, 30, 34])

    dd = [(t[0], f[0], f[1], f[2], f[3], ("list: " + f[4]) if f[1] == "list" else f[4], f[5]) for t in TABLES for f in t[4]]
    ws = guide_sheet(wb, "Dictionary", "Field dictionary", "Examples show the format only; they are not records.")
    table_block(ws, 4, ["Table", "Field", "Type", "Required", "Meaning", "Allowed values / format", "Example"], dd, [20, 20, 9, 10, 70, 24, 30])
    ws.freeze_panes = "C5"

    ws = guide_sheet(wb, "Screens", "What each RM screen reads", "Every screen is fed by these tables; nothing on screen needs data we do not have.")
    table_block(ws, 4, ["Screen", "Shows", "Reads"], SCREENS, [20, 60, 60])

    ws = wb.create_sheet("Lists")
    for c, (name, values) in enumerate(LISTS.items(), 1):
        put(ws, 1, c, name, font=font(True, "FFFFFF"), fill=PatternFill("solid", start_color="0B1F3A"))
        for r, v in enumerate(values, 2):
            put(ws, r, c, v, font=font())
        col = get_column_letter(c)
        ws.column_dimensions[col].width = max(12, max(len(v) for v in values + [name]) + 2)
        wb.defined_names[f"list_{name}"] = DefinedName(f"list_{name}", attr_text=f"Lists!${col}$2:${col}${len(values) + 1}")

    for name, kind, grain, purpose, fields in TABLES:
        ws = wb.create_sheet(name)
        ws.sheet_properties.tabColor = TAB[kind]
        for c, (fname, ftype, req, meaning, fmt, ex) in enumerate(fields, 1):
            cell = put(ws, 1, c, fname, font=font(True, "FFFFFF"), border=BORDER,
                       fill=PatternFill("solid", start_color="0B1F3A" if req == R else "8A97A8"))
            note = f"{meaning}\n\n{req} · {ftype}" + (f"\nAllowed: Lists › {fmt}" if ftype == "list" else f"\nFormat: {fmt}") + (f"\nExample: {ex}" if ex else "")
            cm = Comment(note, "WASHEEJ")
            cm.width, cm.height = 300, 140
            cell.comment = cm
            col = get_column_letter(c)
            ws.column_dimensions[col].width = max(14, len(fname) + 4)
            if ftype == "list":
                dv = DataValidation(type="list", formula1=f"=list_{fmt}", allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(f"{col}2:{col}5000")
        ws.freeze_panes = "A2"

    wb.save(XLSX)
    return n_fields


if __name__ == "__main__":
    for t in TABLES:
        for f in t[4]:
            assert f[1] != "list" or f[4] in LISTS, (t[0], f)
    diagram()
    n = workbook()
    print("saved", XLSX.name, PNG.name, "tables", len(TABLES), "fields", n)

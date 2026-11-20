"""Draw the logical ER diagram of the WASHEEJ dataset template (PNG)."""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

sys.path.insert(0, str(Path(__file__).parent))
from template_spec import TABLES  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "WASHEEJ_Dataset_ER_Diagram.png"

NAVY, BLUE, TEAL, AMBER, RED, SLATE, TEXT = "#0B1F3A", "#2F6FDE", "#0E9384", "#B86E00", "#C0392B", "#5B6B80", "#0F172A"
LAYER_COL = {"1 Reference": BLUE, "2 Activity": TEAL, "3 Context & quality": AMBER,
             "4 System outputs": NAVY, "5 Hidden evaluation": RED}
COLUMNS = {
    "1 Reference": ["customers", "accounts", "counterparties", "terminals", "product_enrollments", "products"],
    "2 Activity": ["transactions", "daily_balances", "payroll_runs", "merchant_activity_daily", "settlements", "facilities"],
    "3 Context & quality": ["calendar", "source_coverage", "context_events", "sector_benchmarks"],
    "4 System outputs": ["indicators", "indicator_values", "assessments", "evidence_items", "recommendations", "outcomes"],
    "5 Hidden evaluation": ["gt_scenarios", "gt_scenario_events"],
}
TITLES = {"1 Reference": "1 · Reference", "2 Activity": "2 · Activity (events)", "3 Context & quality": "3 · Context & data quality",
          "4 System outputs": "4 · System outputs", "5 Hidden evaluation": "5 · Hidden evaluation"}

T = {t["name"]: t for t in TABLES}
W, H, XGAP, Y0, YSTEP = 3.55, 0.95, 4.25, 12.2, 1.75
pos = {}
for ci, (layer, names) in enumerate(COLUMNS.items()):
    for ri, n in enumerate(names):
        pos[n] = (0.4 + ci * XGAP, Y0 - ri * YSTEP)

fig, ax = plt.subplots(figsize=(22, 14), dpi=110)
ax.set_xlim(0, 0.4 + 5 * XGAP)
ax.set_ylim(0.6, 14.4)
ax.axis("off")
fig.patch.set_facecolor("white")

ax.text(0.4, 14.05, "WASHEEJ  ·  Dataset template: logical ER diagram (PROPOSAL v0.1, not locked)",
        fontsize=17, fontweight="bold", color=TEXT, fontfamily="Arial")
ax.text(0.4, 13.62, "Empty structure for SYNTHETIC data. Every table also carries customer_id → customers (lines not drawn). "
        "calendar joins on dates. Hidden (red) tables are read only by evaluation code.",
        fontsize=10.5, color=SLATE, fontfamily="Arial")

for layer, names in COLUMNS.items():
    x = pos[names[0]][0]
    ax.text(x, 13.05, TITLES[layer], fontsize=12.5, fontweight="bold", color=LAYER_COL[layer], fontfamily="Arial")

for n, (x, y) in pos.items():
    t = T[n]
    col = LAYER_COL[t["layer"]]
    face = "#FFFFFF" if t["scope"] == "essential" else "#F3F5F8"
    ls = "-" if t["scope"] == "essential" else (0, (4, 2))
    ax.add_patch(FancyBboxPatch((x, y - H), W, H, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.8, edgecolor=col, facecolor=face, linestyle=ls, zorder=3))
    ax.add_patch(FancyBboxPatch((x, y - 0.34), W, 0.34, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=0, facecolor=col, zorder=4))
    tag = "" if t["scope"] == "essential" else "  (optional)"
    ax.text(x + 0.1, y - 0.17, n + tag, fontsize=10.5, fontweight="bold", color="white", va="center", zorder=5, fontfamily="Arial")
    ax.text(x + 0.1, y - 0.5, "PK " + t["pk"], fontsize=8.6, color=TEXT, va="center", zorder=5, fontfamily="Arial")
    grain = t["grain"].split(" (")[0]
    grain = grain if len(grain) <= 46 else grain[:44] + "…"
    ax.text(x + 0.1, y - 0.76, grain, fontsize=7.8, color=SLATE, va="center", zorder=5, fontfamily="Arial")

# edges from FK declarations (skip customers, products and self references)
edges = set()
for t in TABLES:
    for col in t["cols"]:
        m = re.search(r"FK -> (\w+)\.", col["key"])
        if m:
            parent = m.group(1)
            if parent in ("customers", "products") or parent == t["name"]:
                continue
            edges.add((t["name"], parent, col["name"]))
edges.add(("accounts", "customers", "customer_id"))

def anchor(name, other):
    x, y = pos[name]
    ox, oy = pos[other]
    if abs(ox - x) < 0.1:  # same column: use the right edge
        return (x + W, y - H / 2)
    return (x + W, y - H / 2) if ox > x else (x, y - H / 2)

for child, parent, colname in sorted(edges):
    a, b = anchor(child, parent), anchor(parent, child)
    same_col = abs(pos[child][0] - pos[parent][0]) < 0.1
    dy = abs(pos[child][1] - pos[parent][1]) or 1
    mag = min(0.35, 0.6 / dy)
    rad = (mag if pos[child][1] < pos[parent][1] else -mag) if same_col else 0.08
    hidden = T[child]["layer"].startswith("5")
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, linewidth=1.1,
                                 color=RED if hidden else "#8A97A8", alpha=0.85,
                                 connectionstyle=f"arc3,rad={rad}", zorder=2,
                                 linestyle=(0, (3, 2)) if hidden else "-"))

# legend
lx, ly = 0.4, 1.35
ax.text(lx, ly, "Box: solid = essential, dashed grey = optional.  Arrow: child → parent foreign key (many-to-one).  "
        "Red dashed: hidden ground truth (never visible to detection, agent or UI).",
        fontsize=10, color=TEXT, fontfamily="Arial")
ax.text(lx, ly - 0.42, "Grain rule: raw events at their natural grain (transfer leg, payroll file, terminal-day, settlement, account-day). "
        "Daily / weekly / monthly / yearly views are derived, never stored as separate sources.",
        fontsize=10, color=SLATE, fontfamily="Arial")

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("saved", OUT, len(edges), "edges")

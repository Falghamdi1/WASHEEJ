"""Blind-review pack: independent human check of the synthetic data and of WASHEEJ. SYNTHETIC DATA.

  python -m eval.blind_pack build  [--dataset team_v2_dev] [--label "Pack 2, 25 Dec 2026"] [--exclude-key <key CSV of an earlier pack>]
  python -m eval.blind_pack score  --responses deliverables/phase_c/blind_review/responses

What it is for
  A teammate who did not build the generator (and ideally has seen real corporate accounts) reviews 24 anonymous
  customer histories and answers, for each: is this customer moving away or in trouble, from which month would you
  worry, why, and does it look like a real customer? We then compare their answers with the generator's hidden
  labels and with WASHEEJ's flags. This is the only part of Phase C that can show whether the data looks real to
  someone other than its author. IT HAS NOT BEEN DONE YET: the pack is built; reviewers are needed.

The pack (what reviewers receive: blind_review_pack.html + response_sheet.csv + INSTRUCTIONS in the page)
  24 customers: 8 declining (subtle, medium and strong), 8 harmless look-alikes, 8 ordinary. Shuffled, renamed R01..R24.
  Each card shows sector, size and headcount, eight 24-month charts, the product history and the dated customer
  messages (Arabic, as an RM would see them). It never shows scenario, strength, customer id, company name or any label.
The answer key and the seed (*_DO_NOT_SHARE*, in KEY_DIR) stay with the team, outside Git and outside the pack folder.
The seed is drawn at random: this code is public, so a fixed seed would let anyone rebuild the key.
"""
from __future__ import annotations

import argparse
import html as H
import json
import secrets
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from washeej import config

SECTOR_EN = {"retail": "Retail", "construction": "Construction", "manufacturing": "Manufacturing", "logistics": "Logistics",
             "food_restaurants": "Food and restaurants", "technology": "Technology", "healthcare": "Healthcare",
             "real_estate": "Real estate", "wholesale": "Wholesale trade"}
CHARTS = [("inflow_amount", "Money in (SAR)"), ("avg_balance", "Average balance (SAR)"), ("payroll_employees", "Employees paid through the bank"),
          ("card_sales", "Card sales (SAR)"), ("own_transfer_out_other_banks", "Transfers to own accounts at other banks (SAR)"),
          ("failed_txn_count", "Failed transactions"), ("utilization", "Credit limit used"), ("digital_logins", "Online banking logins")]
CAUSES = ["payroll moved to another bank", "money moving to other banks", "card sales moved elsewhere", "refinanced elsewhere",
          "service problems", "price or fee pressure", "silent withdrawal", "management change", "financial distress",
          "seasonal or calendar", "ordinary business variation", "data problem", "do not know"]
N_DECLINE, N_LOOKALIKE, N_NORMAL = 8, 8, 8
PACK_DIR = config.ROOT / "deliverables" / "phase_c" / "blind_review"
KEY_DIR = config.ROOT / "data" / "processed" / "analysis_results" / "blind_review"      # never in Git
KEY_NAME, SEED_NAME = "answer_key_DO_NOT_SHARE.csv", "seed_DO_NOT_SHARE.txt"


# ================================================================================================ building blocks
def _fmt(v: float) -> str:
    return f"{v / 1e6:.1f}M" if abs(v) >= 1e6 else (f"{v / 1e3:.0f}k" if abs(v) >= 1e4 else f"{v:.0f}" if abs(v) >= 10 else f"{v:.2f}".rstrip("0").rstrip("."))


def sparkline(values, label: str, fmt=_fmt, w: int = 280, h: int = 64) -> str:
    v = np.asarray(values, dtype=float)
    ok = np.isfinite(v)
    lo, hi = (float(v[ok].min()), float(v[ok].max())) if ok.any() else (0.0, 1.0)
    span = hi - lo if hi > lo else 1.0
    pad = 6
    pts = [f"{pad + i * (w - 2 * pad) / max(len(v) - 1, 1):.1f},{h - pad - (x - lo) / span * (h - 2 * pad):.1f}" for i, x in enumerate(v) if np.isfinite(x)]
    return (f'<svg viewBox="0 0 {w} {h + 14}" width="{w}" height="{h + 14}" role="img" aria-label="{H.escape(label)}">'
            f'<text x="0" y="9" font-size="9" fill="#334155">{H.escape(label)}</text>'
            f'<g transform="translate(0,12)"><polyline fill="none" stroke="#0f172a" stroke-width="1.4" points="{" ".join(pts)}"/>'
            f'<text x="{w - 2}" y="9" font-size="8" fill="#6b7a8f" text-anchor="end">{H.escape(fmt(hi))}</text>'
            f'<text x="{w - 2}" y="{h - 1}" font-size="8" fill="#6b7a8f" text-anchor="end">{H.escape(fmt(lo))}</text></g></svg>')


def select(extra: pd.DataFrame, n_decline: int = N_DECLINE, n_lookalike: int = N_LOOKALIKE, n_normal: int = N_NORMAL, seed: int = 1,
           exclude=()) -> list[str]:
    """Stratified, deterministic choice: declines across strengths, look-alikes across distinct mechanisms, plain customers.
    `exclude`: customers an earlier pack already used."""
    extra = extra[~extra.customer_id.isin(list(exclude))]
    rng = np.random.default_rng(seed)
    pick: list[str] = []
    d = extra[extra.group == "decline"]
    per = {"subtle": n_decline // 3, "medium": n_decline // 3, "strong": n_decline - 2 * (n_decline // 3)}
    for st, k in per.items():
        pool = d[d.strength == st]
        pick += list(rng.choice(pool.customer_id.to_numpy(), size=min(k, len(pool)), replace=False))
    lk = extra[extra.group == "lookalike"].sample(frac=1, random_state=seed)
    pick += list(lk.drop_duplicates("scenario_id").customer_id.head(n_lookalike))
    if len([c for c in pick if c in set(lk.customer_id)]) < n_lookalike:
        rest = lk[~lk.customer_id.isin(pick)]
        pick += list(rest.customer_id.head(n_lookalike - len([c for c in pick if c in set(lk.customer_id)])))
    nm = extra[extra.group == "normal"]
    pick += list(rng.choice(nm.customer_id.to_numpy(), size=min(n_normal, len(nm)), replace=False))
    return pick


def review_ids(customer_ids: list[str], seed: int = 3) -> dict[str, str]:
    rng = np.random.default_rng(seed)
    shuffled = list(rng.permutation(customer_ids))
    return {c: f"R{i + 1:02d}" for i, c in enumerate(shuffled)}


def render_card(rid: str, facts: dict, series: dict[str, list[float]], products: list[tuple], events: list[tuple], months) -> str:
    charts = "".join(f'<div class="ch">{sparkline(v, k)}</div>' for k, v in series.items())
    axis = f'<div class="axis">{months[0]:%b %Y} to {months[-1]:%b %Y} ({len(months)} months)</div>'
    prod = "".join(f"<tr><td>{H.escape(p)}</td><td>{o}</td><td>{c or 'active'}</td></tr>" for p, o, c in products)
    ev = "".join(f'<tr><td class="n">{d}</td><td>{H.escape(t)}</td><td dir="rtl" lang="ar" class="ar">{H.escape(x)}</td></tr>' for d, t, x in events) \
        or '<tr><td colspan="3" class="muted">No messages recorded.</td></tr>'
    return (f'<section class="card" id="{rid}"><h2>{rid}</h2><p class="facts">Sector: {H.escape(str(facts["sector"]))} · Size: {H.escape(str(facts["size"]))}'
            f' · Employees: {facts["employees"]}</p>{axis}<div class="grid">{charts}</div>'
            f'<div class="two"><div><h3>Products</h3><table><tr><th>Product</th><th>Opened</th><th>Closed</th></tr>{prod}</table></div>'
            f'<div><h3>Customer messages (last 12 months)</h3><table><tr><th>Date</th><th>Type</th><th>Note</th></tr>{ev}</table></div></div></section>')


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WASHEEJ blind review pack (synthetic data)</title><style>
:root{{--ink:#0f172a;--slate:#5b6b80;--rule:#d9e0ea;--panel:#f3f5f8;--banner:#fff4e0;--bi:#5c3a00;--br:#e8c98e}}
body{{margin:0;font:14px/1.5 "IBM Plex Sans",system-ui,sans-serif;color:var(--ink);background:var(--panel)}}main{{max-width:1040px;margin:0 auto;padding:24px 16px 60px}}
.banner{{background:var(--banner);color:var(--bi);border:1px solid var(--br);border-radius:4px;padding:8px 12px;font-weight:500}}
.card{{background:#fff;border:1px solid var(--rule);border-radius:6px;padding:16px 18px;margin:18px 0;break-inside:avoid}}
h1{{font-size:22px;margin:16px 0 4px}}h2{{font-size:18px;margin:0}}h3{{font-size:13px;margin:10px 0 4px;color:var(--slate)}}
.facts,.axis,.muted{{color:var(--slate);font-size:12px;margin:2px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:8px 14px;margin-top:6px}}
.two{{display:grid;grid-template-columns:1fr 1.6fr;gap:16px}}table{{width:100%;border-collapse:collapse;font-size:12px}}th{{text-align:start;color:var(--slate);border-bottom:1px solid var(--rule);padding:3px 6px}}
td{{border-bottom:1px solid #eef1f6;padding:3px 6px;vertical-align:top}}.n{{white-space:nowrap}}.ar{{font-family:"IBM Plex Sans Arabic",system-ui,sans-serif}}
ol li{{margin:3px 0}}@media(max-width:760px){{.two{{grid-template-columns:1fr}}}}@media print{{body{{background:#fff}}.card{{page-break-inside:avoid}}}}
</style></head><body><main>
<div class="banner">SYNTHETIC DATA. Fictional customers, not STC Bank data. Some are healthy, some are not. You will not be told which.</div>
<h1>Blind review: 24 corporate customers</h1>
<p>You are a relationship manager looking at 24 months of one customer's activity. For each customer R01 to R24, fill one row in
<b>response_sheet.csv</b> (one row per customer, your name in <code>reviewer</code>):</p>
<ol><li><code>is_declining</code>: <b>yes</b> if you think the customer is moving business away from the bank or its business is deteriorating, <b>no</b> if not, <b>unsure</b> if you cannot tell.</li>
<li><code>first_month_you_would_worry</code>: the first month (YYYY-MM) you would have called the customer. Leave blank if "no".</li>
<li><code>main_cause</code>: one of: {causes}.</li>
<li><code>confidence_1_5</code>: 1 = guess, 5 = certain.</li>
<li><code>looks_realistic_1_5</code>: how much this looks like a real corporate customer. 1 = clearly artificial, 5 = could be real. <b>Say what looks artificial in <code>comment</code>.</b></li></ol>
<p>Work alone and do not look anything up. The charts show monthly totals. The messages are what the RM recorded. Return the CSV to the team.</p>
{cards}
</main></body></html>"""


# ================================================================================================ build
def new_seed() -> int:
    return secrets.randbits(32)                                                                 # the largest pandas' sample() accepts


def page(cards: str, label: str = "") -> str:
    """The reviewer's page. The label tells one pack from another: every pack uses R01..R24."""
    h1 = "<h1>Blind review: 24 corporate customers</h1>"
    return PAGE.format(causes="; ".join(CAUSES), cards=cards).replace(h1, h1 + (f'<p class="facts">{H.escape(label)}</p>' if label else ""), 1)


def build(dataset: str, out_dir: Path, key_dir: Path, seed: int | None = None, exclude=(), label: str = "") -> dict:
    if (key_dir / KEY_NAME).exists():
        raise SystemExit(f"{key_dir / KEY_NAME} already exists: a key cannot be rebuilt, so move it away first")
    seed = new_seed() if seed is None else seed
    from eval import benchmark as B
    from washeej.team.context import TeamContext
    d = config.SYNTH / dataset
    ctx = TeamContext.load(dataset)
    extra = pd.read_parquet(d / "hidden" / "v2_extra_hidden.parquet")
    chosen = select(extra, seed=seed, exclude=exclude)
    rid = review_ids(chosen, seed=seed + 2)
    mo = ctx.monthly.sort_values(["customer_id", "month"])
    months = pd.DatetimeIndex(sorted(mo.month.unique()))
    cards, key_rows = [], []
    cases = B.run_washeej(ctx)["full"]
    w_warn = set(cases[cases.concern.isin(B.WARN)].customer_id)
    w_any = set(cases[cases.concern.isin(B.RM)].customer_id)
    first_case = cases[cases.concern.isin(B.RM)].groupby("customer_id").month.min()
    last = months[-1]
    for cid in sorted(chosen, key=lambda c: rid[c]):
        m = mo[mo.customer_id == cid].set_index("month").reindex(months)
        m = m.assign(card_sales=m.pos_volume + m.ecom_volume)
        series = {label: m[col].astype(float).tolist() for col, label in CHARTS}
        cu = ctx.customers.set_index("customer_id").loc[cid]
        sector_code = str(cu.sector)
        prods = [(r.product_code, str(r.open_date)[:10], None if pd.isna(r.close_date) else str(pd.Timestamp(r.close_date).date()))
                 for r in ctx.products[ctx.products.customer_id == cid].itertuples()]
        ev = ctx.events[(ctx.events.customer_id == cid) & (ctx.events.event_date > last - pd.Timedelta(days=365))].sort_values("event_date")
        events = [(str(r.event_date.date()), str(r.event_type_ar), str(r.text_ar)) for r in ev.itertuples()]
        cards.append(render_card(rid[cid], dict(sector=SECTOR_EN.get(sector_code, sector_code), size=str(cu.size_band),
                                                employees=int(cu.employees_count)), series, prods, events, months))
        x = extra[extra.customer_id == cid].iloc[0]
        key_rows.append(dict(review_id=rid[cid], customer_id=cid, scenario_id=x.scenario_id, group=x.group, mechanism=x.mechanism,
                             strength=x.strength, is_declining=bool(x.group == "decline"),
                             onset_month=None if pd.isna(x.onset) else str(x.onset.date()), washeej_warning=cid in w_warn,
                             washeej_any_case=cid in w_any,
                             washeej_first_case_month=None if cid not in first_case.index else str(first_case[cid].date())))
    out_dir.mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "blind_review_pack.html").write_text(page("\n".join(cards), label), encoding="utf-8")
    pd.DataFrame({"reviewer": "", "review_id": sorted(rid.values()), "is_declining": "", "first_month_you_would_worry": "", "main_cause": "",
                  "confidence_1_5": "", "looks_realistic_1_5": "", "comment": ""}).to_csv(out_dir / "response_sheet.csv", index=False, encoding="utf-8-sig")
    key = pd.DataFrame(key_rows)
    key.to_csv(key_dir / KEY_NAME, index=False, encoding="utf-8-sig")
    (key_dir / SEED_NAME).write_text(f"{seed}\n", encoding="utf-8")
    return dict(dataset=dataset, customers=len(chosen), pack=str(out_dir / "blind_review_pack.html"), key=str(key_dir / KEY_NAME),
                groups=key.group.value_counts().to_dict())


# ================================================================================================ score
def _cohen_kappa(a: list, b: list) -> float | None:
    a, b = np.array(a), np.array(b)
    if len(a) == 0:
        return None
    po = float((a == b).mean())
    pe = sum(float((a == c).mean()) * float((b == c).mean()) for c in set(a) | set(b))
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def score_responses(key: pd.DataFrame, responses: list[pd.DataFrame]) -> dict:
    key = key.copy()
    key["onset"] = pd.to_datetime(key.onset_month)
    k = key.set_index("review_id")
    out: dict = {"reviewers": {}}
    answers: dict[str, dict[str, str]] = {}
    realism = []
    for r in responses:
        who = str(r.reviewer.dropna().iloc[0]) if r.reviewer.notna().any() else "reviewer"
        r = r.assign(ans=r.is_declining.astype(str).str.strip().str.lower())
        given = r[r.ans.isin(["yes", "no"])]
        truth = given.review_id.map(k.is_declining)
        right = (given.ans == "yes") == truth.astype(bool)
        late = []
        for row in given[(given.ans == "yes") & truth.astype(bool)].itertuples():
            fm = str(row.first_month_you_would_worry).strip()
            if fm and fm.lower() != "nan":
                late.append((pd.Timestamp(fm + "-01").to_period("M") - k.onset[row.review_id].to_period("M")).n)
        out["reviewers"][who] = dict(answered=int(len(given)), unsure=int((r.ans == "unsure").sum()),
                                     accuracy_yes_no=round(float(right.mean()), 3) if len(given) else None,
                                     recall_on_declining=round(float(right[truth.astype(bool)].mean()), 3) if truth.astype(bool).any() else None,
                                     false_alarm_rate=round(float((~right[~truth.astype(bool)]).mean()), 3) if (~truth.astype(bool)).any() else None,
                                     median_months_after_onset_when_correct=float(np.median(late)) if late else None)
        answers[who] = dict(zip(given.review_id, given.ans))
        realism += pd.to_numeric(r.looks_realistic_1_5, errors="coerce").dropna().tolist()
    pairs = []
    for (_, a), (_, b) in combinations(answers.items(), 2):
        common = sorted(set(a) & set(b))
        if common:
            pairs.append((float(np.mean([a[c] == b[c] for c in common])), _cohen_kappa([a[c] for c in common], [b[c] for c in common])))
    out["pairwise_agreement"] = round(float(np.mean([p[0] for p in pairs])), 3) if pairs else None
    out["mean_cohen_kappa"] = round(float(np.mean([p[1] for p in pairs if p[1] is not None])), 3) if any(p[1] is not None for p in pairs) else None
    out["mean_realism_1_5"] = round(float(np.mean(realism)), 2) if realism else None
    truth_all = key.set_index("review_id").is_declining
    out["washeej"] = dict(accuracy_warning=round(float((key.washeej_warning.astype(bool) == key.is_declining.astype(bool)).mean()), 3),
                          accuracy_any_case=round(float((key.washeej_any_case.astype(bool) == key.is_declining.astype(bool)).mean()), 3),
                          n=int(len(key)), declining=int(truth_all.sum()))
    return out


def run_score(resp_dir: Path, key_path: Path) -> dict:
    key = pd.read_csv(key_path, encoding="utf-8-sig")
    files = sorted(Path(resp_dir).glob("*.csv"))
    if not files:
        raise SystemExit(f"no response CSVs in {resp_dir}")
    return score_responses(key, [pd.read_csv(f, encoding="utf-8-sig", dtype=str) for f in files])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "score"])
    ap.add_argument("--dataset", default="team_v2_dev")
    ap.add_argument("--out", default=str(PACK_DIR))
    ap.add_argument("--key-dir", default=str(KEY_DIR))
    ap.add_argument("--label", default="")
    ap.add_argument("--exclude-key", default=None, help="key CSV of an earlier pack: its customers are not used again")
    ap.add_argument("--responses", default=None)
    a = ap.parse_args()
    if a.cmd == "build":
        old = pd.read_csv(a.exclude_key, encoding="utf-8-sig").customer_id.tolist() if a.exclude_key else ()
        print(json.dumps(build(a.dataset, Path(a.out), Path(a.key_dir), exclude=old, label=a.label), indent=1))
    else:
        print(json.dumps(run_score(Path(a.responses or Path(a.out) / "responses"), Path(a.key_dir) / KEY_NAME), indent=1))

"""Program Phase 6: banking-domain review pack for generator v4 (deliverable 7). SYNTHETIC DATA ONLY.

  python -m eval.p6_review_pack build [--label "Pack 2, 25 Dec 2026"] [--exclude-key <key CSV of an earlier pack>]

40 blinded customer histories from v4 development data (bank A, central): 14 decliners across pathways (including abrupt
exits and decliners with no precursor), 4 distress or recovery, 12 look-alikes (one per benign pattern), 10 ordinary.
The pack reuses the card layout of eval/blind_pack.py. It never shows scenario, role, onset or company name.
NO REVIEWER IS AVAILABLE (decision D-6): the pack is prepared for later use; nothing has been reviewed.
The answer key and the seed (*_DO_NOT_SHARE*) go to BP.KEY_DIR: outside Git, never into the pack. The seed is drawn at random:
this code is public, so a fixed seed would let anyone rebuild the key.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from eval import blind_pack as BP
from washeej import config

DATASET = "p6v4_a_central_dev1"
PACK = config.ROOT / "deliverables" / "data_intelligence" / "p6_review_pack"
KEY = BP.KEY_DIR / "p6_review_key_DO_NOT_SHARE.csv"
SEED = BP.KEY_DIR / "p6_review_seed_DO_NOT_SHARE.txt"
QUESTIONS = ("is_declining (yes/no)", "first_month_you_would_worry", "main_cause", "confidence_1_5", "looks_realistic_1_5",
             "what_looks_unrealistic", "what_is_missing")


def select(t: pd.DataFrame, seed: int, exclude=()) -> list[str]:
    t = t[~t.customer_id.isin(list(exclude))]
    rng = np.random.default_rng(seed)
    pick: list[str] = []
    d = t[t.role == "decline"]
    for s in sorted(d.scenario_id.unique()):                              # one per pathway, then fill
        pick.append(str(rng.choice(d[d.scenario_id == s].customer_id)))
    rest = d[~d.customer_id.isin(pick)]
    nofp = rest[~rest.has_footprint]
    pick += list(rng.choice(nofp.customer_id, size=min(2, len(nofp)), replace=False))
    pick = pick[:14]
    o = t[t.role.isin(["distress", "recovery"])]
    pick += list(rng.choice(o.customer_id, size=min(4, len(o)), replace=False))
    lk = t[(t.role == "healthy") & t.scenario_id.str.startswith("T_")]
    pick += [str(rng.choice(g.customer_id)) for _, g in lk.groupby("scenario_id")][:12]
    nm = t[(t.role == "healthy") & (t.scenario_id == "H00")]
    pick += list(rng.choice(nm.customer_id, size=40 - len(pick), replace=False))
    return pick


def page(cards: str, customers: int, months: int, label: str = "") -> str:
    """The Phase C page with this pack's own counts and its own two comment columns."""
    html = BP.page(cards, label)
    for old, new in (("Blind review: 24 corporate", f"Blind review: {customers} corporate"), ("looking at 24 months of", f"looking at {months} months of"),
                     ("R01 to R24", f"R01 to R{customers}"),
                     (" <b>Say what looks artificial in <code>comment</code>.</b></li>",
                      "</li>\n<li><code>what_looks_unrealistic</code>: what looks artificial, and why.</li>\n"
                      "<li><code>what_is_missing</code>: what you would expect to see for a real customer and do not.</li>")):
        assert html.count(old) == 1, old
        html = html.replace(old, new)
    return html


def build(seed: int | None = None, exclude=(), label: str = "") -> dict:
    if KEY.exists():
        raise SystemExit(f"{KEY} already exists: a key cannot be rebuilt, so move it away first")
    seed = BP.new_seed() if seed is None else seed
    from washeej.team.context import TeamContext
    d = config.SYNTH / DATASET
    ctx = TeamContext.load(DATASET)
    t = pd.read_parquet(d / "hidden" / "v3_truth_hidden.parquet")
    chosen = select(t, seed, exclude)
    rid = BP.review_ids(chosen, seed=seed + 2)
    mo = ctx.monthly.sort_values(["customer_id", "month"])
    months = pd.DatetimeIndex(sorted(mo.month.unique()))
    last = months[-1]
    cards, key = [], []
    for cid in sorted(chosen, key=lambda c: rid[c]):
        m = mo[mo.customer_id == cid].set_index("month").reindex(months)
        m = m.assign(card_sales=m.pos_volume + m.ecom_volume)
        series = {label: m[col].astype(float).tolist() for col, label in BP.CHARTS}
        cu = ctx.customers.set_index("customer_id").loc[cid]
        prods = [(r.product_code, str(r.open_date)[:10], None if pd.isna(r.close_date) else str(pd.Timestamp(r.close_date).date()))
                 for r in ctx.products[ctx.products.customer_id == cid].itertuples()]
        ev = ctx.events[(ctx.events.customer_id == cid) & (ctx.events.event_date > last - pd.Timedelta(days=365))].sort_values("event_date")
        events = [(str(r.event_date.date()), str(r.event_type_ar), str(r.text_ar)) for r in ev.itertuples()]
        cards.append(BP.render_card(rid[cid], dict(sector=BP.SECTOR_EN.get(str(cu.sector), str(cu.sector)), size=str(cu.size_band),
                                                   employees=int(cu.employees_count)), series, prods, events, months))
        x = t.set_index("customer_id").loc[cid]
        key.append(dict(review_id=rid[cid], customer_id=cid, role=x.role, scenario_id=x.scenario_id, secondary=x.scenario_secondary,
                        has_footprint=bool(x.has_footprint), onset=None if pd.isna(x.onset_at) else str(x.onset_at.date())))
    PACK.mkdir(parents=True, exist_ok=True)
    (PACK / "review_pack.html").write_text(page("\n".join(cards), len(cards), len(months), label), encoding="utf-8")
    pd.DataFrame({"reviewer": "", "review_id": sorted(rid.values())} | {q: "" for q in QUESTIONS}).to_csv(
        PACK / "response_sheet.csv", index=False, encoding="utf-8-sig")
    KEY.parent.mkdir(parents=True, exist_ok=True)
    k = pd.DataFrame(key)
    k.to_csv(KEY, index=False, encoding="utf-8-sig")
    SEED.write_text(f"{seed}\n", encoding="utf-8")
    return dict(customers=len(k), roles=k.role.value_counts().to_dict(), pack=str(PACK), key=str(KEY))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--label", default="")
    ap.add_argument("--exclude-key", default=None, help="key CSV of an earlier pack: its customers are not used again")
    a = ap.parse_args()
    old = pd.read_csv(a.exclude_key, encoding="utf-8-sig").customer_id.tolist() if a.exclude_key else ()
    print(build(exclude=old, label=a.label))

"""Program Stage 2: pool the development run and apply the selection rule (protocol section 4.5 and 8, amendments A1, A2).
SYNTHETIC DATA ONLY. Reads stage2/dev/<bank>.json and <bank>_vectors.pkl written by eval.s2_dev. Fits and scores nothing.

  python -m eval.s2_select         writes stage2/dev_selection.json and stage2/dev_tables.md

One candidate (or none) per question: among the candidates that meet rules 2 and 3 (and, for a combination, beat each of its
parts), take the largest gain on rule 1; a gain within 0.5 points goes to the simpler system. It does NOT require rule 1 on
development; whether a selected candidate meets it is reported beside it, and whether it goes to validation is the user's call.
Development figures are optimistic (see eval/s2_dev.py). "Not shown" means the interval includes 0: not a gain, not a failure.
"""
from __future__ import annotations

import json
import pickle
import sys

import numpy as np
import pandas as pd

from eval import s2_rank as R
from washeej import config

OUT = config.RESULTS / "stage2"
DEV = OUT / "dev"
BANKS = ("a", "b", "c", "d")
GATE_BANKS = ("a", "c", "d")                       # R rule 2 (A2); bank B reported only
SIMPLE = ["K1_L", "K1_G", "K2_L", "K2_G", "K3", "K4"]
R_SIMPLE = ["R_L", "R_G", "K5_L", "K5_G"]
KEY = {"e2": "det60", "e1_30": "early30", "e1_60": "early60", "e1_90": "early90"}
BAR = {"e2": 0.03, "e1_30": 0.02, "e1_60": 0.02, "e1_90": 0.02}        # rule 1 (E1 bar is the Phase 7 bar; 90 days not selectable)
FP_BUDGET, TIE, BOOT, SEED = 0.005, 0.005, 2000, 20261206
A2_COUNTS = dict(pooled={5: 494, 10: 16}, bank={"a": 90, "b": 10, "c": 302, "d": 92})


def load():
    res, vec = {}, {}
    for b in BANKS:
        res[b] = json.loads((DEV / f"{b}.json").read_text(encoding="utf-8"))
        with open(DEV / f"{b}_vectors.pkl", "rb") as fh:
            vec[b] = pickle.load(fh)
    return res, vec


def boot_ci(d: np.ndarray, rng) -> list:
    idx = rng.integers(0, len(d), (BOOT, len(d)))
    m = d[idx].mean(axis=1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def pooled_vec(vec, key, regime="central", banks=BANKS):
    return pd.concat([vec[b][key][regime].assign(bank=b) for b in banks if key in vec[b]], ignore_index=True)


def gain(cand: pd.DataFrame, base: pd.DataFrame, col: str, rng) -> dict:
    """Paired difference in the share of decliners that a system detects (col True), pooled over banks A-D, bootstrap over customers."""
    c = cand[cand.role == "decline"].set_index("customer_id")[col].astype(float)
    s = base[base.role == "decline"].set_index("customer_id")[col].astype(float).reindex(c.index)
    d = (c - s).to_numpy()
    return dict(k_system=int(c.sum()), k_s0=int(s.sum()), n=int(len(c)), gain=float(d.mean()), ci95=boot_ci(d, rng))


def stress_fp(vecs: pd.DataFrame) -> dict:
    st = vecs[vecs.role.isin(["healthy", "recovery"])]
    return {b: dict(k=int(g.any_flag.sum()), n=int(len(g)), rate=float(g.any_flag.mean())) for b, g in st.groupby("bank")}


def select_e(q: str, res, vec, rng) -> dict:
    col = KEY[q]
    s0 = pooled_vec(vec, "S0")
    s0fp = stress_fp(s0)
    names = [n for n in res["a"]["questions"][q]["systems"] if "|" not in n]
    rows = {}
    for n in names:
        v = pooled_vec(vec, f"{q}:{n}")
        g = gain(v, s0, col, rng)
        fp = stress_fp(v)
        g["stress_fp_by_bank"] = {b: dict(system=fp[b]["rate"], s0=s0fp[b]["rate"], diff_points=round(100 * (fp[b]["rate"] - s0fp[b]["rate"]), 3)) for b in BANKS}
        g["rule2"] = all(fp[b]["rate"] - s0fp[b]["rate"] <= FP_BUDGET + 1e-9 for b in BANKS)
        ab = pooled_vec(vec, f"{q}:{n}|noWR")
        ga = gain(ab, s0, col, rng)
        g["without_whole_payer_and_renewals"] = dict(gain=ga["gain"], ci95=ga["ci95"])
        g["rule3"] = bool(g["gain"] > 0 and ga["gain"] >= 0.5 * g["gain"])
        have = [b for b in BANKS if f"{q}:{n}|noNotes" in vec[b]]          # only banks that deliver notes (A and C)
        if have:
            full_h = pooled_vec(vec, f"{q}:{n}", banks=have)
            g["notes_ablation"] = dict(banks=have, gain_with_notes=gain(full_h, s0, col, rng)["gain"],
                                       gain_without_notes=gain(pooled_vec(vec, f"{q}:{n}|noNotes", banks=have), s0, col, rng)["gain"])
        rows[n] = g
    for n, parts in (("K2_L", ["K1_L"]), ("K2_G", ["K1_G"]), ("K3", ["K1_L", "K1_G"]), ("K4", ["K1_L", "K1_G"])):
        if n in rows:
            rows[n]["beats_parts"] = all(rows[n]["gain"] > rows[p]["gain"] for p in parts)
    for n in ("K1_L", "K1_G"):
        rows[n]["beats_parts"] = True
    ok = [n for n in names if rows[n]["rule2"] and rows[n]["rule3"] and rows[n]["beats_parts"]]
    pick = None
    if ok:
        best = max(rows[n]["gain"] for n in ok)
        pick = [n for n in SIMPLE if n in ok and rows[n]["gain"] >= best - TIE][0]
    bar = BAR[q]
    out = dict(question=q, metric=col, systems=rows, eligible=ok, selected=pick)
    if pick:
        g = rows[pick]
        out["selected_meets_rule1_on_development"] = bool(g["gain"] >= bar and g["ci95"][0] > 0)
        out["selected_reading"] = ("gain shown" if g["ci95"][0] > 0 else "not shown (interval includes 0)")
    return out


# ------------------------------------------------------------------------------------------------ R
def r_tables(res, vec):
    units = pd.concat([vec[b]["R_units"] for b in BANKS], ignore_index=True)
    units["cluster"] = units.dataset + ":" + units.rm_id
    oc = pd.concat([vec[b]["R_open_cases"] for b in BANKS], ignore_index=True)
    return units, oc


def check_a2_counts(oc: pd.DataFrame) -> dict:
    c = oc[oc.regime == "central"].groupby(["bank", "dataset", "rm_id", "month"]).size().rename("n_open").reset_index()
    got = dict(pooled={k: int((c.n_open > k).sum()) for k in (5, 10)}, bank={b: int(((c.bank == b) & (c.n_open > 5)).sum()) for b in BANKS})
    assert got == A2_COUNTS, f"eligible units differ from Amendment A2's table: {got} vs {A2_COUNTS}"
    return got


def select_r(res, vec, rng_seed=SEED) -> dict:
    units, oc = r_tables(res, vec)
    counts = check_a2_counts(oc)
    cen = units[(units.regime == "central")]
    base = cen[(cen.system == "today") & (cen.k == 5) & (cen.hits_variant == "hit")]
    names = sorted({s for s in cen.system.unique() if "|" not in s and s != "today"})
    rows = {}
    for n in names:
        cand = cen[(cen.system == n) & (cen.k == 5) & (cen.hits_variant == "hit")]
        r = R.paired_bootstrap(base, cand, "cluster", "precision", n=BOOT, seed=rng_seed)
        r["width"] = r["ci95"][1] - r["ci95"][0]
        r["decisive"] = r["width"] <= 0.06
        per_bank = {}
        for b in BANKS:
            bb, cb = base[base.bank == b], cand[cand.bank == b]
            m = bb.merge(cb, on=R.UNIT, suffixes=("_a", "_b"))
            per_bank[b] = dict(eligible_units=int(len(m)), diff=float((m.precision_b - m.precision_a).mean()) if len(m) else None,
                               today=float(m.precision_a.mean()) if len(m) else None, system=float(m.precision_b.mean()) if len(m) else None)
        r["by_bank"] = per_bank
        r["rule2"] = all(per_bank[b]["eligible_units"] >= 30 and per_bank[b]["diff"] >= -0.01 - 1e-12 for b in GATE_BANKS)
        ab = cen[(cen.system == f"{n}|noWR") & (cen.k == 5) & (cen.hits_variant == "hit")]
        ra = R.paired_bootstrap(base, ab, "cluster", "precision", n=BOOT, seed=rng_seed)
        r["without_whole_payer_and_renewals"] = dict(diff=ra["diff"], ci95=ra["ci95"])
        r["rule3"] = bool(r["diff"] > 0 and ra["diff"] >= 0.5 * r["diff"])
        nd = cen[(cen.system == n) & (cen.k == 5) & (cen.hits_variant == "hit_nodistress")]
        bd = cen[(cen.system == "today") & (cen.k == 5) & (cen.hits_variant == "hit_nodistress")]
        rd = R.paired_bootstrap(bd, nd, "cluster", "precision", n=BOOT, seed=rng_seed)
        r["distress_counted_as_non_hit"] = dict(diff=rd["diff"], ci95=rd["ci95"])
        c10 = R.paired_bootstrap(cen[(cen.system == "today") & (cen.k == 10) & (cen.hits_variant == "hit")],
                                 cen[(cen.system == n) & (cen.k == 10) & (cen.hits_variant == "hit")], "cluster", "precision", n=BOOT, seed=rng_seed) \
            if ((cen.system == n) & (cen.k == 10)).any() and len(cen[(cen.system == n) & (cen.k == 10)]) else None
        r["k10_descriptive_only"] = dict(units=c10["units"], diff=c10["diff"], ci95=c10["ci95"]) if c10 else None
        rows[n] = r
    ok = [n for n in names if rows[n]["rule2"] and rows[n]["rule3"]]
    pick = None
    if ok:
        best = max(rows[n]["diff"] for n in ok)
        pick = [n for n in R_SIMPLE if n in ok and rows[n]["diff"] >= best - TIE][0]
    out = dict(question="R", metric="precision at 5 per RM portfolio-month", eligible_units_checked_against_A2=counts,
               today_precision_at_5_pooled=float(base.precision.mean()), eligible_units_pooled=int(len(base)), clusters=int(base.cluster.nunique()),
               systems=rows, eligible=ok, selected=pick)
    if pick:
        r = rows[pick]
        out["selected_meets_rule1_on_development"] = bool(r["diff"] >= 0.03 and r["ci95"][0] > 0 and r["decisive"])
        out["selected_reading"] = "not decisive (interval wider than 6 points)" if not r["decisive"] else (
            "gain shown" if r["ci95"][0] > 0 else "not shown (interval includes 0)")
    return out


# ------------------------------------------------------------------------------------------------ breakdowns and tables
def breakdown(res, vec, q: str, name: str) -> dict:
    """Detection by sector, size band and pathway for decliners, central, for a system and S0 (read from the saved vectors)."""
    from washeej import config as cfg
    out = {}
    for label, key in (("S0", "S0"), (name, f"{q}:{name}")):
        v = pooled_vec(vec, key)
        v = v[v.role == "decline"].copy()
        meta = []
        for b in BANKS:
            for i in (1, 2, 3):
                fr = f"p7fr_p6v4_{b}_central_dev{i}"
                cu = pd.read_parquet(cfg.SYNTH / fr / "public" / "customers.parquet")[["customer_id", "sector", "size_band"]]
                tr = pd.read_parquet(cfg.SYNTH / fr / "hidden" / "truth_hidden.parquet")[["customer_id", "scenario_id"]]
                meta.append(cu.merge(tr, on="customer_id").assign(customer_id=lambda x: fr + ":" + x.customer_id))
        v = v.merge(pd.concat(meta), on="customer_id", how="left")
        col = "det60" if q == "e2" else KEY[q]
        out[label] = {g: {str(k): dict(n=int(len(x)), detected=int(x[col].sum())) for k, x in v.groupby(g)} for g in ("sector", "size_band", "scenario_id")}
    return out


def main() -> None:
    res, vec = load()
    rng = np.random.default_rng(SEED)
    sel = {q: select_e(q, res, vec, rng) for q in ("e2", "e1_30", "e1_60", "e1_90")}
    # E1 candidate: best of h = 30 and 60 only (the horizons rule 1 names); 90 is reported, not selectable
    pair = [(q, sel[q]["selected"], sel[q]["systems"][sel[q]["selected"]]["gain"]) for q in ("e1_30", "e1_60") if sel[q]["selected"]]
    e1 = max(pair, key=lambda x: x[2]) if pair else None
    sel["e1_candidate"] = dict(horizon=e1[0], system=e1[1], gain=e1[2]) if e1 else None
    sel["R"] = select_r(res, vec)
    sel["breakdowns"] = {}
    for q in ("e2",):
        if sel[q]["selected"]:
            sel["breakdowns"][q] = breakdown(res, vec, q, sel[q]["selected"])
    sel["note"] = ("No frozen_candidates.json is written and no validation seed is generated here. Whether a selected candidate that does "
                   "not meet rule 1 on development goes to validation is the user's decision.")
    (OUT / "dev_selection.json").write_text(json.dumps(sel, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    pd.set_option("display.width", 200)
    for q in ("e2", "e1_30", "e1_60", "e1_90"):
        s = sel[q]
        print(f"\n== {q} ({s['metric']}) selected: {s['selected']}; eligible: {s['eligible']}")
        for n, g in s["systems"].items():
            print(f"  {n:6s} gain {100*g['gain']:+.2f} pts [{100*g['ci95'][0]:+.2f}, {100*g['ci95'][1]:+.2f}] ({g['k_system']} vs {g['k_s0']} of {g['n']}) "
                  f"rule2 {g['rule2']} rule3 {g['rule3']} (noWR {100*g['without_whole_payer_and_renewals']['gain']:+.2f}) parts {g.get('beats_parts')}")
    r = sel["R"]
    print(f"\n== R: today precision at 5 {r['today_precision_at_5_pooled']:.4f}, {r['eligible_units_pooled']} units, {r['clusters']} clusters; selected {r['selected']}; eligible {r['eligible']}")
    for n, g in r["systems"].items():
        banks = ", ".join("%s:%du %+.1f" % (b, v["eligible_units"], 100 * v["diff"]) for b, v in g["by_bank"].items() if v["diff"] is not None)
        print(f"  {n:6s} diff {100*g['diff']:+.2f} pts [{100*g['ci95'][0]:+.2f}, {100*g['ci95'][1]:+.2f}] width {100*g['width']:.2f} "
              f"decisive {g['decisive']} rule2 {g['rule2']} rule3 {g['rule3']} bank {{{banks}}}")
    print("\nselected:", {k: sel[k].get("selected") if isinstance(sel[k], dict) else sel[k] for k in ("e2", "R")}, "E1:", sel["e1_candidate"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

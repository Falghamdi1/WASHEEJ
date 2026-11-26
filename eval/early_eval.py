"""Early-detection evaluation v3: calendar-day leads, outcome roles, window-consistent precision. SYNTHETIC DATA ONLY.

  python -m eval.early_eval run --datasets team_v2x_h5001 team_v2x_h5002 team_v2x_h5003 team_v2x_h5004 --tag baseline_seen_holdout --groups v2

Definitions are fixed in deliverables/early_detection_v3/00_Protocol.md (user decisions of 24 Nov 2026). In short:

  Onset        the ground-truth `change_onset_month` written by the simulator (hidden; joined only here, after prediction),
               taken as the FIRST DAY of that month. It is not the start of the observable decline.
  Available    a warning for data month m reaches the RM on day `snapshot_day` of month m+1 (default 1, as in the live engine).
  lead_days    onset - available, in calendar days (negative = after onset).
  earlyN       a valid warning with lead_days >= N (N = 30, 60, 90). early60 is the PRIMARY metric. Strict: month granularity
               is not rounded up (a March onset needs a warning for data month o-4 to reach 60 days).
  Valid        data months onset-6 .. onset+2 (unchanged from the detection-loop protocol). A flag before onset-6 is noise.
  Roles        decline: deterioration (TP when warned in the valid window; `mistimed` when warned only outside it; else FN).
               healthy and recovery (S14: warning signs, then recovery without entering deterioration): FP when warned at any time.
               distress (S09): a predefined ground-truth state, counted as a correct warning in the headline; its early recall is reported apart. apart (L17 on stress data).
  Precision    HEADLINE: S09 distress counted as a correct warning (user decision 24 Nov 2026):
               (TP + S09 detected) / (TP + S09 flagged + FP + mistimed), customer level; F1 uses recall w90 over decliners + S09
               (same positives, same window). Reported beside it: the same without S09, S09 counted false, and the any-time reading
               of the detection loop. S09's early60 is shown with the headline: distress detection is not early detection.
  Recovery     S14 outcomes and "recovery after a documented intervention" (a recovery-meeting note dated after the first
               warning) are recorded apart. The generator scripts both, so they show co-occurrence, never causation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from eval import benchmark as B
from eval import loop_eval as L
from washeej import config

ROOT = Path(__file__).resolve().parents[1]
OUT = config.RESULTS / "early_v3"
CACHE = OUT / "cache"                       # git-ignored; keyed by code + dataset content
WINDOW_BEFORE, W_END = 6, 2
EARLY = (30, 60, 90)
PRIMARY_DAYS = 60
SNAPSHOT_DAY = 1
ELIGIBLE_FROM = 8      # first month index with a full level6 baseline (months t-8..t-3): no warning can exist before it

_DECLINE = ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S15", "S16"]
GROUPS = {
    "v2": dict(decline=_DECLINE, healthy=["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 16)],
               distress=["S09"], recovery=["S14"], apart=[]),
    "v2s": dict(decline=_DECLINE, healthy=["S10", "S11", "S12", "S13"] + [f"L{i:02d}" for i in range(1, 17)],
                distress=["S09"], recovery=["S14"], apart=["L17"]),
    # generator v3 data: the role comes from what actually happened to the customer (hidden/v3_truth_hidden), not the scenario id
    "v4": dict(decline=[], healthy=[], distress=[], recovery=[], apart=[]),
}
ONSETS = ("primary", "legacy")                      # v4 only: latent share -15% (onset_at) or the G2-style end of the move
WINDOW_BY_GROUP = {"v4": 9}                         # months before onset in which a warning counts; other groups: WINDOW_BEFORE
CHANCE_SEED = 20261126
BUCKETS = ["early_ge90", "early_60_89", "early_30_59", "early_0_29", "after_onset_within_w90", "late_after_w90", "never"]


def _intervention_texts() -> list[str]:
    from washeej.sim import team_generator_v2 as G
    return [t for _, t in G.TXT["recovery_meeting"]]


INTERVENTION_TEXTS = _intervention_texts()


def is_intervention(text: str) -> bool:
    """The generator wraps each sentence in a random opener and closer, so match the sentence inside the note."""
    return any(t in str(text) for t in INTERVENTION_TEXTS)


# ===================================================================================== calendar arithmetic
def _mi(m, base) -> int:
    return (m.year - base.year) * 12 + m.month - base.month


def available_date(month: pd.Timestamp, snapshot_day: int = SNAPSHOT_DAY) -> pd.Timestamp:
    return pd.Timestamp(month) + pd.DateOffset(months=1) + pd.Timedelta(days=snapshot_day - 1)


def lead_days(month: pd.Timestamp, onset: pd.Timestamp, snapshot_day: int = SNAPSHOT_DAY) -> int:
    return int((pd.Timestamp(onset) - available_date(month, snapshot_day)).days)


def customer_timing(fire_months, onset, snapshot_day: int = SNAPSHOT_DAY, window_before: int = WINDOW_BEFORE) -> dict:
    """Timing of one customer's warnings against its ground-truth onset (first day of the onset month)."""
    fm = sorted(pd.Timestamp(m) for m in fire_months)
    rel = [_mi(m, onset) for m in fm]
    valid = [(m, x) for m, x in zip(fm, rel) if x >= -window_before]
    in_win = [(m, x) for m, x in valid if x <= W_END]
    out = dict(too_early=any(x < -window_before for x in rel),
               pre90=any(-3 <= x <= -1 for _, x in valid), pre6=any(-6 <= x <= -1 for _, x in valid),
               w30=any(x <= 0 for _, x in valid), w60=any(x <= 1 for _, x in valid), w90=any(x <= 2 for _, x in valid))
    for n in EARLY:
        out[f"early{n}"] = any(lead_days(m, onset, snapshot_day) >= n for m, _ in in_win)
    if not valid:
        return out | dict(first_month=pd.NaT, first_rel_month=np.nan, lead_days=np.nan, bucket="never",
                          lost_to_granularity={n: False for n in EARLY})
    m0, x0 = valid[0]
    ld = lead_days(m0, onset, snapshot_day)
    if ld >= 90:
        b = "early_ge90"
    elif ld >= 60:
        b = "early_60_89"
    elif ld >= 30:
        b = "early_30_59"
    elif ld >= 0:
        b = "early_0_29"
    elif x0 <= W_END:
        b = "after_onset_within_w90"
    else:
        b = "late_after_w90"
    # month-granularity loss: the first warning is N/30 whole data months ahead, but the calendar lead falls short of N days
    lost = {n: bool(x0 <= -(n // 30 + 1) and ld < n) for n in EARLY}
    return out | dict(first_month=m0, first_rel_month=float(x0), lead_days=float(ld), bucket=b, lost_to_granularity=lost)


# ===================================================================================== outcomes per customer
def _role(s: str, roles: dict) -> str:
    for r in ("decline", "healthy", "distress", "recovery", "apart"):
        if s in roles.get(r, []):
            return r
    return "unassigned"


def customer_outcomes(fires: pd.DataFrame, truth: pd.DataFrame, roles: dict, events: pd.DataFrame | None = None,
                      snapshot_day: int = SNAPSHOT_DAY, window_before: int = WINDOW_BEFORE) -> pd.DataFrame:
    by = fires.groupby("customer_id").month.apply(list).to_dict() if len(fires) else {}
    iv = {}
    if events is not None and len(events):
        e = events[events.text_ar.map(is_intervention)]
        iv = e.groupby("customer_id").event_date.apply(list).to_dict()
    rows = []
    for r in truth.itertuples():
        role, fm = getattr(r, "role", None) or _role(r.scenario_id, roles), by.get(r.customer_id, [])
        any_flag = len(fm) > 0
        t = customer_timing(fm, r.change_onset_month, snapshot_day, window_before) if pd.notna(r.change_onset_month) else {}
        in_win = bool(t.get("w90", False))
        if role == "decline":
            cell = "TP" if in_win else ("mistimed" if any_flag else "FN")
        elif role in ("healthy", "recovery"):
            cell = "FP" if any_flag else "TN"
        elif role == "distress":
            cell = "distress_detected" if in_win else ("distress_mistimed" if any_flag else "distress_missed")
        else:
            cell = f"{role}_{'flagged' if any_flag else 'not_flagged'}"
        first_any = min(fm) if fm else pd.NaT
        after = False
        if any_flag and r.customer_id in iv:
            after = any(d >= available_date(first_any, snapshot_day) for d in iv[r.customer_id])
        rows.append(dict(customer_id=r.customer_id, scenario=r.scenario_id, role=role, cell=cell, any_flag=any_flag,
                         n_flags=len(fm), first_any=first_any, intervention_after_warning=after,
                         **{k: t.get(k, False) for k in ("too_early", "pre90", "pre6", "w30", "w60", "w90", "early30", "early60", "early90")},
                         first_month=t.get("first_month", pd.NaT), first_rel_month=t.get("first_rel_month", np.nan),
                         lead_days=t.get("lead_days", np.nan), bucket=t.get("bucket", "n/a"),
                         **{f"lost{n}": (t.get("lost_to_granularity") or {}).get(n, False) for n in EARLY}))
    return pd.DataFrame(rows)


def _ci(k, n) -> dict:
    lo, hi = B.wilson(int(k), int(n))
    return dict(k=int(k), n=int(n), rate=round(k / n, 4) if n else None, ci95=[lo, hi])


def _f1(p, r) -> float:
    return round(2 * p * r / (p + r), 4) if p + r else 0.0


def primary_metrics(o: pd.DataFrame) -> dict:
    """Headline (user decision of 24 Nov 2026): S09 distress counts as a correct warning (distress is a predefined ground-truth
    state); S14 recovery without deterioration stays a false positive. Every reading with and without S09 is reported, and
    S09's early recall is shown beside the headline: distress detection is never presented as early detection."""
    c = o.cell.value_counts()
    tp, fn, mt, fp, tn = (int(c.get(k, 0)) for k in ("TP", "FN", "mistimed", "FP", "TN"))
    dist_flag = int(c.get("distress_detected", 0) + c.get("distress_mistimed", 0))
    dist_hit = int(c.get("distress_detected", 0))
    n_dec = tp + fn + mt
    n_s9 = int((o.role == "distress").sum())
    dec, s9 = o[o.role == "decline"], o[o.role == "distress"]
    flagged = o[o.any_flag]
    p_wo, r_dec = _ci(tp, tp + fp + mt), _ci(tp, n_dec)
    p_true, r_all = _ci(tp + dist_hit, tp + fp + mt + dist_flag), _ci(tp + dist_hit, n_dec + n_s9)
    return dict(
        confusion=dict(TP=tp, FN=fn, mistimed=mt, FP=fp, TN=tn),
        confusion_S09=dict(detected_in_window=dist_hit, mistimed=int(c.get("distress_mistimed", 0)), missed=int(c.get("distress_missed", 0))),
        # headline: S09 counted as a correct warning; recall over decliners plus S09 so P and R share the same positives
        precision=p_true, recall_w90_with_S09=r_all, f1_w90=_f1(p_true["rate"] or 0.0, r_all["rate"] or 0.0),
        # without S09 (deterioration only)
        precision_without_S09=p_wo, recall_w90=r_dec, f1_w90_without_S09=_f1(p_wo["rate"] or 0.0, r_dec["rate"] or 0.0),
        precision_S09_counted_false=_ci(tp, tp + fp + mt + dist_flag),
        precision_any_time_legacy=_ci(int((flagged.role == "decline").sum()), len(flagged)),
        **{f"recall_early{n}": _ci(dec[f"early{n}"].sum(), len(dec)) for n in EARLY},
        S09_early60=_ci(s9.early60.sum(), len(s9)), S09_w90=_ci(dist_hit, n_s9))


def timing_summary(o: pd.DataFrame) -> dict:
    d = o[o.role == "decline"]
    f = d.dropna(subset=["lead_days"])
    before = f[f.lead_days >= 0]
    e60 = f[f.lead_days >= PRIMARY_DAYS]
    return dict(
        buckets={b: int((d.bucket == b).sum()) for b in BUCKETS},
        median_lead_days_first_warning_on_or_before_onset=float(before.lead_days.median()) if len(before) else None,
        mean_lead_days_first_warning_on_or_before_onset=round(float(before.lead_days.mean()), 1) if len(before) else None,
        median_lead_days_when_early60=float(e60.lead_days.median()) if len(e60) else None,
        mean_lead_days_when_early60=round(float(e60.lead_days.mean()), 1) if len(e60) else None,
        lost_to_month_granularity={str(n): int(d[f"lost{n}"].sum()) for n in EARLY},
        decline_with_too_early_flag=int(d.too_early.sum()))


def recovery_outcomes(o: pd.DataFrame) -> dict:
    s14, s9 = o[o.role == "recovery"], o[o.role == "distress"]
    w = s14[s14.any_flag]
    return dict(
        S14_n=int(len(s14)), S14_warned=_ci(len(w), len(s14)),
        S14_recovered_after_documented_intervention=int(w.intervention_after_warning.sum()),
        S14_recovered_without_documented_intervention_after_warning=int((~w.intervention_after_warning).sum()),
        S09_n=int(len(s9)), S09_distress_detected_in_window=_ci((s9.cell == "distress_detected").sum(), len(s9)),
        S09_distress_early60=_ci(s9.early60.sum(), len(s9)),
        S09_recovered="untestable: no generator scenario has distress followed by recovery",
        note=("SYNTHETIC. S14 recovery and its recovery-meeting note (onset+1) are scripted by the generator for every S14 customer, "
              "whatever WASHEEJ does. These counts record co-occurrence only; nothing here is causal evidence that an intervention worked."))


def false_alerts_per_100(fires: pd.DataFrame, o: pd.DataFrame, customer_months: pd.DataFrame, eligible_from: int = 0) -> dict:
    neg = set(o[o.role.isin(["healthy", "recovery"])].customer_id)
    alerts = int(fires.customer_id.isin(neg).sum())
    cm = customer_months[customer_months.customer_id.isin(neg)]
    n = int(np.clip(cm.months - eligible_from, 0, None).sum())
    return dict(alerts=alerts, customer_months=n, per_100=round(alerts / n * 100, 4) if n else None, eligible_from_month_index=eligible_from)


def average_precision(points: list[dict]) -> float:
    pts = sorted(points, key=lambda p: -p["threshold"])
    ap, prev = 0.0, 0.0
    for p in pts:
        ap += (p["recall"] - prev) * p["precision"]
        prev = p["recall"]
    return round(ap, 4)


def breakdown(o: pd.DataFrame, key: str) -> dict:
    out = {}
    for v, g in o.groupby(key):
        d, h = g[g.role == "decline"], g[g.role == "healthy"]
        out[str(v)] = dict(decline_n=int(len(d)), early60=_ci(d.early60.sum(), len(d)) if len(d) else None,
                           w90=_ci(d.w90.sum(), len(d)) if len(d) else None,
                           healthy_n=int(len(h)), false_alarm=_ci(h.any_flag.sum(), len(h)) if len(h) else None)
    return out


# ===================================================================================== chance level and miss causes
def chance_early(fires: pd.DataFrame, o: pd.DataFrame, truth: pd.DataFrame, window_before: int,
                 snapshot_day: int = SNAPSHOT_DAY, seed: int = CHANCE_SEED) -> dict:
    """What early recall would look like by luck: each healthy customer gets one pseudo-onset drawn from the decliner onsets
    of its own dataset, and is scored with the same window and lead rules. Customer ids are `dataset:id`."""
    by = fires.groupby("customer_id").month.apply(list).to_dict() if len(fires) else {}
    t = truth.assign(dataset=truth.customer_id.str.split(":").str[0])
    roles = o.set_index("customer_id").role
    rng = np.random.default_rng(seed)
    hits = {n: 0 for n in EARLY}
    total = 0
    for ds, g in t.groupby("dataset", sort=True):
        role = roles.reindex(g.customer_id).to_numpy()
        pool = g.change_onset_month[(role == "decline")].dropna().to_numpy()
        healthy = sorted(g.customer_id[role == "healthy"])
        if not len(pool) or not healthy:
            continue
        for cid, onset in zip(healthy, rng.choice(pool, size=len(healthy))):
            r = customer_timing(by.get(cid, []), pd.Timestamp(onset), snapshot_day, window_before)
            total += 1
            for n in EARLY:
                hits[n] += bool(r[f"early{n}"])
    return {f"early{n}": _ci(hits[n], total) for n in EARLY}


def miss_causes(o: pd.DataFrame, truth: pd.DataFrame) -> dict:
    """Why a decliner was not warned 60 days early (generator-v3 hidden truth): nothing to see, too little time, or there
    was time and a precursor but no warning. A precursor of 60 days or more is not necessarily visible."""
    d = o[(o.role == "decline") & ~o.early60.astype(bool)].merge(truth[["customer_id", "has_footprint", "lead_days_planned"]],
                                                                  on="customer_id", how="left")
    none = ~d.has_footprint.astype(bool)
    short = d.has_footprint.astype(bool) & (d.lead_days_planned < PRIMARY_DAYS)
    return dict(missed=int(len(d)), no_precursor=int(none.sum()), precursor_shorter_than_60_days=int(short.sum()),
                precursor_of_60_days_or_more_but_not_caught=int((~none & ~short).sum()))


def twin_breakdown(o: pd.DataFrame, truth: pd.DataFrame) -> dict:
    """Healthy customers by benign pattern: primary or second pattern (protocol 06, A4)."""
    h = o[o.role == "healthy"].merge(truth[["customer_id", "scenario_secondary"]], on="customer_id", how="left")
    names = sorted(set(h.scenario) | set(h.scenario_secondary.dropna()) - {""})
    out = {}
    for name in names:
        g = h[(h.scenario == name) | (h.scenario_secondary == name)]
        out[name] = _ci(g.any_flag.sum(), len(g))
    return out


# ===================================================================================== scoring cache
def _sha(paths) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(str(p.relative_to(ROOT)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def code_hash() -> str:
    files = sorted((ROOT / "washeej").rglob("*.py")) + [ROOT / "eval" / "benchmark.py", ROOT / "eval" / "team_eval.py"]
    return _sha(files)[:16]


def _cache_dir(name: str) -> Path:
    d = config.SYNTH / name
    data_key = _sha([d / "meta" / "source_manifest.json", d / "hidden" / "truth_hidden.parquet"])[:12]
    return CACHE / f"{name}__{code_hash()}__{data_key}"


def cache_ready(name: str) -> bool:
    try:
        return (_cache_dir(name) / "cases.parquet").exists()
    except FileNotFoundError:
        return False


def load_scored(name: str) -> dict:
    d = _cache_dir(name)
    if not (d / "cases.parquet").exists():
        r = B.score_dataset(name)
        d.mkdir(parents=True, exist_ok=True)
        r["cases"].to_parquet(d / "cases.parquet")
        flags = dict(r["flags"]) | L.extra_flags(r["cases"])
        pd.concat([v.assign(system=k) for k, v in flags.items()], ignore_index=True).to_parquet(d / "flags.parquet")
        pd.DataFrame([dict(customer_id=k, fvc=v) for k, v in r["first_visible_change"].items()]).to_parquet(d / "fvc.parquet")
        (d / "meta.json").write_text(json.dumps(dict(dataset=name, seconds=r["seconds"], code_hash=code_hash(), label=config.SYNTHETIC_LABEL)), encoding="utf-8")
    fl = pd.read_parquet(d / "flags.parquet")
    return dict(cases=pd.read_parquet(d / "cases.parquet"),
                flags={k: g.drop(columns="system").reset_index(drop=True) for k, g in fl.groupby("system", sort=False)},
                fvc=pd.read_parquet(d / "fvc.parquet"))


def _public(name: str):
    p, h = config.SYNTH / name / "public", config.SYNTH / name / "hidden"
    truth = pd.read_parquet(h / "truth_hidden.parquet")[["customer_id", "scenario_id", "change_onset_month"]]
    if (h / "v3_truth_hidden.parquet").exists():
        v3 = pd.read_parquet(h / "v3_truth_hidden.parquet")
        if "variant" not in v3:                      # development sets built before the freeze: no variants exist in development
            v3 = v3.assign(variant="")
        v3 = v3[["customer_id", "role", "onset_at", "legacy_onset_month", "has_footprint", "lead_days_planned", "scenario_secondary",
                 "variant", "regime"]]
        truth = truth.merge(v3, on="customer_id", how="left")
    cust = pd.read_parquet(p / "customers.parquet")[["customer_id", "sector", "size_band"]]
    monthly = pd.read_parquet(p / "monthly.parquet", columns=["customer_id", "month"])
    events = pd.read_parquet(p / "events.parquet", columns=["customer_id", "event_date", "text_ar"])
    return truth, cust, monthly, events


def prefix(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Customer IDs restart in every dataset (CL-21001 ...): prefix them before any pooling, never join on raw IDs."""
    return df.assign(customer_id=name + ":" + df.customer_id.astype(str))


# ===================================================================================== evaluation
def with_onset(truth: pd.DataFrame, onset: str) -> pd.DataFrame:
    """For v3 data, put the chosen ground-truth onset into `change_onset_month` (a day for 'primary'). Only decliners and
    distress customers have one; other roles get none."""
    if "role" not in truth:
        return truth
    col = "onset_at" if onset == "primary" else "legacy_onset_month"
    return truth.assign(change_onset_month=truth[col].where(truth.role.isin(["decline", "distress"])))


def evaluate(datasets: list[str], groups: str = "v2", snapshot_day: int = SNAPSHOT_DAY, workers: int = 4, onset: str = "primary") -> dict:
    roles = GROUPS[groups]
    todo = [n for n in datasets if not cache_ready(n)]
    if len(todo) > 1 and workers > 1:
        with ProcessPoolExecutor(max_workers=min(workers, len(todo))) as ex:
            list(ex.map(load_scored, todo))
    parts = {n: load_scored(n) for n in datasets}
    truth, cust, cm, ev, cases, fvc = [], [], [], [], [], {}
    for n in datasets:
        t, c, m, e = _public(n)
        truth.append(prefix(t, n)); cust.append(prefix(c, n)); ev.append(prefix(e, n))
        cm.append(prefix(m.groupby("customer_id").size().rename("months").reset_index(), n))
        cases.append(prefix(parts[n]["cases"], n))
        fvc |= {f"{n}:{r.customer_id}": r.fvc for r in parts[n]["fvc"].itertuples()}
    truth, cust, cm, ev, cases = (pd.concat(x, ignore_index=True) for x in (truth, cust, cm, ev, cases))
    if (groups == "v4") != ("role" in truth):
        raise ValueError("groups='v4' is for generator-v3 datasets (hidden role column), the others for team datasets")
    truth = with_onset(truth, onset)
    eligible = ELIGIBLE_FROM
    v4 = "role" in truth
    window = WINDOW_BY_GROUP.get(groups, WINDOW_BEFORE)
    if v4 and truth.regime.nunique() > 1:
        raise ValueError("score one lead-time regime at a time: the regimes of a seed share their customers")
    meta = truth.merge(cust, on="customer_id", how="left")
    unassigned = [] if "role" in truth else sorted(set(truth.scenario_id) - set(sum(roles.values(), [])))
    res = dict(label=config.SYNTHETIC_LABEL, datasets=datasets, window_before_months=window,
               protocol="deliverables/data_intelligence/06_Phase4_Protocol.md" if v4 else "deliverables/early_detection_v3/00_Protocol.md",
               regime=str(truth.regime.iloc[0]) if v4 else None,
               groups=groups, snapshot_day=snapshot_day, code_hash=code_hash(), onset=onset if "role" in truth else "scenario",
               counts={r: int((truth.role == r).sum() if "role" in truth else truth.scenario_id.isin(v).sum()) for r, v in roles.items()}
               | dict(customers=int(len(truth))),
               unassigned_scenarios=unassigned, systems={})
    systems = list(parts[datasets[0]]["flags"])
    for s in systems:
        fires = pd.concat([prefix(parts[n]["flags"][s], n) for n in datasets], ignore_index=True)[["customer_id", "month"]]
        o = customer_outcomes(fires, truth, roles, ev, snapshot_day, window).merge(meta[["customer_id", "sector", "size_band"]], on="customer_id", how="left")
        hl = o[o.role == "healthy"]
        d = o[o.role == "decline"]
        lag = [_mi(r.first_month, fvc[r.customer_id]) for r in d.itertuples()
               if pd.notna(r.first_month) and fvc.get(r.customer_id) is not None and pd.notna(fvc.get(r.customer_id))]
        extra = {}
        if v4:
            o6 = customer_outcomes(fires, truth, roles, None, snapshot_day, WINDOW_BEFORE)
            p6 = primary_metrics(o6)
            extra = dict(chance=chance_early(fires, o, truth, window, snapshot_day),
                         chance_window6=chance_early(fires, o6, truth, WINDOW_BEFORE, snapshot_day),
                         window6={k: p6[k] for k in ("recall_early30", "recall_early60", "recall_early90", "recall_w90", "precision",
                                                     "precision_without_S09", "precision_S09_counted_false")},
                         miss_causes=miss_causes(o, truth), by_pattern=twin_breakdown(o, truth))
        res["systems"][s] = dict(
            **extra,
            primary=primary_metrics(o),
            legacy={k: _ci(d[k].sum(), len(d)) for k in ("pre90", "pre6", "w30", "w60", "w90")},
            false_alarm=_ci(hl.any_flag.sum(), len(hl)),
            false_alarm_incl_S14=_ci(o[o.role.isin(["healthy", "recovery"])].any_flag.sum(), int(o.role.isin(["healthy", "recovery"]).sum())),
            false_alerts_per_100_customer_months=dict(
                all_months=false_alerts_per_100(fires, o, cm, 0),
                detectable_months=false_alerts_per_100(fires, o, cm, eligible)),
            timing=timing_summary(o) | dict(
                median_months_first_visible_change_to_first_warning=float(np.median(lag)) if lag else None,
                first_warning_not_after_first_visible_change=int(sum(x <= 0 for x in lag))),
            recovery=recovery_outcomes(o),
            by_scenario={sc: dict(n=int(len(g)), role=g.role.iloc[0], flagged=_ci(g.any_flag.sum(), len(g)),
                                  **({k: _ci(g[k].sum(), len(g)) for k in ("early30", "early60", "early90", "w90")} if g.role.iloc[0] == "decline" else {}))
                         for sc, g in o.groupby("scenario")},
            by_sector=breakdown(o, "sector"), by_size=breakdown(o, "size_band"),
            per_dataset={n: dict(early60=_ci(g[g.role == "decline"].early60.sum(), int((g.role == "decline").sum())),
                                 w90=_ci(g[g.role == "decline"].w90.sum(), int((g.role == "decline").sum())),
                                 false_alarm=_ci(g[g.role == "healthy"].any_flag.sum(), int((g.role == "healthy").sum())))
                         for n, g in o.groupby(o.customer_id.str.split(":").str[0])})
    # precision-recall points on the WASHEEJ concern ladder (ordinal: at most five thresholds; not comparable with a continuous score)
    pts60, pts90 = [], []
    for thr in sorted(set(B.LEVEL_RANK.values()) - {0}, reverse=True):
        lv = {k for k, v in B.LEVEL_RANK.items() if v >= thr}
        f = cases[cases.concern.isin(lv)][["customer_id", "month"]]
        o = customer_outcomes(f, truth, roles, None, snapshot_day, window)
        pm = primary_metrics(o)
        lvl = [k for k, v in B.LEVEL_RANK.items() if v == thr][0]
        pts90.append(dict(threshold=thr, level=lvl, precision=pm["precision"]["rate"] or 0.0, recall=pm["recall_w90"]["rate"] or 0.0))
        pts60.append(dict(threshold=thr, level=lvl, precision=pm["precision"]["rate"] or 0.0, recall=pm["recall_early60"]["rate"] or 0.0))
    res["concern_ladder_pr"] = dict(points_w90=pts90, ap_w90=average_precision(pts90), points_early60_mixed=pts60,
                                    note="Ordinal concern ladder, at most five thresholds; step-wise AP, not comparable with a continuous model score. "
                                         "points_early60_mixed pair window precision with early60 recall (different definitions): shown, no AP computed.")
    return res


def brief_v4(res: dict) -> str:
    pct = lambda x: "n/a" if x["rate"] is None else f"{100 * x['rate']:.1f}%"
    rows = [f"| System | early30 | **early60** | chance60 | early90 | w90 | Precision (distress counted) | Precision (without distress) | "
            f"Precision (distress false) | Healthy FP | Alerts/100 cm | early60, 6-month window |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s, v in res["systems"].items():
        p = v["primary"]
        rows.append(f"| {s} | {pct(p['recall_early30'])} | **{pct(p['recall_early60'])}** | {pct(v['chance']['early60'])} | "
                    f"{pct(p['recall_early90'])} | {pct(p['recall_w90'])} | {pct(p['precision'])} | {pct(p['precision_without_S09'])} | "
                    f"{pct(p['precision_S09_counted_false'])} | {pct(v['false_alarm'])} | "
                    f"{v['false_alerts_per_100_customer_months']['detectable_months']['per_100']} | {pct(v['window6']['recall_early60'])} |")
    return (f"{res['label']}\n\nRegime **{res['regime']}**, {res['onset']} onset, window {res['window_before_months']} months. "
            f"Datasets: {', '.join(res['datasets'])} ({res['counts']})\n\n" + "\n".join(rows))


def brief(res: dict) -> str:
    if res.get("regime"):
        return brief_v4(res)
    rows = ["| System | early30 | **early60** | early90 | w90 | Precision (S09 true) | Precision (no S09) | F1 (w90, S09 true) | S09 early60 | Healthy FP | Alerts/100 cm | Median lead (d) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    pct = lambda x: "n/a" if x["rate"] is None else f"{100 * x['rate']:.1f}%"
    for s, v in res["systems"].items():
        p, t = v["primary"], v["timing"]
        rows.append(f"| {s} | {pct(p['recall_early30'])} | **{pct(p['recall_early60'])}** | {pct(p['recall_early90'])} | {pct(p['recall_w90'])} | "
                    f"{pct(p['precision'])} | {pct(p['precision_without_S09'])} | {p['f1_w90']:.3f} | {pct(p['S09_early60'])} | {pct(v['false_alarm'])} | "
                    f"{v['false_alerts_per_100_customer_months']['detectable_months']['per_100']} | {t['median_lead_days_first_warning_on_or_before_onset']} |")
    return f"{res['label']}\n\nDatasets: {', '.join(res['datasets'])} ({res['counts']})\n\n" + "\n".join(rows)


def run(datasets: list[str], tag: str, groups: str, snapshot_day: int = SNAPSHOT_DAY, workers: int = 4, onset: str = "primary") -> dict:
    res = evaluate(datasets, groups, snapshot_day, workers, onset)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"early_{tag}.json").write_text(json.dumps(B._jsonable(res), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    (OUT / f"early_{tag}.md").write_text(brief(res) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--groups", choices=sorted(GROUPS), default="v2")
    ap.add_argument("--snapshot-day", type=int, default=SNAPSHOT_DAY)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--onset", choices=ONSETS, default="primary")
    ap.add_argument("--allow-v4-validation", action="store_true",
                    help="protocol 06: v3 validation data are scored only together with a frozen candidate")
    a = ap.parse_args()
    if not a.allow_v4_validation and any(n.startswith("team_v4_") and ("_val" in n or "_test" in n) for n in a.datasets):
        raise SystemExit("refused: v3 validation or test data; see deliverables/data_intelligence/06_Phase4_Protocol.md section 3")
    print(brief(run(a.datasets, a.tag, a.groups, a.snapshot_day, a.workers, a.onset)))

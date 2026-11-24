"""How much 60-day early detection does the synthetic data allow at all? An upper-bound (oracle) study. SYNTHETIC DATA ONLY.

  python -m eval.early_ceiling --datasets team_v2s_dev1 team_v2s_dev2 --groups v2s

For each declining customer it asks whether ANY signal existed early enough for a strict early60 warning:
  data     the scenario's key metric moved (eval/team_eval.first_visible_change: 15% fall or doubling against the customer's
           own months onset-12..onset-6, two months running); a detector needs the second month, so the signal counts as
           available when month fvc+1 is delivered.
  note     a dated RM note or interaction whose generator kind signals a move or a risk (scenario-neutral list below),
           available on its event date.
The same note kinds are counted on healthy customers to show what such a signal costs in false alarms.
This is an ORACLE: it knows which metric to look at per scenario and reads the generator's note kinds through their texts.
It bounds what a detector could reach on this generator; it is not a detector and not a product number.
"""
from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from eval import early_eval as E
from eval import team_eval as TE
from eval.team_eval import first_visible_change
from washeej import config
from washeej.sim import team_generator_v2 as G

SIGNAL_KINDS = ["payroll_offer", "price", "mdr", "deposit_rate", "credit_inquiry", "clearance", "service_fail", "users_removed",
                "mgmt", "distress", "statement"]
# team_eval.KEY has no entry for S15 and S16 (added in v2); their mechanisms from the generator, eval-side only
TE.KEY.setdefault("S15", [("inflow_amount", -1), ("own_transfer_out_other_banks", +1)])
TE.KEY.setdefault("S16", [("payroll_employees", -1)])
TEXT_KIND = {t: k for k, v in G.TXT.items() if k in SIGNAL_KINDS for _, t in v}


def study(name: str, roles: dict, days: int = 60) -> pd.DataFrame:
    base = config.SYNTH / name
    truth = pd.read_parquet(base / "hidden" / "truth_hidden.parquet")
    monthly = pd.read_parquet(base / "public" / "monthly.parquet")
    events = pd.read_parquet(base / "public" / "events.parquet", columns=["customer_id", "event_date", "text_ar"])
    events = events.assign(kind=events.text_ar.map(TEXT_KIND)).dropna(subset=["kind"])
    rows = []
    for r in truth.itertuples():
        role = E._role(r.scenario_id, roles)
        on = r.change_onset_month
        data_lead = None
        if role == "decline":
            f = first_visible_change(monthly[monthly.customer_id == r.customer_id], r.scenario_id, on)
            if f is not None:
                data_lead = E.lead_days(f + pd.DateOffset(months=1), on)
        ev = events[events.customer_id == r.customer_id]
        if role == "decline":
            ev = ev[ev.event_date >= on - pd.DateOffset(months=6)]          # same valid window as the data signal
            note_lead = max(((on - d).days for d in ev.event_date), default=None)
            kinds = sorted(set(ev[(on - ev.event_date).dt.days >= days].kind))
        else:
            note_lead, kinds = None, sorted(set(ev.kind))
        rows.append(dict(dataset=name, customer_id=r.customer_id, scenario=r.scenario_id, role=role,
                         data_lead=data_lead, note_lead=note_lead, early_note_kinds=",".join(kinds),
                         healthy_any_signal_note=role == "healthy" and len(ev) > 0))
    return pd.DataFrame(rows)


def summarise(d: pd.DataFrame, days: int = 60) -> dict:
    dec, hl = d[d.role == "decline"], d[d.role == "healthy"]
    data_ok = dec.data_lead.fillna(-999) >= days
    note_ok = dec.note_lead.fillna(-999) >= days
    by = {}
    for s, g in dec.groupby("scenario"):
        a, b = g.data_lead.fillna(-999) >= days, g.note_lead.fillna(-999) >= days
        by[s] = dict(n=int(len(g)), data=round(float(a.mean()), 3), note=round(float(b.mean()), 3), either=round(float((a | b).mean()), 3))
    kinds_h = hl[hl.healthy_any_signal_note]
    return dict(label=config.SYNTHETIC_LABEL, days=days, decline_n=int(len(dec)), healthy_n=int(len(hl)),
                ceiling_data=E._ci(int(data_ok.sum()), len(dec)), ceiling_note=E._ci(int(note_ok.sum()), len(dec)),
                ceiling_either=E._ci(int((data_ok | note_ok).sum()), len(dec)),
                healthy_with_a_signal_note_any_time=E._ci(len(kinds_h), len(hl)), by_scenario=by)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--groups", choices=sorted(E.GROUPS), default="v2s")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    d = pd.concat([study(n, E.GROUPS[a.groups], a.days) for n in a.datasets], ignore_index=True)
    res = summarise(d, a.days) | dict(datasets=a.datasets)
    if a.tag:
        E.OUT.mkdir(parents=True, exist_ok=True)
        (E.OUT / f"ceiling_{a.tag}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


# ===================================================================================== per-indicator scan
SCAN = [("inflow_amount", -1), ("inflow_count", -1), ("outflow_amount", -1), ("avg_balance", -1), ("eom_balance", -1),
        ("payroll_amount", -1), ("payroll_employees", -1), ("card_sales", -1), ("active_pos_terminals", -1),
        ("own_transfer_out_other_banks", +1), ("loan_outstanding", -1), ("utilization", -1), ("utilization", +1),
        ("dpd_days", +1), ("active_products", -1), ("digital_logins", -1), ("active_users", -1), ("failed_txn_count", +1)]


def _move(s: pd.Series, base: pd.Series, sign: int) -> pd.Series:
    b = base.median()
    if sign < 0:
        h = (s <= 0.85 * b) if b > 0 else pd.Series(False, index=s.index)
    else:
        h = (s >= 2 * max(b, 1.0)) if b == b else pd.Series(False, index=s.index)
    h = h.fillna(False).astype(bool)
    return h & h.shift(-1, fill_value=False)


def indicator_scan(name: str, roles: dict, days: int = 60) -> pd.DataFrame:
    """For each raw field: did it move (15% fall or doubling, two months running, against the customer's own months
    onset-12..onset-6) early enough for a strict `days` lead? Healthy customers use their own onset if they have one,
    else month index 18, and count a move anywhere in onset-8..onset+2 (the false-alarm cost of the same rule)."""
    base = config.SYNTH / name
    truth = pd.read_parquet(base / "hidden" / "truth_hidden.parquet")
    m = pd.read_parquet(base / "public" / "monthly.parquet")
    m = m.assign(card_sales=m.pos_volume + m.ecom_volume)
    months = sorted(m.month.unique())
    rows = []
    for r in truth.itertuples():
        role = E._role(r.scenario_id, roles)
        if role not in ("decline", "healthy"):
            continue
        on = r.change_onset_month if pd.notna(r.change_onset_month) else months[18]
        g = m[m.customer_id == r.customer_id].set_index("month").sort_index()
        b = g[(g.index >= on - pd.DateOffset(months=12)) & (g.index <= on - pd.DateOffset(months=6))]
        w = g[(g.index >= on - pd.DateOffset(months=8)) & (g.index <= on + pd.DateOffset(months=2))]
        for col, sign in SCAN:
            hit = _move(w[col], b[col], sign)
            first = hit.idxmax() if hit.any() else None
            early = first is not None and E.lead_days(first + pd.DateOffset(months=1), on) >= days
            rows.append(dict(dataset=name, customer_id=r.customer_id, scenario=r.scenario_id, role=role,
                             indicator=f"{col} {'fall' if sign < 0 else 'rise'}", any_move=first is not None, early=early))
    return pd.DataFrame(rows)


def indicator_table(d: pd.DataFrame) -> pd.DataFrame:
    dec, hl = d[d.role == "decline"], d[d.role == "healthy"]
    t = pd.DataFrame(dict(decline_early=dec.groupby("indicator").early.mean(), decline_any_by_w90=dec.groupby("indicator").any_move.mean(),
                          healthy_move=hl.groupby("indicator").any_move.mean()))
    return t.round(3).sort_values("decline_early", ascending=False)

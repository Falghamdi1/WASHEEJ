"""WASHEEJ | وشيج - relationship manager workstation (Streamlit). SYNTHETIC DATA ONLY.

Run:  streamlit run app/app.py
Everything runs locally: data, detection, diagnosis, gate, and (optionally) a local open-weight model.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.i18n import REASONS, SECTORS, t  # noqa: E402
from washeej import config  # noqa: E402
from washeej.agent import investigate  # noqa: E402
from washeej.calendar import events_in_window, weekly_features  # noqa: E402
from washeej.context import PRIMARY, DataContext  # noqa: E402
from washeej.playbook import PLAYBOOK, actions_for  # noqa: E402
from washeej.schemas import Verdict  # noqa: E402
from washeej.taxonomy import PRODUCTS  # noqa: E402
from washeej.workflow import (DEFAULT_WEEKLY_BUDGET, DecisionLog, build_queue, recommendation_context,  # noqa: E402
                              report_hash)
from washeej.team.context import TEAM_DATASETS, TeamContext  # noqa: E402
from washeej.team.outcome import outcome_after_monthly  # noqa: E402
from washeej.team.tools import MEAS_NAME, _trigger  # noqa: E402

st.set_page_config(page_title="WASHEEJ | وشيج", layout="wide", initial_sidebar_state="collapsed")

NAVY, BLUE, INK, SLATE, PANEL, RULE = "#0B1F3A", "#2F6FDE", "#0F172A", "#5B6B80", "#F3F5F8", "#D9E0EA"
VCOL = {"seasonal": "#0E9384", "contraction": "#B86E00", "deterioration": "#C0392B", "inconclusive": "#5B6B80"}
GOLD = "#F1C27D"
# datasets: the weekly ledger (dev) and the monthly team-schema datasets that have been loaded (Stage 2)
AVAILABLE = ["dev"] + [n for n in TEAM_DATASETS if (config.SYNTH / n / "public" / "monthly.parquet").exists()]

# ------------------------------------------------------------------------------------------ state
ss = st.session_state
_qp = st.query_params            # optional deep link: ?lang=ar&engine=local (read once per session)
ss.setdefault("lang", _qp.get("lang", "en") if _qp.get("lang") in ("en", "ar") else "en")
ss.setdefault("engine", _qp.get("engine", "template") if _qp.get("engine") in ("template", "local") else "template")
ss.setdefault("selected", None)
ss.setdefault("dataset", _qp.get("dataset") if _qp.get("dataset") in AVAILABLE else "dev")
ss.setdefault("flash", None)
L = ss.lang
RTL = L == "ar"


def css():
    d = "rtl" if RTL else "ltr"
    st.markdown(f"""
<style>
:root {{ --navy:{NAVY}; --blue:{BLUE}; --ink:{INK}; --slate:{SLATE}; --panel:{PANEL}; --rule:{RULE}; }}
html, body, [class*="css"], .stMarkdown, .stDataFrame, button, input, select, textarea {{
  font-family: Arial, "Segoe UI", "IBM Plex Sans Arabic", Tahoma, sans-serif; }}
.block-container {{ padding: 0 1.25rem 2rem 1.25rem; max-width: 1680px; }}
header[data-testid="stHeader"] {{ display:none; }}
::selection {{ background: #D6E4FB; color: var(--ink); }}
* {{ font-variant-numeric: tabular-nums; }}
.wj-banner {{ background:#FFF4E0; color:#5C3A00; border-bottom:1px solid #E8C98E; padding:.45rem 1.25rem; margin:0 -1.25rem;
  font-size:.82rem; font-weight:600; direction:{d}; }}
.wj-head {{ background:var(--navy); color:#fff; margin:0 -1.25rem .9rem -1.25rem; padding:.9rem 1.25rem; display:flex;
  align-items:baseline; gap:1.25rem; direction:{d}; }}
.wj-mark {{ font-size:1.35rem; font-weight:700; letter-spacing:.02em; white-space:nowrap; }}
.wj-mark .bar {{ color:var(--blue); padding:0 .35rem; }}
.wj-tag {{ color:#D6E4FB; font-size:.88rem; }}
.wj-sheet {{ background:#fff; border:1px solid var(--rule); border-radius:6px; padding:1rem 1.15rem; direction:{d};
  box-shadow: 0 1px 2px rgba(15,23,42,.05); }}
.wj-h {{ font-size:.95rem; font-weight:700; color:var(--ink); margin:0 0 .55rem 0; }}
.wj-sub {{ color:var(--slate); font-size:.8rem; }}
.wj-verdict {{ display:flex; align-items:center; gap:.8rem; flex-wrap:wrap; }}
.wj-chip {{ display:inline-block; color:#fff; border-radius:999px; padding:.28rem .8rem; font-weight:700; font-size:.92rem; }}
.wj-meta {{ color:var(--slate); font-size:.85rem; }}
.wj-meta b {{ color:var(--ink); font-weight:600; }}
.wj-headline {{ font-size:1.3rem; font-weight:700; color:var(--ink); margin:.4rem 0 .2rem 0; line-height:1.3; }}
.wj-hyp {{ display:grid; grid-template-columns: 11rem 1fr 11.5rem; gap:.35rem .7rem; align-items:center; font-size:.86rem; }}
.wj-track {{ background:#E6EBF2; height:.55rem; border-radius:3px; overflow:hidden; }}
.wj-fill {{ height:100%; border-radius:3px; }}
.wj-num {{ color:var(--slate); font-size:.78rem; text-align:end; }}
.wj-gate {{ border-radius:6px; padding:.7rem .85rem; font-size:.86rem; line-height:1.4; }}
.wj-gate.pass {{ background:#E7F5F2; color:#0B5E54; border:1px solid #9FD6CC; }}
.wj-gate.block {{ background:#FBEAEA; color:#7E1F15; border:1px solid #E8AFA8; }}
.wj-gate .t {{ font-weight:700; display:block; margin-bottom:.15rem; }}
.wj-ledger {{ display:grid; grid-template-columns: 1fr 1fr 1fr; gap:1rem; }}
.wj-col h4 {{ font-size:.84rem; font-weight:700; margin:0 0 .45rem 0; padding-bottom:.3rem; border-bottom:1px solid var(--rule); }}
.wj-item {{ font-size:.84rem; color:var(--ink); line-height:1.4; padding:.45rem 0; border-bottom:1px solid #EEF2F7; }}
.wj-item:last-child {{ border-bottom:none; }}
.wj-prov {{ display:flex; gap:.4rem; align-items:center; margin-top:.25rem; flex-wrap:wrap; }}
.wj-id {{ font-family: Consolas, "Courier New", monospace; font-size:.72rem; background:#EEF2F7; color:#33435A; padding:.05rem .35rem; border-radius:3px; }}
.wj-tool {{ font-size:.72rem; color:var(--slate); }}
.wj-str {{ font-size:.72rem; color:var(--slate); }}
.wj-kind {{ font-size:.7rem; font-weight:700; text-transform:uppercase; letter-spacing:.04em; color:var(--slate); min-width:5.5rem; display:inline-block; }}
.wj-stmt {{ font-size:.86rem; padding:.35rem 0; border-bottom:1px solid #EEF2F7; line-height:1.45; }}
.wj-steps {{ margin:.2rem 0 .4rem 1.1rem; padding:0; font-size:.86rem; }}
.wj-never {{ font-size:.78rem; color:#7E1F15; }}
.wj-pills span {{ display:inline-block; font-size:.75rem; border:1px solid var(--rule); border-radius:999px; padding:.05rem .5rem; margin:.1rem .2rem .1rem 0; background:#fff; }}
.wj-pills span.hot {{ border-color:#C0392B; color:#7E1F15; background:#FBEAEA; }}
.wj-queue-note {{ font-size:.8rem; color:var(--slate); margin:.1rem 0 .5rem 0; }}
div[data-testid="stDataFrame"] {{ border:1px solid var(--rule); border-radius:6px; }}
.stButton>button {{ border-radius:6px; font-weight:600; }}
.stButton>button[kind="primary"] {{ background:var(--blue); border-color:var(--blue); }}
.stButton>button:focus-visible {{ outline:2px solid var(--blue); outline-offset:2px; }}
section.main > div {{ direction:{d}; }}
.wj-item, .wj-stmt, .wj-headline, .wj-steps li, .wj-never, .wj-sub, .wj-gate div {{ unicode-bidi: plaintext; }}
bdi {{ unicode-bidi: isolate; }}
</style>""", unsafe_allow_html=True)


def esc(x) -> str:
    return html.escape(str(x))


# ------------------------------------------------------------------------------------------ data
@st.cache_resource(show_spinner=False)
def load_context(name: str):
    return TeamContext.load(name) if name in TEAM_DATASETS else DataContext.load(name)


def get_investigation(ctx, alert, engine, lang):
    key = (ctx.name, alert.alert_id, engine, lang)
    store = ss.setdefault("inv_cache", {})
    if key not in store:
        store[key] = investigate(ctx, alert, mode="local" if engine == "local" else "template", language=lang)
    return store[key]


def decision_log() -> DecisionLog:
    base = config.SYNTH / DATASET if DATASET in TEAM_DATASETS else config.dataset_dir(DATASET)
    return DecisionLog(base / "workspace" / "decisions.jsonl")


# ------------------------------------------------------------------------------------------ header
css()
st.markdown(f'<div class="wj-banner">{esc(t("banner", L))}</div>', unsafe_allow_html=True)
st.markdown(f'<div class="wj-head"><span class="wj-mark">WASHEEJ<span class="bar">|</span>وشيج</span>'
            f'<span class="wj-tag">{esc(t("tagline", L))}</span></div>', unsafe_allow_html=True)

DATASET = st.selectbox(t("dataset", L), AVAILABLE, index=AVAILABLE.index(ss.dataset), key="dataset_ctl",
                       format_func=lambda k: t("ds_" + k, L))
if DATASET != ss.dataset:
    ss.dataset, ss.selected = DATASET, None
MONTHLY = DATASET in TEAM_DATASETS
with st.spinner(t("loading_team" if MONTHLY else "loading", L)):
    ctx = load_context(DATASET)

rms = sorted(ctx.customers.rm_id.unique())
weeks = sorted({a.as_of for a in ctx.alerts})
c1, c2, c3, c4 = st.columns([1.1, 1.1, 1.3, 1.1])
with c1:
    rm = st.selectbox(t("rm", L), rms, key="rm")
with c2:
    counts = pd.Series([a.as_of for a in ctx.alerts if ctx.customer(a.customer_id).rm_id == rm]).value_counts()
    default_week = counts.idxmax() if len(counts) else weeks[-1]   # busiest week for this RM
    wk = st.selectbox(t("month" if MONTHLY else "week", L), weeks, index=weeks.index(default_week), key=f"week_{DATASET}_{rm}",
                      format_func=lambda d: f"{d:%d %b %Y}  ({int(counts.get(d, 0))})")
with c3:
    eng = st.segmented_control(t("engine", L), ["template", "local"], default=ss.engine, key="engine_ctl",
                               format_func=lambda k: t("engine_" + k, L))
    ss.engine = eng or "template"
with c4:
    lang = st.segmented_control("Language / اللغة", ["en", "ar"], default=L, key="lang_ctl",
                                format_func=lambda k: "English" if k == "en" else "العربية")
    if lang and lang != L:
        ss.lang = lang
        st.rerun()

tab_work, tab_port, tab_bench = st.tabs([t("tab_work", L), t("tab_portfolio", L), t("tab_bench", L)])


def vname(v: str) -> str:
    return t(v, L)


def sector_name(s: str) -> str:
    return SECTORS.get(s, {}).get(L, s)


# ------------------------------------------------------------------------------------------ chart
def monthly_chart(alert, dx):
    """Monthly team-schema data: the measure behind the case, its expected value and range."""
    cid, meas = alert.customer_id, _trigger(alert)
    pred = ctx.preds[PRIMARY]
    s = pred[(pred.customer_id == cid) & (pred.measure == meas)].sort_values("week_start")
    start = pd.Timestamp(alert.window.start) - pd.DateOffset(months=14)
    end = pd.Timestamp(alert.as_of)       # what the RM could know on the case date; later months belong to the outcome panel
    s = s[(s.week_start >= start) & (s.week_start <= end)]
    fig = go.Figure()
    for m in pd.date_range(start, end, freq="MS"):
        if events_in_window(m, m + pd.offsets.MonthEnd(0)):
            fig.add_vrect(x0=m, x1=m + pd.offsets.MonthEnd(0), fillcolor=GOLD, opacity=0.28, line_width=0, layer="below")
    fig.add_vrect(x0=pd.Timestamp(alert.window.start), x1=pd.Timestamp(alert.window.end), fillcolor=VCOL[dx.verdict.value],
                  opacity=0.14, line_width=0, layer="below")
    e = s.dropna(subset=["yhat"])
    if len(e):
        upper = np.maximum(np.exp(e.yhat + e.sigma) - e.c, 0)
        fig.add_trace(go.Scatter(x=e.week_start, y=upper, line=dict(width=0), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=e.week_start, y=e.lower_sar, fill="tonexty", fillcolor="rgba(47,111,222,0.12)", line=dict(width=0),
                                 name=t("chart_band", L), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=e.week_start, y=e.expected_sar, line=dict(color=BLUE, width=1.5, dash="dot"), name=t("chart_expected_m", L)))
    if meas == "inflow_amount":
        out = ctx.panel[(ctx.panel.customer_id == cid) & (ctx.panel.measure == "operating_out") & (ctx.panel.week_start >= start)
                        & (ctx.panel.week_start <= end)]
        fig.add_trace(go.Scatter(x=out.week_start, y=out.value_sar, line=dict(color="#B86E00", width=1.2), opacity=0.75, name=t("chart_out", L)))
    fig.add_trace(go.Scatter(x=s.week_start, y=s.value_sar, mode="lines+markers", line=dict(color=INK, width=2.2),
                             name=MEAS_NAME.get(meas, meas)))
    fig.update_layout(height=290, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="#fff", paper_bgcolor="#fff",
                      legend=dict(orientation="h", y=-0.18, x=0, font=dict(size=11)), hovermode="x unified",
                      font=dict(family="Arial, Segoe UI, sans-serif", color=INK, size=11))
    fig.update_yaxes(gridcolor="#EEF2F7", tickformat="~s", title=None, zeroline=False)
    fig.update_xaxes(gridcolor="#F5F7FA")
    return fig


def interactions_html(alert) -> str:
    """Original Arabic text (right-to-left) next to WASHEEJ's reading of it. Text is shown, never altered."""
    e = ctx.events_upto(alert.customer_id, alert.as_of, days=120)
    if e.empty:
        return f'<div class="wj-sheet"><div class="wj-h">{esc(t("interactions", L))}</div><div class="wj-sub">{esc(t("int_none", L))}</div></div>'
    rows = []
    for r in e.itertuples():
        flag = f' &middot; <b style="color:#7E1F15">{esc(t("other_bank", L))}</b>' if r.other_bank_reference else ""
        rows.append(f'<div class="wj-item"><div dir="rtl" lang="ar" style="text-align:right;unicode-bidi:isolate;font-size:.95rem">{esc(r.text_ar)}</div>'
                    f'<div class="wj-prov"><span class="wj-id">{esc(r.event_id)}</span><span><bdi>{r.event_date:%Y-%m-%d}</bdi></span>'
                    f'<span class="wj-tool">{esc(r.event_type)}</span><span>{esc(r.intent)} / {esc(r.sentiment)}{flag}</span>'
                    f'<span class="wj-str">workbook: {esc(r.sentiment_workbook)}</span></div></div>')
    return (f'<div class="wj-sheet" style="margin-top:.6rem"><div class="wj-h">{esc(t("interactions", L))}</div>'
            f'<div class="wj-sub">{esc(t("int_cols", L))}</div>' + "".join(rows) + "</div>")


def activity_chart(alert, dx):
    cid = alert.customer_id
    pred = ctx.preds[PRIMARY]
    s = pred[(pred.customer_id == cid) & (pred.measure == "collections_total")].sort_values("week_start")
    hist = ctx.panel[(ctx.panel.customer_id == cid) & (ctx.panel.measure == "collections_total")].copy()
    hist["week_start"] = pd.to_datetime(hist.week_start)
    start = pd.Timestamp(alert.window.start) - pd.Timedelta(weeks=60)
    end = pd.Timestamp(alert.as_of) + pd.Timedelta(weeks=10)
    hist = hist[(hist.week_start >= start) & (hist.week_start <= end)]
    s = s[(s.week_start >= start) & (s.week_start <= end)]
    out = ctx.panel[(ctx.panel.customer_id == cid) & (ctx.panel.measure == "operating_out")].copy()
    out["week_start"] = pd.to_datetime(out.week_start)
    out = out[(out.week_start >= start) & (out.week_start <= end)]
    fig = go.Figure()
    feats = weekly_features(pd.date_range(start, end, freq="7D") - pd.Timedelta(days=0))
    for w, r in feats.iterrows():
        if r.event:
            fig.add_vrect(x0=w, x1=w + pd.Timedelta(days=7), fillcolor=GOLD, opacity=0.28, line_width=0, layer="below")
    fig.add_vrect(x0=pd.Timestamp(alert.window.start), x1=pd.Timestamp(alert.window.end), fillcolor=VCOL[dx.verdict.value],
                  opacity=0.14, line_width=0, layer="below")
    if len(s):
        c = np.exp(s.y) - s.value_sar
        upper = np.maximum(np.exp(s.yhat + s.sigma) - c, 0)
        fig.add_trace(go.Scatter(x=s.week_start, y=upper, line=dict(width=0), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=s.week_start, y=s.lower_sar, fill="tonexty", fillcolor="rgba(47,111,222,0.12)", line=dict(width=0),
                                 name=t("chart_band", L), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=s.week_start, y=s.expected_sar, line=dict(color=BLUE, width=1.5, dash="dot"), name=t("chart_expected", L)))
    fig.add_trace(go.Scatter(x=out.week_start, y=out.value_sar, line=dict(color="#B86E00", width=1.2), opacity=0.75, name=t("chart_out", L)))
    fig.add_trace(go.Scatter(x=hist.week_start, y=hist.value_sar, line=dict(color=INK, width=2.2), name=t("chart_actual", L)))
    fig.update_layout(height=290, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="#fff", paper_bgcolor="#fff",
                      legend=dict(orientation="h", y=-0.18, x=0, font=dict(size=11)), hovermode="x unified",
                      font=dict(family="Arial, Segoe UI, sans-serif", color=INK, size=11))
    fig.update_yaxes(gridcolor="#EEF2F7", tickformat="~s", title=None, zeroline=False)
    fig.update_xaxes(gridcolor="#F5F7FA")
    return fig


# ------------------------------------------------------------------------------------------ dossier pieces
def hypotheses_html(dx) -> str:
    rows = []
    for h in sorted(dx.hypotheses, key=lambda h: ["seasonal", "contraction", "deterioration"].index(h.name)):
        w = max(h.score * 100, 1.5)
        rows.append(f'<div>{esc(vname(h.name))}</div><div class="wj-track"><div class="wj-fill" style="width:{w:.0f}%;'
                    f'background:{VCOL[h.name]}"></div></div><div class="wj-num"><b style="color:{INK}">{h.score:.2f}</b> &middot; '
                    f'{esc(t("for", L))} {h.support:.2f} &middot; {esc(t("against", L))} {h.against:.2f}</div>')
    return (f'<div class="wj-sheet"><div class="wj-h">{esc(t("hypotheses", L))}</div><div class="wj-hyp">{"".join(rows)}</div>'
            f'<div class="wj-sub" style="margin-top:.5rem">{esc(t("hyp_note", L))} {esc(dx.rule)}</div></div>')


def gate_html(inv) -> str:
    ok = inv.gate.passed
    who = inv.model if inv.mode == "local" and inv.model else t("engine_template", L)
    body = esc(t("gate_pass" if ok else "gate_block", L))
    fails = "".join(f"<div>{esc(f)}</div>" for f in inv.gate.failures[:4])
    fb = f'<div class="wj-sub" style="margin-top:.35rem">{esc(t("local_fallback", L, e=inv.llm_error))}</div>' if inv.llm_error else ""
    return (f'<div class="wj-gate {"pass" if ok else "block"}"><span class="t">{esc(t("gate", L))}</span>{body}{fails}'
            f'<div class="wj-sub" style="margin-top:.35rem">{esc(t("written_by", L))}: {esc(who)}</div>{fb}</div>')


def ledger_html(dx) -> str:
    lead = dx.verdict.value if dx.verdict != Verdict.INCONCLUSIVE else max(dx.hypotheses, key=lambda h: h.score).name
    fors = [e for e in dx.evidence if e.available and e.direction == "for" and e.hypothesis == lead]
    against = [e for e in dx.evidence if e.available and ((e.hypothesis == lead and e.direction == "against")
                                                          or (e.hypothesis not in (lead, "none") and e.direction == "for"))]
    missing_ev = [e for e in dx.evidence if not e.available]

    def item(e):
        tag = "" if e.hypothesis in (lead, "none") else f' &middot; {esc(t("for", L))} {esc(vname(e.hypothesis))}'
        return (f'<div class="wj-item">{esc(e.text)}<div class="wj-prov"><span class="wj-id">{esc(e.evidence_id)}</span>'
                f'<span class="wj-tool">{esc(e.tool)}</span><span class="wj-str">strength {e.strength:.2f}{tag}</span></div></div>')

    def col(title, color, items, extra=()):
        body = "".join(item(e) for e in items) + "".join(f'<div class="wj-item">{esc(m)}</div>' for m in extra)
        empty = f'<div class="wj-item wj-sub">{esc(t("ledger_none", L))}</div>'
        return f'<div class="wj-col"><h4 style="color:{color}">{esc(title)}</h4>{body or empty}</div>'
    missing_txt = [m for m in dx.missing_evidence if m not in {e.text for e in missing_ev}]
    return (f'<div class="wj-sheet"><div class="wj-h">{esc(t("ledger", L))}</div><div class="wj-ledger">'
            + col(t("ledger_for", L, h=vname(lead)), "#0B5E54", sorted(fors, key=lambda e: -e.strength))
            + col(t("ledger_against", L, h=vname(lead)), "#7E1F15", sorted(against, key=lambda e: -e.strength))
            + col(t("ledger_missing", L), SLATE, missing_ev, missing_txt)
            + "</div></div>")


def report_html(inv) -> str:
    r = inv.report
    rows = "".join(f'<div class="wj-stmt"><span class="wj-kind">{esc(t("kind_" + s.kind, L))}</span> {esc(s.text)} '
                   + "".join(f'<span class="wj-id">{esc(i)}</span> ' for i in s.evidence_ids) + "</div>" for s in r.statements)
    note = t("report_lang_note", L) if (L == "ar" and inv.mode != "local") else ""
    return (f'<div class="wj-sheet"><div class="wj-h">{esc(t("report", L))}</div>{rows}'
            + (f'<div class="wj-sub" style="margin-top:.4rem">{esc(note)}</div>' if note else "") + "</div>")


def action_html(rc) -> str:
    steps = "".join(f"<li>{esc(s)}</li>" for s in rc.steps)
    never = " &middot; ".join(esc(n) for n in rc.never)
    def pills(items, hot=()):
        return "".join(f'<span class="{"hot" if p in hot else ""}" title="{esc(p)}">{esc(PRODUCTS[p].name if p in PRODUCTS else p)}</span>'
                       for p in items) or "&mdash;"
    return (f'<div class="wj-sheet"><div class="wj-h">{esc(t("action", L))}: {esc(rc.action_title)} '
            f'<span class="wj-id">{esc(rc.action_id)}</span></div><ol class="wj-steps">{steps}</ol>'
            f'<div class="wj-never"><b>{esc(t("never", L))}:</b> {never}</div>'
            f'<div class="wj-pills" style="margin-top:.6rem"><span style="border:none;padding-left:0"><b>{esc(t("affected", L))}</b></span>{pills(rc.affected_products, rc.affected_products)}</div>'
            f'<div class="wj-pills"><span style="border:none;padding-left:0"><b>{esc(t("adopted", L))}</b></span>{pills(rc.adopted_products, rc.affected_products)}</div>'
            f'<div class="wj-pills"><span style="border:none;padding-left:0"><b>{esc(t("eligible", L))}</b></span>{pills(rc.eligible_not_adopted)}</div>'
            f'<div class="wj-sub" style="margin-top:.3rem">{esc(rc.eligibility_note)}</div></div>')


# ------------------------------------------------------------------------------------------ workstation
with tab_work:
    week_alerts = [a for a in ctx.alerts if a.as_of == wk and ctx.customer(a.customer_id).rm_id == rm]
    invs = {a.alert_id: get_investigation(ctx, a, "template", "en") for a in week_alerts}   # queue uses deterministic diagnosis
    rm_of = ctx.customers.set_index("customer_id").rm_id.to_dict()
    queue = build_queue([(a, invs[a.alert_id].diagnosis) for a in week_alerts], rm_of, DEFAULT_WEEKLY_BUDGET)
    seasonal_closed = [a for a in week_alerts if invs[a.alert_id].diagnosis.verdict == Verdict.SEASONAL]
    log = decision_log()
    latest = log.latest()
    decided = dict(zip(latest.alert_id, latest.decision)) if len(latest) else {}

    left, right = st.columns([0.36, 0.64], gap="medium")
    with left:
        st.markdown(f'<div class="wj-h">{esc(t("queue", L))}</div>', unsafe_allow_html=True)
        k = sum(q.in_budget for q in queue)
        st.markdown(f'<div class="wj-queue-note">{esc(t("budget", L, n=DEFAULT_WEEKLY_BUDGET, k=k, o=len(queue) - k))}</div>',
                    unsafe_allow_html=True)
        if not queue:
            st.info(t("queue_empty", L))
        else:
            ids = [q.alert_id for q in queue]
            if ss.selected not in ids:
                ss.selected = next((i for i in ids if i not in decided), ids[0])
            df = pd.DataFrame([{
                t("col_rank", L): q.rank_for_rm,
                t("col_customer", L): q.customer_id,
                t("col_verdict", L): vname(q.verdict.value) + ("" if q.tier == "alert" else f" ({t('tier_watch', L)})"),
                t("col_priority", L): q.priority,
                t("col_status", L): (t(decided[q.alert_id], L) if q.alert_id in decided else t("open", L))
                                    + " · " + (t("in_budget", L) if q.in_budget else t("over_budget", L)),
            } for q in queue])
            vcol = t("col_verdict", L)

            def color(v):
                for key, c in VCOL.items():
                    if v.startswith(t(key, L)):
                        return f"color:{c};font-weight:700"
                return ""
            styled = df.style.map(color, subset=[vcol]).format({t("col_priority", L): "{:,.0f}"})
            sel = st.dataframe(styled, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                               height=min(38 * (len(df) + 1) + 4, 460), key=f"queue_{rm}_{wk}_{L}")
            rows = sel.selection.rows if sel and sel.selection else []
            if rows:
                ss.selected = ids[rows[0]]
        if seasonal_closed:
            st.markdown(f'<div class="wj-queue-note" style="margin-top:.6rem">{len(seasonal_closed)} &middot; '
                        f'{esc(t("seasonal_closed", L))}</div>', unsafe_allow_html=True)

    with right:
        if queue:
            alert = next(a for a in week_alerts if a.alert_id == ss.selected)
            inv = get_investigation(ctx, alert, ss.engine, L)
            dx, rep = inv.diagnosis, inv.report
            cust = ctx.customer(alert.customer_id)
            v = rep.verdict.value
            if ss.flash:
                st.success(ss.flash)
                ss.flash = None
            st.markdown(
                f'<div class="wj-sheet"><div class="wj-verdict"><span class="wj-chip" style="background:{VCOL[v]}">{esc(vname(v))}</span>'
                f'<span class="wj-meta"><b>{esc(alert.customer_id)}</b> &middot; {esc(sector_name(cust.sector))} &middot; {esc(cust.size_band)}'
                f' &middot; {esc(t("tier_" + alert.tier, L))}</span></div>'
                f'<div class="wj-headline">{esc(rep.headline)}</div>'
                f'<div class="wj-meta">{esc(t("confidence", L))}: <b>{esc(t("conf_" + rep.confidence, L))}</b> &middot; '
                f'{esc(t("scope", L))}: <b>{esc(t("scope_" + dx.scope, L))}</b> &middot; {esc(t("persistence", L))}: '
                f'<b>{esc(t("pers_" + dx.persistence, L))}</b> &middot; {esc(t("window", L))}: <b><bdi>{alert.window.start:%d %b}</bdi> '
                f'{"إلى" if RTL else "to"} <bdi>{alert.window.end:%d %b %Y}</bdi></b> &middot; <bdi>{esc(alert.trigger_measure)}</bdi></div></div>',
                unsafe_allow_html=True)
            h1, h2 = st.columns([0.62, 0.38], gap="small")
            with h1:
                st.markdown(hypotheses_html(dx), unsafe_allow_html=True)
            with h2:
                st.markdown(gate_html(inv), unsafe_allow_html=True)
            title = t("chart_m", L, m=MEAS_NAME.get(_trigger(alert), "")) if MONTHLY else t("chart", L)
            st.markdown(f'<div class="wj-h" style="margin-top:.8rem">{esc(title)}</div>', unsafe_allow_html=True)
            st.plotly_chart(monthly_chart(alert, dx) if MONTHLY else activity_chart(alert, dx), use_container_width=True,
                            config={"displayModeBar": False})
            st.markdown(f'<div class="wj-sub" style="margin:-.4rem 0 .7rem 0">{esc(t("chart_events_m" if MONTHLY else "chart_events", L))}</div>',
                        unsafe_allow_html=True)
            st.markdown(ledger_html(dx), unsafe_allow_html=True)
            a1, a2 = st.columns([0.5, 0.5], gap="small")
            with a1:
                st.markdown(report_html(inv), unsafe_allow_html=True)
            rc = recommendation_context(ctx, alert, dx, rep)
            with a2:
                st.markdown(action_html(rc), unsafe_allow_html=True)
            if MONTHLY:
                st.markdown(interactions_html(alert), unsafe_allow_html=True)
                o = outcome_after_monthly(ctx, alert)
                line = t("outcome_line", L, status=o.status, m=MEAS_NAME.get(_trigger(alert), ""), pre=o.pre_change_pct,
                         post=o.post_change_pct, n=o.follow_up_weeks_available)
                st.markdown(f'<div class="wj-sheet" style="margin-top:.6rem"><div class="wj-h">{esc(t("outcome", L))}</div>'
                            f'<div class="wj-sub">{esc(line)} {esc(o.note)}</div></div>', unsafe_allow_html=True)

            st.markdown(f'<div class="wj-h" style="margin-top:.9rem">{esc(t("decide", L))}</div>', unsafe_allow_html=True)
            with st.form(key=f"decide_{alert.alert_id}", border=True):
                choice = st.radio(t("decide", L), ["approve", "edit", "dismiss"], horizontal=True, label_visibility="collapsed",
                                  format_func=lambda k: t(k, L))
                f1, f2 = st.columns(2)
                reasons = {"approve": ["evidence_convincing", "matches_rm_knowledge", "other"],
                           "edit": ["action_adjusted", "wording_adjusted", "other"],
                           "dismiss": ["known_seasonal_or_one_off", "customer_already_contacted", "evidence_wrong_or_stale",
                                       "business_reason_known", "not_material", "other"]}
                all_reasons = list(dict.fromkeys(sum(reasons.values(), [])))
                with f1:
                    reason = st.selectbox(t("reason", L), all_reasons, format_func=lambda r: REASONS[r][L])
                with f2:
                    alts = sorted(set(actions_for(rep.verdict)) | {"PB-INC-01"})
                    alt = st.selectbox(t("alt_action", L), alts, index=alts.index(rep.recommended_action_id) if rep.recommended_action_id in alts else 0,
                                       format_func=lambda a: f"{a} · {PLAYBOOK[a].title}")
                note = st.text_input(t("note", L), max_chars=500)
                if st.form_submit_button(t("record", L), type="primary"):
                    r_ok = reason if reason in reasons[choice] else reasons[choice][-1]
                    d = log.record(rep, rm, choice, r_ok, note, final_action_id=alt if choice == "edit" else None)
                    ss.flash = t("recorded", L, h=d.report_sha256[:12])
                    ids = [q.alert_id for q in queue]
                    later = ids[ids.index(alert.alert_id) + 1:] + ids[:ids.index(alert.alert_id)]
                    ss.selected = next((i for i in later if i not in decided), alert.alert_id)
                    st.rerun()
            hist = log.all()
            hist = hist[hist.alert_id == alert.alert_id] if len(hist) else hist
            with st.expander(t("audit", L), expanded=False):
                if len(hist):
                    st.dataframe(hist[["decided_at", "rm_id", "decision", "reason", "final_action_id", "report_verdict", "generated_by",
                                       "report_sha256"]], hide_index=True, use_container_width=True)
                else:
                    st.caption(t("audit_empty", L))
                st.caption(f"report sha256 {report_hash(rep)}")

# ------------------------------------------------------------------------------------------ portfolio
with tab_port:
    st.markdown(f'<div class="wj-h">{esc(t("portfolio_title", L))}</div>', unsafe_allow_html=True)
    mine = ctx.customers[ctx.customers.rm_id == rm].copy()
    last_alert = {}
    for a in ctx.alerts:
        if rm_of.get(a.customer_id) == rm and a.as_of <= wk:
            last_alert[a.customer_id] = a
    mine["sector"] = mine.sector.map(sector_name)
    mine["last_alert"] = mine.customer_id.map(lambda c: last_alert[c].as_of if c in last_alert else None)
    mine["tier"] = mine.customer_id.map(lambda c: t("tier_" + last_alert[c].tier, L) if c in last_alert else "")
    st.dataframe(mine[["customer_id", "sector", "size_band", "region", "onboard_date", "last_alert", "tier"]], hide_index=True,
                 use_container_width=True, height=520)

# ------------------------------------------------------------------------------------------ validation
with tab_bench:
    st.markdown(f'<div class="wj-h">{esc(t("bench_title", L))}</div>'
                f'<div class="wj-sub">{esc(t("bench_note_team" if MONTHLY else "bench_note", L))}</div>', unsafe_allow_html=True)
    f = config.RESULTS / "synthetic_detection_dev.json.txt"
    if MONTHLY:
        rows = []
        for n in TEAM_DATASETS:
            fp = config.RESULTS / "team" / f"team_eval_{n}.json"
            if fp.exists():
                r = json.loads(fp.read_text(encoding="utf-8"))
                rows.append(dict(dataset=n, customers=r["customers"], early_flag_by_onset=r.get("early_flag_by_onset"),
                                 deterioration_by_onset=r["early_recall_by_onset"], deterioration_by_onset_3m=r["recall_by_onset_plus_3m"],
                                 false_alarm_alert_tier=r["false_alarm_alert_tier"],
                                 false_det_or_contraction=r["false_alarm_deterioration_or_contraction"], gate_pass=r["gate_pass_rate"]))
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        vr = config.SYNTH / DATASET / "meta" / "validation_report.json"
        if vr.exists():
            st.dataframe(pd.DataFrame(json.loads(vr.read_text(encoding="utf-8"))["checks"]), hide_index=True, use_container_width=True)
        st.caption("deliverables/stage2/07_Evaluation_Report.md")
    elif f.exists():
        txt = f.read_text(encoding="utf-8")
        res = json.loads(txt[txt.index("{"):])
        rows = [dict(method=m, precision=r["precision"], recall=r["recall"], false_alert_rate=r["fpr"],
                     median_delay_weeks=r["median_delay_weeks"], false_alerts_in_hijri_windows=r["false_alerts_in_hijri_window"],
                     false_alerts_outside=r["false_alerts_outside"]) for m, r in res.items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.caption("docs/DETECTION.md · docs/DIAGNOSIS.md · docs/RECOMMEND_AND_MEASURE.md · docs/LOCAL_MODELS.md")

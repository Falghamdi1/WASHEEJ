"""Missing source v2 acceptance tests V1, V2, V3 and V7, written before the build (protocol
docs/program/27_Missing_Source_V2_Protocol.md section 5, approved 21 Dec 2026). SYNTHETIC DATA ONLY.

Rule C2 (two-sided worst case), behind WASHEEJ_MISSING_V2=on: a verdict stands only if it survives the most every
marked missing check could have counted against it AND the most it could have counted for each rival.
"""
from __future__ import annotations

import json
import random
import subprocess

import numpy as np
import pandas as pd
import pytest

from eval import msv2 as H
from washeej import config, i18n
from washeej.context import PRIMARY, SECONDARY
from washeej.diagnose import diagnose
from washeej.gate import apply_gate
from washeej.report import template_report
from washeej.schemas import Alert, EvidenceItem, HYPOTHESES, Verdict
from washeej.team import monthly as M
from washeej.team import tools as T
from washeej.team.context import LAG
from washeej.tools import run_all
from tests.test_p8b import FALL, LAST3, MONTHS, alert, bank

V2 = "WASHEEJ_MISSING_V2"
S4 = "WASHEEJ_AGENT_S4"
P8 = "WASHEEJ_AGENT_P8"
DEV1, VAL2 = "team_v41_central_dev1", "team_v41_central_val2"


@pytest.fixture()
def env(monkeypatch):
    for k in (V2, S4, P8):
        monkeypatch.delenv(k, raising=False)

    def set_(v2=None, s4=None):
        for k, v in ((V2, v2), (S4, s4)):
            if v is None:
                monkeypatch.delenv(k, raising=False)
            else:
                monkeypatch.setenv(k, v)
    return set_


def MS():
    import washeej.missing_source as m
    return m


def _all(ctx, a=None):
    return run_all(ctx, a or alert())


def _dx(ctx, a=None):
    a = a or alert()
    return diagnose(a, run_all(ctx, a))


# ===================================================================================== V1 switch off identical
@pytest.mark.parametrize("value,on", [("on", True), ("ON", True), (" On ", True), ("", False), ("1", False), ("true", False),
                                      ("yes", False), ("off", False), ("M", False), ("GEMX", False)])
def test_v1_switch_is_on_only_for_on(value, on, monkeypatch):
    from washeej import missing_v2
    monkeypatch.setenv(V2, value)
    assert missing_v2.on() is on
    monkeypatch.delenv(V2)
    assert missing_v2.on() is False


@pytest.mark.parametrize("s4", list(H.S4_SETTINGS))
@pytest.mark.parametrize("name", ["team_v1", "team_v41_central_val1", "dev"])
def test_v1_switch_off_output_is_identical_to_the_branch_start(name, s4, env):
    if not (config.SYNTH / name).exists():
        pytest.skip(f"dataset {name} is not on this machine")
    from eval import s4_agent as S
    ref = json.loads(H.REFERENCE.read_text(encoding="utf-8"))
    assert ref["start_commit"] == H.START_COMMIT == "1e530ea"
    env(v2=None, s4=H.S4_SETTINGS[s4])
    assert S.fingerprint(name) == ref[s4][name]


def test_v1_gate_files_are_pinned():
    r = subprocess.run(["git", "diff", "--quiet", H.START_COMMIT, "--", "washeej/gate.py", "washeej/gate_s4.py"], cwd=config.ROOT)
    assert r.returncode == 0, "the gate changed since the branch start"


def test_v1_changed_modules_read_nothing_hidden():
    for f in ("washeej/missing_v2.py", "washeej/missing_source.py", "washeej/diagnose.py", "washeej/team/tools.py"):
        text = (config.ROOT / f).read_text(encoding="utf-8")
        import re
        assert "hidden" not in text.lower() and not re.search(r"^\s*(from|import) eval\b", text, re.M), f


GRID_MISSING = [(), ("dpd_days",), ("own_transfer_out_other_banks",), ("failed_txn_count",), ("pos_volume",), ("ecom_volume",),
                ("digital_logins", "active_users"), ("avg_balance",), ("utilization",), ("loan_outstanding",),
                ("payroll_employees",), ("outflow_amount",), ("inflow_amount",)]
GRID_CHANGE = [None, FALL, dict(FALL, dpd_days=45.0, utilization=0.9), dict(pos_volume=30_000.0, ecom_volume=150_000.0),
               dict(inflow_amount=300_000.0, own_transfer_out_other_banks=200_000.0, outflow_amount=550_000.0)]
GRID_TRIGGER = ["inflow_amount", "pos_volume", "avg_balance", "digital_logins"]


def _grid_bank(change, missing, seasonal_note=False, events=True, register=True):
    ctx = bank(change, missing=missing, events=events, register=register)
    if seasonal_note:            # C0's latest message calls the dip seasonal
        i = ctx.events[ctx.events.customer_id == "C0"].index.max()
        ctx.events.loc[i, "intent"] = "seasonal_explanation"
    return ctx


def test_v1_with_m_also_set_the_output_is_that_of_v2_alone(env):
    for change in GRID_CHANGE[:3]:
        for missing in GRID_MISSING[:6]:
            for trig in GRID_TRIGGER[:2]:
                ctx = _grid_bank(change, missing)
                a = alert(trig)
                env(v2="on", s4=None)
                alone = diagnose(a, run_all(ctx, a)).model_dump(mode="json")
                for s4 in ("M", "GEMX"):
                    env(v2="on", s4=s4)
                    both = diagnose(a, run_all(ctx, a)).model_dump(mode="json")
                    if s4 == "M":
                        assert both == alone, (change, missing, trig)
                    else:          # E names unreliable items (missing lines); verdict and scores still equal v2 alone
                        assert (both["verdict"], both["hypotheses"]) == (alone["verdict"], alone["hypotheses"])


# ===================================================================================== V2 bounds are true limits
# (i) Read from washeej/team/tools.py at the branch start (1e530ea). Each entry: the most the check's items can count for
# (or against) the hypothesis on ONE alert, summing items that can occur together and taking the largest of exclusive
# branches; for a check that can also ADD an item when its feed is missing, the net change.
FOR_FROM_CODE = {
    "baseline_calendar_check": {"seasonal": 0.7 + 0.45},                        # L149 (0.7 or 0.55), L160
    "sector_compare": {"seasonal": 0.5},                                         # L201
    "persistence_check": {},                                                     # L551, L553 count against only
    "inflow_outflow_compare": {"contraction": 0.35, "deterioration": 0.7},       # L229, L233 (exclusive branches)
    "transfer_destination_check": {"deterioration": 0.9},                        # L264
    "usage:arrears": {"deterioration": 0.7 + 0.5, "contraction": 0.5},           # L303 payroll fall, L356 repayment; L312
    "usage:payroll": {"deterioration": 0.7, "contraction": 0.5},                 # L303; L312
    "usage:pos": {"deterioration": 0.6 + 0.15},                                  # L333
    "usage:renewal_notes": {"deterioration": 0.5 + 0.5},                         # L356 repayment, L365-368 facility closures
    "usage:other": {"deterioration": 0.5 + 0.75 + 0.5},                          # L356 loans; register: L333 POS, L368 closures
    "distress:arrears": {"contraction": 0.8},                                    # L396 (cap 0.8) or L403 (0.2)
    "distress:credit_use": {"contraction": 0.2 + 0.2},                           # L403 lost; L409 added when use is missing
    "engagement_check": {"deterioration": 0.6},                                  # L429 (or L432 0.35)
    "interactions_check": {"deterioration": 0.5 + 0.25 + 0.4 + 0.15,             # L462, L466, L470, L474
                           "contraction": 0.35, "seasonal": 0.4},                # L477, L480
    "service:failed_txns": {"deterioration": 0.6 + 0.1},                         # L522
    "service:complaints": {"deterioration": 0.1},                                # L522 unresolved complaints
}
AGAINST_FROM_CODE = {
    "baseline_calendar_check": {"seasonal": 0.9 + 0.35},                         # L153, L163
    "sector_compare": {"seasonal": 0.8},                                         # L203
    "persistence_check": {"contraction": 0.3, "deterioration": 0.3},             # L551, L553
    "inflow_outflow_compare": {"contraction": 0.7 * 0.6, "deterioration": 0.2},  # L236, L239
    "transfer_destination_check": {"deterioration": 0.15},                       # L270
    "usage:arrears": {"contraction": 0.25},                                      # L308
    "usage:payroll": {"contraction": 0.25},                                      # L308
    "usage:pos": {"deterioration": 0.55, "contraction": 0.3},                    # L329, L331
    "usage:renewal_notes": {"deterioration": 0.5},                               # L347
    "usage:other": {"deterioration": 0.55, "contraction": 0.3},                  # register: L329, L331 (POS branch needs it)
    "distress:arrears": {"deterioration": 0.4, "contraction": 0.2},              # L401 (0.8 x 0.5), L409
    "engagement_check": {"deterioration": 0.1},                                  # L434
    "interactions_check": {"deterioration": 0.15},                               # L483
    "service:failed_txns": {"deterioration": 0.1},                               # L527
}


def _same(table, expected):
    keys = {k for k, v in table.items() if any(v.values())} | {k for k, v in expected.items() if any(v.values())}
    return {k: (table.get(k, {}), expected.get(k, {})) for k in keys
            if {h: round(x, 6) for h, x in table.get(k, {}).items() if x} != {h: round(x, 6) for h, x in expected.get(k, {}).items() if x}}


def test_v2_for_table_is_read_from_the_code():
    assert _same(MS().FOR_AT_MOST, FOR_FROM_CODE) == {}


def test_v2_against_table_is_a_true_limit():
    """C2's against table equals the code. Until the development check this test was xfail(strict): Part M's table has
    no entry for usage:other (without the product register the POS branch, L329 and L331, disappears). The one allowed
    revision added it to C2's table (doc 27 amendment A1, approved by the user 22 Dec 2026)."""
    assert _same(MS().AGAINST_AT_MOST_C2, AGAINST_FROM_CODE) == {}


def test_v2_rule_c_table_is_unchanged_and_differs_only_where_named():
    """Rule C (Part M, WASHEEJ_AGENT_S4=M) keeps its own table; the revision is in C2's table only."""
    ms = MS()
    assert set(_same(ms.AGAINST_AT_MOST, AGAINST_FROM_CODE)) == {"usage:other"}
    assert {k: v for k, v in ms.AGAINST_AT_MOST_C2.items() if k != "usage:other"} == ms.AGAINST_AT_MOST


def test_v2_revision_c2_withholds_what_the_lost_pos_branch_could_have_overturned():
    """Product register missing (usage:other marked): a deterioration (net 0.8) that the POS branch's against items (0.55)
    could have erased is withheld by C2; the old table would have let it stand."""
    ms = MS()
    ev = [_ev(1, "inflow_outflow_compare", "deterioration", "for", 0.5), _ev(2, "engagement_check", "deterioration", "for", 0.3),
          EvidenceItem(evidence_id="M1", tool="product_usage_check", hypothesis="none", direction="neutral", strength=0,
                       values={ms.MARK: "usage:other"}, text="The product register was not received.", available=False)]
    hyps = list(HYPOTHESES)
    assert not ms.c2_holds(ev, "deterioration", hyps, tau=0.3, delta=0.2, scale=1.0)
    old = ms.AGAINST_AT_MOST_C2
    try:
        ms.AGAINST_AT_MOST_C2 = ms.AGAINST_AT_MOST
        assert ms.c2_holds(ev, "deterioration", hyps, tau=0.3, delta=0.2, scale=1.0)
    finally:
        ms.AGAINST_AT_MOST_C2 = old


def test_v2_every_marked_check_has_a_table_row():
    """Every kind a tool can mark appears in the for table (an empty row means: counts nothing for any hypothesis)."""
    import re
    src = (config.ROOT / "washeej" / "team" / "tools.py").read_text(encoding="utf-8")
    kinds = set(re.findall(r'"((?:usage|distress|service):[a-z_]+)"', src)) | set(re.findall(r'_missing\([^)]*?"([a-z_]+_check|[a-z_]+_compare)"\)', src, re.S))
    assert kinds and kinds <= set(MS().FOR_AT_MOST), sorted(kinds - set(MS().FOR_AT_MOST))


def test_v2_bounds_hold_on_every_development_alert():
    """(ii) Recorded by `python -m eval.msv2 bounds` on dev1-3 and val1-3 and `bounds-summary` (eval only)."""
    from eval.msv2_seeds import DEVELOPMENT
    rec = json.loads((H.FIXTURES / "msv2_bounds_dev.json").read_text(encoding="utf-8"))["datasets"]
    assert set(rec) == set(DEVELOPMENT)
    from eval import p8b_audit as B
    for ds, r in rec.items():
        assert r["checks"] > 0 and set(r["sources"]) == set(B.SOURCES) - {"coverage_table"}, ds
        assert r["violations"] == [], ds


def _ev(i, tool, h, d, s, available=True, **values):
    return EvidenceItem(evidence_id=f"E{i}", tool=tool, hypothesis=h, direction=d, strength=round(s, 3), values=values,
                        text=f"{tool} item {i}.", available=available)


def test_v2_property_removing_marked_items_never_creates_a_verdict(env):
    """(iii) Generated evidence sets: the items a marked check loses stay within its table rows; the reduced verdict is the
    full one or inconclusive."""
    env(v2="on")
    ms = MS()
    rng = random.Random(20261221)
    kinds = sorted(set(ms.FOR_AT_MOST) | set(ms.AGAINST_AT_MOST_C2))
    a, watch = alert(), alert().model_copy(update={"tier": "watch"})
    verdicts = created = 0
    for case in range(4000):
        base = [_ev(f"b{j}", "other_tool", rng.choice(HYPOTHESES), rng.choice(("for", "against")), rng.uniform(0, 0.9))
                for j in range(rng.randint(0, 5))]
        lost_kinds = rng.sample(kinds, rng.randint(1, 3))
        lost, marks = [], []
        for k in lost_kinds:
            for h in HYPOTHESES:
                for d, table in (("for", ms.FOR_AT_MOST), ("against", ms.AGAINST_AT_MOST_C2)):
                    cap = table.get(k, {}).get(h, 0)
                    if cap and rng.random() < 0.7:
                        total = rng.uniform(0, cap) if rng.random() < 0.6 else cap
                        parts = rng.randint(1, 2) + int(total > 1)            # one item is at most 1.0
                        lost += [_ev(f"l{k}{h}{d}{p}", k, h, d, total / parts) for p in range(parts)]
            marks.append(EvidenceItem(evidence_id=f"M{k}", tool=k, hypothesis="none", direction="neutral", strength=0,
                                      values={ms.MARK: k}, text=f"{k} was not received.", available=False))
        for al in (a, watch):
            full = diagnose(al, base + lost).verdict
            cut = diagnose(al, base + marks).verdict
            verdicts += cut != Verdict.INCONCLUSIVE
            created += cut not in (full, Verdict.INCONCLUSIVE)
    assert created == 0
    assert verdicts > 0          # the rule does not simply withhold everything


# ===================================================================================== V3 constructed cases
def _alm02428(marked: bool):
    """ALM-02428 (val2, avg_balance alert): full data seasonal (calendar 0.7 + 0.45 for); deterioration 0.9 for, 0.3
    against. With the alert's own measure removed the calendar, sector and persistence checks are marked."""
    det = [_ev(1, "inflow_outflow_compare", "deterioration", "for", 0.6), _ev(2, "engagement_check", "deterioration", "for", 0.3)]
    if not marked:
        return det + [_ev(3, "baseline_calendar_check", "seasonal", "for", 0.7), _ev(4, "baseline_calendar_check", "seasonal", "for", 0.45),
                      _ev(5, "persistence_check", "deterioration", "against", 0.3)]
    return det + [EvidenceItem(evidence_id=f"M{k}", tool=k, hypothesis="seasonal", direction="neutral", strength=0,
                               values={"missing_source": k}, text="Average balance was not received.", available=False)
                  for k in ("baseline_calendar_check", "sector_compare", "persistence_check")]


def test_v3_alm02428_pattern_is_withheld_by_c2_not_by_rule_c(env):
    a = alert("avg_balance")
    env(v2="on")
    assert diagnose(a, _alm02428(False)).verdict == Verdict.SEASONAL
    dx = diagnose(a, _alm02428(True))
    assert dx.verdict == Verdict.INCONCLUSIVE and MS().WITHHELD_LINE in dx.missing_evidence
    env(v2=None, s4="M")
    assert diagnose(a, _alm02428(True)).verdict == Verdict.DETERIORATION      # Part M's failure, reproduced


@pytest.mark.parametrize("mode", ["never", "stopped"])
def test_v3_alm02428_on_val2(mode, env):
    if not (config.SYNTH / VAL2).exists():
        pytest.skip("val2 is not on this machine")
    from eval import p8b_audit as B
    from washeej.team.context import TeamContext
    base = TeamContext.load(VAL2)
    a = next(x for x in base.alerts if x.alert_id == "ALM-02428")
    env(v2="on")
    assert diagnose(a, run_all(base, a)).verdict == Verdict.SEASONAL
    ctx = B.remove(base, "avg_balance", None if mode == "never" else pd.Timestamp(a.as_of).to_period("M").to_timestamp())
    B.predict(ctx)
    assert diagnose(a, run_all(ctx, a)).verdict == Verdict.INCONCLUSIVE


def _grid():
    for change in GRID_CHANGE:
        for missing in GRID_MISSING[1:]:
            for trig in GRID_TRIGGER:
                for note in (False, True):
                    yield change, missing, trig, note


def test_v3_doc30_patterns_create_no_verdict(env):
    """Doc 30's patterns (arrears, own transfers, failed transactions, a seasonal message with the counter-evidence gone)
    on the made-up bank: with v2 the reduced verdict is the full one or inconclusive. With every switch off the same grid
    creates verdicts (the test bites)."""
    created_on, created_off, rows = [], [], 0
    for change, missing, trig, note in _grid():
        full_ctx, cut_ctx = _grid_bank(change, (), note), _grid_bank(change, missing, note)
        a = alert(trig)
        for on, sink in ((True, created_on), (False, created_off)):
            env(v2="on" if on else None)
            f, c = _dx(full_ctx, a).verdict, _dx(cut_ctx, a).verdict
            if c not in (f, Verdict.INCONCLUSIVE):
                sink.append((change, missing, trig, note, f.value, c.value))
        rows += 1
    assert created_on == []
    assert created_off, "the grid never creates a verdict with the switches off: it does not test the rule"


def _flagged_bank(month=LAST3[-1]):
    """C0's last alert month is marked not received in the coverage table; the raw table holds zeros there."""
    ctx = bank(FALL)
    ctx.monthly.loc[(ctx.monthly.customer_id == "C0") & (ctx.monthly.month == month),
                    [c for c in ctx.monthly.columns if c not in ("customer_id", "month")]] = 0.0
    cov = pd.DataFrame([dict(customer_id=c, month=m, status="received") for c in ctx.customers.customer_id for m in MONTHS])
    cov.loc[(cov.customer_id == "C0") & (cov.month == month), "status"] = "not_received"
    ctx.coverage = cov
    ctx._m = {}
    ctx.panel = M.long_panel(ctx.monthly, ctx.products, cov)
    pm = M.predict_monthly(ctx.panel, ctx.customers, ctx.mcfg)
    ctx.preds = {PRIMARY: pm[M.PRIMARY_METHOD], SECONDARY: pm[M.SECONDARY_METHOD], LAG: pm[M.LAG_METHOD]}
    return ctx


def test_v3_a_flagged_window_month_gives_no_percentage_and_a_marked_item(env):
    ctx, a = _flagged_bank(), alert("inflow_amount")
    env(v2="on")
    cal = T.baseline_calendar_check(ctx, a)
    assert [e.values.get("missing_source") for e in cal if not e.available] == ["baseline_calendar_check"]
    assert not [e for e in cal if e.available and any(k.endswith("_pct") for k in e.values)]
    sec = T.sector_compare(ctx, a)
    assert not [e for e in sec if e.available and "customer_change_pct" in e.values]
    env(v2=None)            # without v2 the calendar check states a percentage over the zero month (the test bites)
    assert [e for e in T.baseline_calendar_check(ctx, a) if e.available and "change_vs_own_level_pct" in e.values]


@pytest.mark.parametrize("change", GRID_CHANGE)
@pytest.mark.parametrize("trig", GRID_TRIGGER)
def test_v3_a_complete_case_gives_the_same_output_as_off(change, trig, env):
    ctx, a = _grid_bank(change, ()), alert(trig)
    env(v2=None)
    off = diagnose(a, run_all(ctx, a)).model_dump(mode="json")
    env(v2="on")
    assert diagnose(a, run_all(ctx, a)).model_dump(mode="json") == off


# ===================================================================================== V7 text
TEXT_CASES = [dict(change=FALL, missing=("dpd_days",)), dict(change=dict(dpd_days=45.0), missing=("utilization",)),
              dict(change=FALL, missing=("digital_logins", "payroll_employees", "pos_volume", "loan_outstanding", "inflow_amount")),
              dict(change=dict(pos_volume=30_000.0), missing=("ecom_volume",)), dict(change=FALL, register=False),
              dict(change=dict(failed_txn_count=12.0), events=False), dict(change=FALL, missing=("avg_balance",)),
              dict(change=FALL, missing=("own_transfer_out_other_banks",))]


@pytest.mark.parametrize("s4", [None, "GE"])
@pytest.mark.parametrize("kw", TEXT_CASES)
@pytest.mark.parametrize("trig", ["inflow_amount", "avg_balance"])
def test_v7_missing_items_carry_no_figure_and_reports_pass_the_gate(kw, trig, s4, env):
    import re
    env(v2="on", s4=s4)
    ctx = _grid_bank(kw["change"], kw.get("missing", ()), events=kw.get("events", True), register=kw.get("register", True))
    a = alert(trig)
    items = run_all(ctx, a)
    for e in items:
        if not e.available:
            assert not re.search(r"\d", e.text), e.text                 # a missing item states no figure
            assert i18n.has(e.text), e.text
    said = " ".join(e.text for e in items if e.available).lower()
    for gone in kw.get("missing", ()):
        name = {"dpd_days": "days past due", "utilization": "credit limit", "digital_logins": "digital logins",
                "ecom_volume": "e-commerce", "failed_txn_count": "failed transactions"}.get(gone)
        if name:
            assert not re.search(rf"\b(0|no|zero) {name}", said), (gone, said)
    if "utilization" in kw.get("missing", ()):
        assert "not rising" not in said
    dx = diagnose(a, items)
    assert all(i18n.has(m) for m in dx.missing_evidence)
    assert not re.search(r"\d", MS().WITHHELD_LINE)
    from washeej.gate import check
    en = template_report(a, dx)
    ar = en.model_copy(update=dict(headline=i18n.tr(en.headline), next_investigation=i18n.tr(en.next_investigation),
                                   missing_evidence=[i18n.tr(m) for m in en.missing_evidence],
                                   statements=[s.model_copy(update={"text": i18n.tr(s.text)}) for s in en.statements]))
    assert check(en, dx, a) == [] and apply_gate(en, dx, a).passed
    if s4 == "GE":      # doc 27 amendment A2 (22 Dec 2026): Arabic is judged with Part G and E on, the deployed setting
        assert check(ar, dx, a) == []


# ===================================================================================== data: validation and held-out seeds
# Protocol section 6 and section 8 steps 4-6: validation data (72027-72029) only after the freeze and an identical generator
# check at the freeze commit; held-out data (72030-72036) only after a validation go; an existing dataset is never regenerated.
def _freeze():
    return dict(commit="abc123")


def _idc(identical=True, commit="abc123"):
    return dict(identical=identical, frozen_commit=commit)


def _never(name):
    return False


def test_data_generation_refuses_before_the_freeze():
    with pytest.raises(AssertionError, match="freeze"):
        H.generation_plan("val", None, False, False, _idc(), None, _never)
    with pytest.raises(AssertionError, match="freeze"):
        H.generation_plan("heldout", None, False, False, _idc(), dict(go=True), _never)


@pytest.mark.parametrize("changed,dirty", [(True, False), (False, True)])
def test_data_generation_refuses_on_code_changed_since_the_freeze(changed, dirty):
    with pytest.raises(AssertionError):
        H.generation_plan("val", _freeze(), changed, dirty, _idc(), None, _never)


@pytest.mark.parametrize("idc", [None, _idc(identical=False), _idc(commit="older")])
def test_data_generation_needs_an_identical_generator_check_at_the_freeze_commit(idc):
    with pytest.raises(AssertionError, match="identity"):
        H.generation_plan("val", _freeze(), False, False, idc, None, _never)


@pytest.mark.parametrize("go", [None, dict(go=False), dict()])
def test_held_out_data_need_a_validation_go(go):
    with pytest.raises(AssertionError, match="validation go"):
        H.generation_plan("heldout", _freeze(), False, False, _idc(), go, _never)


def test_generation_plan_gives_the_registered_names_and_seeds_and_never_regenerates():
    from eval.msv2_seeds import HELD_OUT
    assert H.generation_plan("val", _freeze(), False, False, _idc(), None, lambda n: n == "team_msv2_val_2") == [
        ("team_msv2_val_1", 72027), ("team_msv2_val_3", 72029)]
    assert H.generation_plan("heldout", _freeze(), False, False, _idc(), dict(go=True), _never) == list(
        zip(HELD_OUT, range(72030, 72037)))
    with pytest.raises(AssertionError):
        H.generation_plan("test", _freeze(), False, False, _idc(), dict(go=True), _never)


def test_new_seeds_are_free_everywhere_and_in_the_generators_validation_split():
    from eval import msv2_seeds as MV2
    from eval import s2_seeds, s4_agent, s6_seeds
    from washeej.sim.team_generator_v3 import SPLIT_OF_SEEDS
    new = set(MV2.ALL)
    assert len(new) == len(MV2.ALL) == 10 and new == set(range(72027, 72037))
    assert not new & MV2.USED_ELSEWHERE
    assert not new & set(s2_seeds.USED) and not new & set(s6_seeds.USED) and not new & set(s4_agent.HELD_OUT_SEEDS)
    assert {SPLIT_OF_SEEDS.get(s // 1000) for s in new} == {"val"}


def test_generator_settings_match_the_development_validation_datasets():
    """The generator's command-line defaults (team_generator_v3 __main__: --n 1000, --months 48, central, 0.08, external
    credit) give val2's settings; only the seed and the start month the seed draws may differ."""
    from washeej.sim.team_generator_v3 import V3Config
    ref = json.loads((config.SYNTH / VAL2 / "meta" / "v3_config.json").read_text(encoding="utf-8"))
    cfg = dict(V3Config(n_customers=1000, months=48, regime="central", decline_share=0.08, external_credit=True, split="val").__dict__)
    assert {k: (cfg[k], ref.get(k)) for k in cfg if k != "start" and cfg[k] != ref.get(k)} == {}
    assert H.generator_command("team_msv2_val_1", 72027)[-4:] == ["washeej.sim.team_generator_v3", "team_msv2_val_1", "--seed", "72027"]


def test_no_validation_or_held_out_data_exist_before_their_records():
    from eval.msv2_seeds import HELD_OUT, VALIDATION
    assert H.FREEZE.exists() or not any((config.SYNTH / n).exists() for n in VALIDATION + HELD_OUT), "data exist before the freeze"
    go = json.loads(H.VALIDATION_GO.read_text(encoding="utf-8")) if H.VALIDATION_GO.exists() else {}
    assert go.get("go") is True or not any((config.SYNTH / n).exists() for n in HELD_OUT), "held-out data exist without a go"


# ===================================================================================== freeze (section 8 step 4)
def test_freeze_is_recorded_once(tmp_path, monkeypatch):
    p = tmp_path / "msv2_freeze.json"
    p.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(H, "FREEZE", p)
    with pytest.raises(AssertionError, match="once"):
        H.main_freeze(None)


def test_freeze_refuses_uncommitted_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "FREEZE", tmp_path / "msv2_freeze.json")
    monkeypatch.setattr(H, "_git", lambda *a: " M eval/msv2.py" if a[0] == "status" else "abc")
    with pytest.raises(AssertionError, match="commit everything"):
        H.main_freeze(None)
    assert not (tmp_path / "msv2_freeze.json").exists()


def test_frozen_code_is_unchanged_since_the_freeze():
    """Once recorded: every file under washeej/ and eval/ is the one hashed at the freeze, and none was added or removed."""
    if not H.FREEZE.exists():
        pytest.skip("not frozen yet")
    rec = json.loads(H.FREEZE.read_text(encoding="utf-8"))
    assert rec["label"] == config.SYNTHETIC_LABEL and rec["commit"]
    files = H.frozen_files()
    assert set(files) == set(rec["files"])
    assert {f: H.file_sha(f) for f in files if H.file_sha(f) != rec["files"][f]} == {}

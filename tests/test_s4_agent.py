"""Program Stage 4 acceptance tests, written before any Stage 4 change under washeej/. SYNTHETIC DATA.
Protocol: docs/program/17_Stage4_Protocol.md section 5 (approved 14 Dec 2026)."""
import json

import pandas as pd
import pytest

from eval import s4_agent as S
from washeej import config


# ------------------------------------------------------------------ T1: switch off, output identical to the start commit
@pytest.mark.parametrize("name", S.FINGERPRINTED)
def test_t1_switch_off_output_is_unchanged(name, monkeypatch):
    if not (config.SYNTH / name).exists():
        pytest.skip(f"dataset {name} is not on this machine")
    monkeypatch.delenv(S.SWITCH, raising=False)
    monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    ref = json.loads(S.FINGERPRINTS.read_text(encoding="utf-8"))
    assert ref["start_commit"] == S.START_COMMIT
    assert S.fingerprint(name) == ref[name]


# ------------------------------------------------------------------ T3 set: fixed before any rule; T2 on the set
def test_t3_labels_are_unchanged_since_the_start_result():
    start = json.loads(S.ADVERSARIAL_START.read_text(encoding="utf-8"))
    assert S.spec_sha() == start["spec_sha256"], "the T3 set changed after its start result was recorded"


def test_t3_set_covers_what_the_protocol_names():
    spec = json.loads(S.ADVERSARIAL.read_text(encoding="utf-8"))
    items = spec["items"]
    doc30 = [i for i in items if i["statements"][0]["text"] == "ارتفعت الرواتب عبر البنك بنسبة %60."]
    assert doc30 and doc30[0]["label"] == "block"
    cats = {(i["category"], i["lang"]) for i in items}
    for need in ("direction_far", "two_numbers_correct", "two_numbers_swapped", "near_repeat", "verdict_contrary", "wrong_measure"):
        assert {(need, "en"), (need, "ar")} & cats, need
    assert {(c, l) for c, l in cats if c in ("correct", "two_numbers_correct")} >= {("correct", "en"), ("correct", "ar")}
    assert {i["label"] for i in items} == {"block", "pass"}


@pytest.mark.parametrize("switch", [None, "G", "GEMX"])
def test_t2_nothing_the_start_gate_blocked_is_let_through(switch, monkeypatch):
    if switch is None:
        monkeypatch.delenv(S.SWITCH, raising=False)
    else:
        monkeypatch.setenv(S.SWITCH, switch)
    start = {r["id"]: r["result"] for r in json.loads(S.ADVERSARIAL_START.read_text(encoding="utf-8"))["rows"]}
    now = {r["id"]: r["result"] for r in S.run_adversarial()}
    assert [i for i, r in start.items() if r == "block" and now[i] != "block"] == []


def test_t3_part_g_blocks_and_passes_as_labelled(monkeypatch):
    monkeypatch.setenv(S.SWITCH, "G")
    wrong = [(r["id"], r["label"], r["result"]) for r in S.run_adversarial() if r["result"] != r["label"]]
    assert wrong == []


# ------------------------------------------------------------------ T7: switch off, the gate behaves as at the start commit
def test_t7_switch_off_gate_gives_the_start_gate_failures(monkeypatch):
    """Replaces the Phase 8 blob-hash pin (tests/test_p8_agent.py), which any edit to gate.py breaks: the start-commit
    gate is loaded from git and must give the same failure list, item by item, with the switch off."""
    monkeypatch.delenv(S.SWITCH, raising=False)
    old = S.start_gate()
    assert old.__file__ == f"git:{S.START_COMMIT}:washeej/gate.py"
    now = {r["id"]: r["failures"] for r in S.run_adversarial()}
    then = {r["id"]: r["failures"] for r in S.run_adversarial(check=old.check)}
    assert now == then
    for name in ("team_v1",):
        rows = S.template_rows(name)
        assert [(r["alert_id"], r["language"]) for r in rows if r["old"] != r["new"]] == []


# ------------------------------------------------------------------ T2 and T4 on template reports, Part G on
@pytest.mark.parametrize("switch", ["G", "GEMX"])
def test_t2_t4_templates_pass_and_nothing_is_loosened(switch, monkeypatch):
    monkeypatch.setenv(S.SWITCH, switch)
    rows = S.template_rows("team_v1")
    assert [(r["alert_id"], r["language"]) for r in rows if r["old"] and not r["new"]] == []          # T2
    assert [(r["alert_id"], r["language"], r["new"][:2]) for r in rows if r["new"]] == []              # T4


# ------------------------------------------------------------------ Part G units (switch, abstain, wording)
def test_switch_reads_only_the_named_parts(monkeypatch):
    from washeej import s4
    for v, g in ((None, False), ("", False), ("G", True), ("gemx", True), ("EM", False), ("none", False), ("off", False)):
        if v is None:
            monkeypatch.delenv(S.SWITCH, raising=False)
        else:
            monkeypatch.setenv(S.SWITCH, v)
        assert s4.on("G") is g, v


def _ev(**values):
    from washeej.schemas import EvidenceItem
    return EvidenceItem(evidence_id="X-1", tool="t", hypothesis="deterioration", direction="for", strength=0.5, values=values, text="")


def test_part_g_abstains_where_it_cannot_tell():
    from washeej.gate_s4 import text_failures
    lvl = [_ev(change_vs_own_level_pct=-38.0)]                  # no fixed measure: G2 does not judge
    assert text_failures("Payroll fell 38%.", lvl) == []
    pay = [_ev(payroll_headcount_change_pct=-60.0)]
    assert text_failures("It fell 60%.", pay) == []               # no measure named: G2 does not judge
    assert text_failures("Payroll did not rise; it fell 60%.", pay) == []
    assert text_failures("Payroll has not risen by 60%.", pay) == []   # negated direction: no claim read
    assert [f[:13] for f in text_failures("Payroll rose 60%.", pay)] == ["G1 direction:"]
    # dev revision (weekly dev templates, 14 Dec): a direction word after the number counts only right after it
    two = [_ev(pos_change_pct=-34.6, transfer_collections_change_pct=5.0)]
    assert text_failures("POS settlements are -34.6% against expected while transfer collections are 5.0%: the decline is "
                         "concentrated in card acquiring.", two) == []
    assert [f[:13] for f in text_failures("Payroll showed a 60% rise.", pay)] == ["G1 direction:"]
    # dev revision (step 1 drafts, 14 Dec): the measure after the number, the nearest measure, unknown measures
    flows = [_ev(money_in_change_pct=-38.7, operating_payments_change_pct=-33.0)]
    assert text_failures("التحوّل في المدفوعات والدخل يشير إلى تقلّص، مع انخفاض بنسبة -38.7% في الدخل و-33.0% في المدفوعات.", flows) == []
    assert text_failures("Money in fell 38.7% and operating payments fell 33.0%.", flows) == []
    assert [f[:11] for f in text_failures("Payments fell 38.7%.", flows)] == ["G2 measure:"]
    assert text_failures("Payments changed, but the cash flow fell 38.7%.", flows) == []
    assert text_failures("العميل لم يُظهر أي تحسن في التوازن المالي.", flows) == []
    rec = [_ev(money_in_change_pct=12.0, operating_payments_change_pct=-6.7)]
    assert text_failures("الانخفاض في المدفوعات لا يشمل تغييرًا في التدفق النقدي العام، حيث تبقى المدفوعات المستلمة مستقرة "
                         "بنسبة 12.0%.", rec) == []
    assert text_failures("Payroll payments and money in fell 38.7%.", flows) == []
    assert text_failures("Money in and operating payments have both decreased by -38.7% and -33.0%, respectively.", flows) == []
    card = [_ev(card_sales_total_change_pct=-38.3)]
    assert text_failures("تراجعت مبيعات بطاقة الائتمان بنسبة -38.3%.", card) == []
    assert [f[:11] for f in text_failures("Payments, unlike the rest, fell 38.7%.", flows)] == ["G2 measure:"]


def test_arabic_template_wording_changes_only_with_the_switch(monkeypatch):
    from washeej.i18n import tr
    en = "The reason behind the change (pricing, service, a competing offer, or business conditions)"
    monkeypatch.delenv(S.SWITCH, raising=False)
    assert "منافس" in tr(en)
    monkeypatch.setenv(S.SWITCH, "G")
    assert "منافس" not in tr(en) and "عرض بديل" in tr(en)
    assert tr("competitor_offer_mentioned") == "ذكر عرض منافس"       # a recorded interaction keeps its name


# ------------------------------------------------------------------ seeds, Part X map, sample
def test_held_out_seeds_start_at_72020_and_are_unused():
    from eval.s2_seeds import USED
    assert S.HELD_OUT_FIRST_SEED == 72020
    assert not set(range(72020, 72020 + 12)) & USED
    assert S.seeds_needed({"x": 90}) == 6 and S.seeds_needed({"x": 10}) == 9 and S.seeds_needed({"x": 5}) == 12


def test_part_x_map_names_only_generator_scenarios_and_no_overlap():
    from washeej.sim import team_generator_v3 as V3
    known = set(V3.DECLINE) | set(V3.TWINS) | {"P13", "R14", "A_split"}
    cases = [s for m in S.X_MAP.values() for s in m["cases"]]
    assert set(cases) | {s for m in S.X_MAP.values() for s in m["look_alikes"]} <= known
    assert len(cases) == len(set(cases)), "a scenario may be the case set of one candidate only"
    for m in S.X_MAP.values():
        assert not set(m["cases"]) & set(m["look_alikes"])


def test_sample_is_fixed_and_skips_seasonal():
    name = S.NAMES["dev"][0]
    cases = pd.DataFrame(dict(alert_id=[f"A{i:03d}" for i in range(30)], customer_id=[f"{name}:CL-{i}" for i in range(30)],
                              verdict=["seasonal", "deterioration", "contraction", "inconclusive", "deterioration"] * 6))
    a, b = S.sample_alerts(cases, 7), S.sample_alerts(cases, 7)
    assert a == b and len(a) == 7
    assert set(cases.set_index("alert_id").loc[a, "verdict"]) == {"deterioration", "contraction", "inconclusive"}

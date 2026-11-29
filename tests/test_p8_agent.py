"""Program Phase 8 acceptance tests T1-T3 and the pass rules of deliverables/data_intelligence/25_Phase8_Protocol.md.
SYNTHETIC DATA ONLY. T5 (changed modules read nothing hidden) is tests/test_simulator_and_separation.py, which already
covers every file under washeej/ outside the simulator. T4 comes with the first new evidence value."""
import json
import subprocess

import pandas as pd
import pytest

from eval import p8_agent as P
from washeej import config
from washeej.diagnose import diagnose
from washeej.schemas import Alert, EvidenceItem


# ------------------------------------------------------------------------------------------- T2: switch off changes nothing
@pytest.mark.parametrize("name", P.FINGERPRINTED)
def test_switch_off_output_is_unchanged(name, monkeypatch):
    if not (config.SYNTH / name).exists():
        pytest.skip(f"dataset {name} is not on this machine")
    monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    saved = json.loads(P.FINGERPRINTS.read_text(encoding="utf-8"))[name]
    assert P.fingerprint(name) == saved


# ------------------------------------------------------------------------------------------- Part C: the scope rule (doc 28)
def _item(tool, values, hypothesis="deterioration", direction="for", strength=0.5):
    return EvidenceItem(evidence_id=f"{tool[:3]}-1", tool=tool, hypothesis=hypothesis, direction=direction, strength=strength,
                        values=values, text="synthetic test item")


PAYROLL = _item("product_usage_check", dict(payroll_headcount_change_pct=-50.0))
REPAID = _item("product_usage_check", dict(financing_outstanding_now_sar=0))


def _closed(codes):
    return _item("product_usage_check", dict(closed_products=codes))


def _diagnose(monkeypatch, items, switch="C", trigger="inflow_amount", total=0.0):
    if switch is None:
        monkeypatch.delenv("WASHEEJ_AGENT_P8", raising=False)
    else:
        monkeypatch.setenv("WASHEEJ_AGENT_P8", switch)
    alert = Alert(alert_id="a", customer_id="c", as_of="2026-06-30", window=dict(start="2026-04-01", end="2026-06-30"), detector="d",
                  measures=[dict(measure="collections_total", actual_sar=1, expected_sar=1, lower_band_sar=1, change_pct=total,
                                 weeks_below_band=1, weeks_in_window=3)], trigger_measure=trigger, anomaly_score=2.0, history_weeks=100)
    return diagnose(alert, items)


@pytest.mark.parametrize("items", [[PAYROLL], [REPAID], [_closed("WCF")], [REPAID, _closed("WCF")], [PAYROLL, _closed("PAYROLL")]])
def test_one_payroll_or_lending_product_alone_is_single_product(monkeypatch, items):
    off, on = _diagnose(monkeypatch, items, switch=None), _diagnose(monkeypatch, items)
    assert (off.scope, on.scope) == ("multi_product", "single_product")
    assert on.model_dump(exclude={"scope"}) == off.model_dump(exclude={"scope"})


@pytest.mark.parametrize("items", [[PAYROLL, REPAID], [_closed("PAYROLL, WCF")], [_closed("ASSET_FIN, WCF")], [PAYROLL, _closed("CARD")],
                                   [_closed("CARD")],
                                   [PAYROLL, _item("transfer_destination_check", dict(ratio_to_baseline=3.0))],
                                   [PAYROLL, _item("engagement_check", dict(digital_logins_change_pct=-60.0))],
                                   [PAYROLL, _item("inflow_outflow_compare", dict(money_in_change_pct=-30.0))],
                                   [_item("interactions_check", dict(pricing_requests=1))]])
def test_two_products_or_a_wider_sign_stay_several_products(monkeypatch, items):
    assert _diagnose(monkeypatch, items).scope == "multi_product"


def test_a_relationship_wide_case_stays_relationship_wide(monkeypatch):
    items = [REPAID, _closed("WCF")]
    assert _diagnose(monkeypatch, items, total=-30.0).scope == "relationship_wide"


def test_other_verdicts_keep_their_scope(monkeypatch):
    arrears = _item("distress_check", dict(max_days_past_due=60), hypothesis="contraction", strength=0.8)
    weak = _item("product_usage_check", dict(payroll_headcount_change_pct=-30.0), strength=0.3)
    dx = _diagnose(monkeypatch, [arrears, weak])
    assert dx.verdict.value == "contraction" and dx.scope == "multi_product"


def test_weekly_value_keys_never_match(monkeypatch):
    items = [_item("product_usage_check", dict(days_since_last_payroll=70)),
             _item("product_usage_check", dict(facility_closed_date="2026-05-01"))]
    assert _diagnose(monkeypatch, items).scope == "multi_product"


@pytest.mark.parametrize("switch,scope", [("C", "single_product"), ("AC", "single_product"), ("ABC", "single_product"),
                                          ("BC", "single_product"), ("A", "multi_product"), ("AB", "multi_product"),
                                          ("off", "multi_product"), ("", "multi_product"), (None, "multi_product")])
def test_switch_values(monkeypatch, switch, scope):
    assert _diagnose(monkeypatch, [PAYROLL], switch=switch).scope == scope


def test_weekly_output_is_unchanged_with_part_c_on(monkeypatch):
    if not (config.SYNTH / "dev").exists():
        pytest.skip("dataset dev is not on this machine")
    monkeypatch.setenv("WASHEEJ_AGENT_P8", "C")
    assert P.fingerprint("dev") == json.loads(P.FINGERPRINTS.read_text(encoding="utf-8"))["dev"]


# ------------------------------------------------------------------------------------------- T3: the gate is the one at adde39d
def test_gate_is_unchanged():
    blob = subprocess.run(["git", "hash-object", "washeej/gate.py"], cwd=config.ROOT, capture_output=True, text=True, check=True)
    assert blob.stdout.strip() == "a785c519c5b1389334cb4388edd5f59e7921f3c9"


# ------------------------------------------------------------------------------------------- units
def _cases(customer, months):
    return pd.DataFrame(dict(customer_id=customer, alert_id=[f"{customer}{i}" for i in range(len(months))],
                             month=pd.to_datetime(months), tier="alert"))


def test_after_unit_is_the_first_alert_from_the_start_month_to_five_months_later():
    cases = pd.concat([_cases("d", ["2026-05-01", "2026-06-01", "2026-07-01"]), _cases("late", ["2027-01-01"]),
                       _cases("t", ["2025-01-01", "2025-09-01"]), _cases("season", ["2025-01-01"])])
    truth = pd.DataFrame(dict(customer_id=["d", "late", "t", "season"], role=["decline", "decline", "healthy", "healthy"],
                              scenario_id=["P01", "P01", "T_renewal", "T_season"],
                              onset_at=pd.to_datetime(["2026-06-20", "2026-06-20", None, None])))
    starts = pd.DataFrame(dict(customer_id=["d", "late", "t", "season"], t0_month=pd.to_datetime(["2025-01-01"] * 2 + ["2025-08-01", "2025-01-01"])))
    out = P.after_unit(cases, truth, starts).set_index("customer_id")
    assert out.month.to_dict() == {"d": pd.Timestamp("2026-06-01"), "t": pd.Timestamp("2025-09-01")}


# ------------------------------------------------------------------------------------------- sizing
@pytest.mark.parametrize("dev_counts,seeds", [(dict(A=300, B=90, C=90), 6), (dict(A=300, B=12, C=90), 8),
                                              (dict(A=300, B=3, C=90), 12)])
def test_seed_number_rule(dev_counts, seeds):
    assert P.seeds_needed(dev_counts) == seeds          # expected cases = dev total / 3 per dataset, at least 30, from 6 to 12 seeds


# ------------------------------------------------------------------------------------------- pass rules
def _frame(groups, unit_names=("first", "after")):
    rows = []
    for unit in unit_names:
        i = 0
        for role, scenario, verdict, scope, concern, n in groups:
            for _ in range(n):
                rows.append(dict(unit=unit, customer_id=f"c{i}", alert_id=f"a{i}", role=role, scenario_id=scenario, scenario_secondary="",
                                 verdict=verdict, scope=scope, concern=concern, gate_passed=True, forbidden=0))
                i += 1
    return pd.DataFrame(rows)


BASE = [("healthy", "T_renewal", "deterioration", "multi_product", "monitor", 40),
        ("healthy", "T_restructure", "deterioration", "multi_product", "monitor", 40),
        ("healthy", "T_treasury", "deterioration", "multi_product", "monitor", 40),
        ("healthy", "H00", "inconclusive", "n/a", "normal", 400),
        ("distress", "P13", "inconclusive", "n/a", "normal", 40),
        ("decline", "P04", "deterioration", "multi_product", "monitor", 40),
        ("decline", "P05", "deterioration", "multi_product", "monitor", 40),
        ("decline", "P01", "deterioration", "multi_product", "monitor", 40)]


def _change(frame, scenario, k, **new):
    f = frame.copy()
    for unit in f.unit.unique():
        idx = f[(f.unit == unit) & (f.scenario_id == scenario)].index[:k]
        for col, value in new.items():
            f.loc[idx, col] = value
    return f


def test_no_change_passes_no_part_and_breaks_no_guardrail():
    off = _frame(BASE)
    r = P.judge(off, off)
    assert not r["broken_guardrails"] and not any(v["passes"] for v in r["parts"].values())


def test_part_a_passes_on_a_pooled_drop_with_no_pattern_rising():
    off = _frame(BASE)
    on = off
    for s in ("T_renewal", "T_restructure", "T_treasury"):
        on = _change(on, s, 10, verdict="inconclusive", concern="normal")
    r = P.judge(off, on)
    assert r["parts"]["A"]["passes"] and not r["broken_guardrails"]


def test_part_a_fails_when_one_pattern_rises_even_if_the_pool_falls():
    off = _change(_frame(BASE), "T_treasury", 5, verdict="inconclusive")
    on = _change(_change(_change(off, "T_renewal", 20, verdict="inconclusive"), "T_restructure", 20, verdict="inconclusive"),
                 "T_treasury", 40, verdict="deterioration")
    a = P.judge(off, on)["parts"]["A"]
    assert a["change"] < -0.10 and not a["passes"]


def test_a_look_alike_decline_losing_detection_breaks_its_own_guardrail():
    off = _frame(BASE)
    on = _change(off, "P05", 3, verdict="inconclusive")          # 7.5% of P05, 2.5% of all decliners
    assert any("P05" in g for g in P.judge(off, on)["broken_guardrails"])


def test_more_healthy_customers_reaching_an_rm_breaks_a_guardrail():
    off = _frame(BASE)
    on = _change(off, "H00", 5, concern="monitor")               # 5 of 520 healthy = 0.96 points
    assert any("reaching" in g for g in P.judge(off, on)["broken_guardrails"])


def test_part_c_counts_every_single_product_decline():
    off = _frame(BASE)
    on = _change(off, "P04", 20, scope="single_product")
    c = P.judge(off, on)["parts"]["C"]
    assert c["cases"] == 80 and c["passes"]


def test_a_part_with_under_twenty_cases_is_not_judged():
    off = _frame([("distress", "P13", "inconclusive", "n/a", "normal", 10)])
    on = _change(off, "P13", 10, verdict="contraction")
    b = P.judge(off, on)["parts"]["B"]
    assert not b["judged"] and not b["passes"]


# ------------------------------------------------------------------------------------------- guards
def test_start_dates_must_match_the_missing_months_of_feed_gap_customers():
    truth = pd.DataFrame(dict(customer_id=["f"], role=["healthy"], scenario_secondary=["T_feed"]))
    starts = pd.DataFrame(dict(customer_id=["f"], t0_month=pd.to_datetime(["2025-03-01"])))
    gaps = pd.DataFrame(dict(customer_id=["f", "f"], month=pd.to_datetime(["2025-03-01", "2025-04-01"])))
    P.check_starts(truth, starts, gaps)
    with pytest.raises(AssertionError):
        P.check_starts(truth, starts.assign(t0_month=pd.Timestamp("2025-02-01")), gaps)
    with pytest.raises(AssertionError):                                  # nothing to check against is not a pass
        P.check_starts(truth.assign(scenario_secondary=""), starts, gaps)


def test_pairing_requires_the_same_alert():
    off = _frame(BASE)
    on = off.copy()
    on.loc[0, "alert_id"] = "another"
    with pytest.raises(AssertionError):
        P.judge(off, on)


def test_validation_needs_the_frozen_commit_and_is_judged_once_per_switch(tmp_path):
    head, other = "a" * 40, "b" * 40
    P.val_guard("A", head, head=head, dirty=False, out=tmp_path)
    for frozen, dirty in ((None, False), (other, False), (head, True)):
        with pytest.raises(AssertionError):
            P.val_guard("A", frozen, head=head, dirty=dirty, out=tmp_path)
    (tmp_path / "p8_judge_val_A.json").write_text(json.dumps(dict(frozen_commit=head)), encoding="utf-8")
    with pytest.raises(AssertionError):                                  # A already judged
        P.val_guard("A", head, head=head, dirty=False, out=tmp_path)
    P.val_guard("B", head, head=head, dirty=False, out=tmp_path)         # another part, same frozen code
    with pytest.raises(AssertionError):                                  # changed code after seeing validation
        P.val_guard("B", other, head=other, dirty=False, out=tmp_path)


# ------------------------------------------------------------------------------------------- T1: the harness reproduces 12 §6.7
def test_harness_reproduces_the_published_val_figures():
    path = P.OUT / "p8_cases_val_off.parquet"
    if not path.exists():
        pytest.skip("run: python -m eval.p8_agent cases --split val")
    got = P.published_figures(pd.read_parquet(path), P.NAMES["val"])
    assert got["T_renewal"] == (136, 54) and got["T_restructure"] == (117, 57) and got["T_treasury"] == (88, 28)
    assert got["distress_at_or_after_onset"] == (12, 1)

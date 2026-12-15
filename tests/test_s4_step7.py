"""Program Stage 4 step 7: local model on held-out (amendment 15 Dec 2026, written before the harness). SYNTHETIC DATA ONLY."""
from __future__ import annotations

import pandas as pd

from eval import s4_agent as S
from washeej.schemas import EvidenceItem


def _cases():
    rows = []
    for ds in ("team_s4h_central_1", "team_s4h_central_2"):
        for i, v in enumerate(["deterioration", "contraction", "inconclusive", "seasonal"] * 10):
            rows.append(dict(customer_id=f"{ds}:CL-{i}", alert_id=f"ALM-{i:05d}", verdict=v))
    return pd.DataFrame(rows)


def test_held_out_sample_comes_from_the_first_held_out_dataset_only_and_skips_seasonal():
    c = _cases()
    picks = S.sample_alerts(c, 12, S.NAMES["heldout"][0])
    assert len(picks) == 12 and len(set(picks)) == 12
    first = c[c.customer_id.str.startswith("team_s4h_central_1:")].set_index("alert_id").verdict
    assert all(first[p] != "seasonal" for p in picks)
    assert S.sample_alerts(c, 12, S.NAMES["heldout"][0]) == picks          # fixed seed


def test_dev_sample_unchanged_by_the_amendment():
    c = _cases().assign(customer_id=lambda d: d.customer_id.str.replace("team_s4h_central_1", S.NAMES["dev"][0]))
    assert S.sample_alerts(c, 9) == S.sample_alerts(c, 9, S.NAMES["dev"][0])


def _item(tool, hyp, direction, strength, available=True, eid=None):
    return EvidenceItem(evidence_id=eid or f"E-{tool}-{hyp}-{direction}", tool=tool, hypothesis=hyp, direction=direction,
                        strength=strength, values={}, text="x", available=available)


def test_expected_tools_available_and_not_neutral_plus_strongest_for_and_against():
    ev = [_item("a", "deterioration", "for", 0.4), _item("b", "deterioration", "for", 0.9),
          _item("c", "deterioration", "against", 0.7), _item("d", "seasonal", "neutral", 0.5),
          _item("e", "deterioration", "for", 0.95, available=False), _item("f", "contraction", "against", 0.2)]
    x = S.expected_tools(ev, "deterioration", ["a", "b", "c", "d", "e", "f"])
    assert x["expected"] == ["a", "b", "c", "f"]
    assert x["strongest_for"] == "b" and x["strongest_against"] == "c"
    y = S.expected_tools(ev, "inconclusive", ["a", "b", "c", "d", "e", "f"])
    assert y["strongest_for"] is None and y["strongest_against"] is None
    z = S.expected_tools(ev, "deterioration", ["a", "c"])                  # only tools the model may choose
    assert z["expected"] == ["a", "c"] and z["strongest_for"] == "a"


def test_part_t_summary():
    rows = [dict(language="en", tools_called=["a", "b"], invalid_tool_calls=[], tool_selection_fallback=False, gate_passed=True,
                 expected=dict(expected=["a", "b", "c", "d"], strongest_for="a", strongest_against="c")),
            dict(language="en", tools_called=[], invalid_tool_calls=["zz"], tool_selection_fallback=True, gate_passed=False,
                 expected=dict(expected=["a", "b"], strongest_for="b", strongest_against=None))]
    t = S.part_t(rows)["en"]
    assert t["drafts"] == 2
    assert t["expected_tool_recall_pooled"] == 2 / 6                      # 2 of 4 + 0 of 2
    assert t["strongest_for_called"] == [1, 2] and t["strongest_against_called"] == [0, 1]
    assert t["invalid_tool_calls"] == 1 and t["fallback"] == 1 and t["gate_passed"] == 1


def test_ar_local_shares_use_the_final_attempt_only():
    rows = [dict(case="A", language="ar", last=False, rules=["G1 direction"]),
            dict(case="A", language="ar", last=True, rules=[]),
            dict(case="B", language="ar", last=True, rules=["G2 measure", "G3 near-repeat"]),
            dict(case="A", language="en", last=True, rules=[])]
    s = S.ar_local(rows)
    assert s["ar"]["drafts"] == 2 and s["ar"]["G1 direction"] == 0 and s["ar"]["G2 measure"] == 1 and s["ar"]["any"] == 1
    assert s["en"]["drafts"] == 1 and s["en"]["any"] == 0


def test_reading_sample_is_twelve_arabic_drafts_by_fixed_seed():
    rows = [dict(case=f"ALM-{i:05d}", language=lang) for i in range(40) for lang in ("en", "ar")]
    a = S.reading_sample(rows)
    assert len(a) == 12 and all(r["language"] == "ar" for r in a) and a == S.reading_sample(rows)


def test_reader_sees_the_models_text_when_the_gate_blocked_the_draft():
    stub = dict(headline="Inconclusive: the draft report was blocked by the evidence gate", statements=[], next_investigation="x")
    model = dict(headline="عنوان النموذج", statements=[dict(text="جملة", evidence_ids=["E1"])], next_investigation="خطوة")
    parse = lambda raw: model if raw == "last" else None
    blocked = dict(gate_passed=False, final_report=stub, raw_outputs=["first", "last"], gate_failures=["G1 direction: ..."])
    s = S.shown_report(blocked, parse)
    assert s["headline"] == "عنوان النموذج" and s["gate_failures"] == ["G1 direction: ..."] and "blocked" in s["source"]
    passed = dict(gate_passed=True, final_report=model, raw_outputs=["x"], gate_failures=[])
    assert S.shown_report(passed, parse)["headline"] == "عنوان النموذج"
    bad = dict(gate_passed=False, final_report=stub, raw_outputs=["{not json"], gate_failures=["output is not a valid report JSON"])
    def boom(raw):
        raise ValueError
    assert S.shown_report(bad, boom)["headline"] == "{not json"

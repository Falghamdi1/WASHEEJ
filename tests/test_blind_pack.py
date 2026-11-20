"""Phase C: the blind-review pack (eval/blind_pack.py) and its scorer. SYNTHETIC toy data only.

The pack is what teammates who did not build the generator review without seeing the answers. It must not leak
the scenario, the strength, the customer id or the company name, and the scorer must handle partial responses.
"""
import numpy as np
import pandas as pd
import pytest

from eval import blind_pack as BP


def test_sparkline_has_one_point_per_month_and_labels_the_range():
    svg = BP.sparkline([1.0, 2.0, 3.0, 2.0, 1.0] * 4 + [5.0, 5.0, 5.0, 5.0], label="Money in", fmt=lambda v: f"{v:.0f}")
    assert svg.startswith("<svg") and svg.count(",") >= 24 and "Money in" in svg and ">5<" in svg and ">1<" in svg


def test_sparkline_handles_constant_and_missing_values():
    assert "<svg" in BP.sparkline([3.0] * 24, label="x", fmt=str)
    assert "<svg" in BP.sparkline([np.nan] * 5 + [1.0] * 19, label="x", fmt=str)


def test_select_is_stratified_and_deterministic():
    extra = pd.DataFrame({
        "customer_id": [f"C{i}" for i in range(300)],
        "group": ["decline"] * 60 + ["lookalike"] * 90 + ["normal"] * 150,
        "scenario_id": ["S01"] * 20 + ["S02"] * 20 + ["S03"] * 20 + [f"L{i % 9 + 1:02d}" for i in range(90)] + ["S11"] * 150,
        "strength": ["subtle", "medium", "strong"] * 20 + [""] * 240})
    a, b = BP.select(extra, n_decline=6, n_lookalike=6, n_normal=6, seed=1), BP.select(extra, 6, 6, 6, seed=1)
    assert a == b and len(a) == 18 and len(set(a)) == 18
    g = extra.set_index("customer_id").group
    assert sum(g[c] == "decline" for c in a) == 6 and sum(g[c] == "lookalike" for c in a) == 6
    strengths = extra.set_index("customer_id").strength
    assert {strengths[c] for c in a if g[c] == "decline"} == {"subtle", "medium", "strong"}


def test_review_ids_are_shuffled_and_unrelated_to_group():
    ids = [f"C{i}" for i in range(20)]
    m1 = BP.review_ids(ids, seed=3)
    assert sorted(m1.values()) == [f"R{i:02d}" for i in range(1, 21)]
    assert [m1[c] for c in ids] != [f"R{i:02d}" for i in range(1, 21)]          # the review id does not follow the input order


def test_score_responses_computes_accuracy_agreement_and_realism(tmp_path):
    key = pd.DataFrame({"review_id": ["R01", "R02", "R03", "R04"], "is_declining": [True, True, False, False],
                        "onset_month": ["2026-01-01", "2026-03-01", None, None], "group": ["decline", "decline", "lookalike", "normal"],
                        "washeej_warning": [True, False, False, False], "washeej_any_case": [True, True, False, True]})
    r1 = pd.DataFrame({"reviewer": "A", "review_id": ["R01", "R02", "R03", "R04"], "is_declining": ["yes", "no", "no", "yes"],
                       "first_month_you_would_worry": ["2025-11", "", "", "2026-02"], "looks_realistic_1_5": [4, 4, 3, 5]})
    r2 = pd.DataFrame({"reviewer": "B", "review_id": ["R01", "R02", "R03", "R04"], "is_declining": ["yes", "yes", "unsure", "no"],
                       "first_month_you_would_worry": ["2026-01", "2026-04", "", ""], "looks_realistic_1_5": [2, 3, 3, 4]})
    s = BP.score_responses(key, [r1, r2])
    assert s["reviewers"]["A"]["accuracy_yes_no"] == pytest.approx(0.5)          # R01, R03 right; R02, R04 wrong
    assert s["reviewers"]["B"]["accuracy_yes_no"] == pytest.approx(1.0)          # unsure is not counted as an answer
    assert s["reviewers"]["B"]["unsure"] == 1
    assert s["reviewers"]["B"]["median_months_after_onset_when_correct"] == pytest.approx(0.5)   # 0 for R01, 1 for R02
    assert s["washeej"]["accuracy_any_case"] == pytest.approx(0.75) and s["washeej"]["accuracy_warning"] == pytest.approx(0.75)
    assert s["mean_realism_1_5"] == pytest.approx(3.5)
    assert 0 <= s["pairwise_agreement"] <= 1


def test_pack_html_does_not_leak_scenario_strength_or_id(tmp_path):
    html = BP.render_card("R07", dict(sector="retail", size="medium", employees=42),
                          series={"Money in": [1.0] * 24}, products=[("POS", "2020-01-05", None)],
                          events=[("2026-01-10", "اجتماع", "نص تجريبي")], months=pd.date_range("2024-11-01", periods=24, freq="MS"))
    assert "R07" in html and "نص تجريبي" in html
    for bad in ("CL-", "S01", "decline", "subtle", "strong", "lookalike"):
        assert bad not in html

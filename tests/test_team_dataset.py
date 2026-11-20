"""Team-schema (monthly) integration: loader, validation, Arabic handling, leakage, missing data, end to end.
SYNTHETIC DATA. Fast tests use a small generated workbook; tests on the approved workbook skip if it is absent."""
import hashlib

import pandas as pd
import pytest

from washeej import config
from washeej.team.arabic import classify, normalise

APPROVED = config.ROOT / "data" / "team" / "approved_v1"


@pytest.fixture(scope="module")
def small_team(tmp_path_factory):
    from washeej.sim.team_generator import generate
    from washeej.team.load import build
    d = tmp_path_factory.mktemp("team")
    n_per = {"S01": 2, "S02": 2, "S09": 2, "S11": 10, "S12": 3, "S13": 3}
    r = generate("team_gen_dev", d / "wb", n_per=n_per)
    man = build("team_small", r["xlsx"], d / "team_small")
    return d / "team_small", man


@pytest.fixture(scope="module")
def small_ctx(small_team):
    from washeej.team.context import TeamContext
    return TeamContext.load("team_small", small_team[0])


def _truth(ds):
    return pd.read_parquet(ds / "hidden" / "truth_hidden.parquet").set_index("customer_id").scenario_id   # test-only join


# ------------------------------------------------------------------ approved workbook
@pytest.mark.skipif(not (APPROVED / "STC_Bank_Dataset_populated.xlsx").exists(), reason="approved workbook not present")
def test_approved_originals_unchanged():
    sums = dict(reversed(line.split(" *")) for line in (APPROVED / "SHA256SUMS").read_text().splitlines() if line.strip())
    for name, h in sums.items():
        assert hashlib.sha256((APPROVED / name).read_bytes()).hexdigest() == h, f"{name} was modified"


@pytest.mark.skipif(not (APPROVED / "STC_Bank_Dataset_populated.xlsx").exists(), reason="approved workbook not present")
def test_approved_workbook_loads_and_maps_every_column(tmp_path):
    from washeej.team.fieldmap import FIELDS
    from washeej.team.load import build, split_headers
    man = build("team_v1", out_dir=tmp_path / "t")
    assert man["status"] in ("pass", "warn") and man["rows"]["monthly"] == 2880 and man["rows"]["customers"] == 120
    fm = pd.read_csv(tmp_path / "t" / "meta" / "field_map.csv", encoding="utf-8-sig")
    assert len(fm) == len(FIELDS) and fm.arabic_label.notna().all()
    pub = pd.read_parquet(tmp_path / "t" / "public" / "products.parquet")
    assert "close_reason" not in pub.columns                                   # the answer stays out of the inputs
    ev = pd.read_parquet(tmp_path / "t" / "public" / "events.parquet")
    assert ev.text_ar.str.contains("[؀-ۿ]").all()                    # Arabic text intact
    assert set(pub.data_origin) == {"SYNTHETIC"}


# ------------------------------------------------------------------ Arabic
def test_arabic_normalise_keeps_original_and_handles_variants():
    t = "أُرسلَ عرضٌ من بنكٍ آخر ٣ مرات"
    assert normalise(t) == normalise("ارسل عرض من بنك اخر 3 مرات")
    assert t == "أُرسلَ عرضٌ من بنكٍ آخر ٣ مرات"


@pytest.mark.parametrize("text,intent,other_bank", [
    ("نرجو تزويدنا بشهادة رصيد لتقديمها في منافسة حكومية", "statement_request", False),          # tender, not competitor
    ("لا توجد مؤشرات على تعامل الشركة مع بنك آخر والانخفاض بسبب تراجع المبيعات", "distress", False),  # negated
    ("إذا ما طابقتوا عرض البنك الثاني بننقل الحسابات الشهر الجاي", "exit_signal", True),             # dialect, conditional
    ("كم رسوم إصدار خطاب الضمان؟", "inquiry", False),                                              # fee question
])
def test_arabic_classifier_cases(text, intent, other_bank):
    c = classify(text)
    assert c["intent"] == intent and c["other_bank_reference"] is other_bank


# ------------------------------------------------------------------ generator + loader
def test_generator_is_reproducible(tmp_path):
    from washeej.sim.team_generator import generate
    a = generate("team_gen_dev", tmp_path / "a", n_per={"S01": 1, "S11": 2})
    b = generate("team_gen_dev", tmp_path / "b", n_per={"S01": 1, "S11": 2})
    pa = pd.read_excel(a["xlsx"], sheet_name="اللقطة الشهرية")
    pb = pd.read_excel(b["xlsx"], sheet_name="اللقطة الشهرية")
    pd.testing.assert_frame_equal(pa, pb)


def test_generated_workbook_passes_the_same_validation(small_team):
    _, man = small_team
    assert man["status"] in ("pass", "warn")


# ------------------------------------------------------------------ leakage and missing data
def test_evidence_does_not_change_when_the_future_changes(small_ctx):
    from washeej.tools import run_all
    a = next(x for x in small_ctx.alerts if pd.Timestamp(x.as_of) < small_ctx.monthly.month.max())
    before = [(e.evidence_id, e.values) for e in run_all(small_ctx, a)]
    later = small_ctx.monthly.month > pd.Timestamp(a.as_of)
    small_ctx.monthly.loc[later & (small_ctx.monthly.customer_id == a.customer_id), "inflow_amount"] *= 0.01
    small_ctx._m.clear()
    after = [(e.evidence_id, e.values) for e in run_all(small_ctx, a)]
    small_ctx.monthly.loc[later & (small_ctx.monthly.customer_id == a.customer_id), "inflow_amount"] *= 100
    small_ctx._m.clear()
    assert before == after


def test_missing_feed_is_not_read_as_zero_activity(small_team):
    from washeej.agent import investigate
    from washeej.team.context import TeamContext
    ds, _ = small_team
    gap = set(_truth(ds)[lambda s: s == "S13"].index)
    aware = TeamContext.load("team_small", ds)
    naive = TeamContext.load("team_small", ds, ignore_coverage=True)
    det = lambda ctx: [a for a in ctx.alerts if a.customer_id in gap
                       and investigate(ctx, a, mode="template").report.verdict.value == "deterioration"]
    assert det(aware) == []
    assert len(det(naive)) >= 1          # the same data, trusting the zeros, would raise false deterioration cases


# ------------------------------------------------------------------ end to end
def test_end_to_end_gate_and_distinctions(small_team, small_ctx):
    from washeej.agent import investigate
    truth = _truth(small_team[0])
    out = []
    for a in small_ctx.alerts:
        inv = investigate(small_ctx, a, mode="template")
        assert inv.gate.passed, inv.gate.failures
        assert inv.report.synthetic_data and inv.report.human_review_required
        out.append((truth[a.customer_id], inv.report.verdict.value))
    v = pd.DataFrame(out, columns=["sc", "verdict"])
    assert not ((v.sc == "S09") & (v.verdict == "deterioration")).any()        # distress is not a move
    assert ((v.sc == "S09") & (v.verdict == "contraction")).any()
    assert not ((v.sc.isin(["S11", "S12"])) & (v.verdict == "deterioration")).any()
    assert ((v.sc == "S01") & (v.verdict == "deterioration")).any()


def test_monthly_outcome_never_reports_unobserved_months(small_ctx):
    from washeej.team.outcome import outcome_after_monthly
    last = max(small_ctx.alerts, key=lambda a: a.as_of)
    o = outcome_after_monthly(small_ctx, last, action_date=small_ctx.monthly.month.max().date())
    assert o.status == "insufficient_follow_up" and o.follow_up_weeks_available == 0

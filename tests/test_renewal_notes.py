"""Detection loop, iteration 2: an RM note that records a facility RENEWAL is evidence against a move, not an exit.

Why: a renewed facility (old contract closed, new one agreed) looked like 'financing: early repayment' + 'products: closed',
which reached the two-family warning threshold. Counting the closure once (iteration 1) cost refinancing recall. A note that says
the facility was renewed is independent, honest context: it removes the closure/repayment evidence and adds an evidence-for-staying item.
General Arabic only: a renewal word next to a facility word, not negated; no phrase from the generator is hard-coded.
"""
import numpy as np
import pandas as pd
import pytest

from tests.test_diagnosis_gate import _alert
from washeej.sim import team_generator as TG
from washeej.sim import team_generator_v2 as G2
from washeej.team.arabic import mentions_renewal
from washeej.team.tools import product_usage_check


@pytest.mark.parametrize("text", [
    "العميل جدّد التسهيل بشروط جديدة وأُغلق العقد القديم",
    "تم تجديد التسهيل الائتماني لمدة سنة إضافية",
    "تمديد الحد التمويلي لسنة أخرى بنفس الشروط",
    "المدير المالي أكد تجديد التمويل مع البنك هذا الأسبوع",
    "سؤال عن موعد تفعيل التسهيل المجدد بعد إغلاق العقد السابق",
])
def test_renewal_is_recognised(text):
    assert mentions_renewal(text) is True


@pytest.mark.parametrize("text", [
    "العميل لن يجدد التسهيل ويفكر في نقل التمويل لبنك آخر",
    "رفض تجديد التسهيل وطلب خطاب مخالصة",
    "لا ينوي تجديد عقد التمويل بعد انتهاء المدة",
    "تم رفض طلب التمديد من جهة أخرى",
    "طلب خطاب مخالصة لسداد التمويل كاملاً قبل موعده",
    "العميل يسأل عن موعد تجديد الإقامة للموظفين",
    "قدّم عرضاً جديداً من بنك آخر وطلب مطابقته",
    "",
])
def test_non_renewals_are_not(text):
    assert mentions_renewal(text) is False


def test_no_note_in_either_generator_pool_is_a_renewal_except_the_renewal_notes():
    hits = []
    for kind, items in {**TG.TEXTS, **G2.TXT}.items():
        for _, s in items:
            if mentions_renewal(s):
                hits.append(kind)
    assert set(hits) == {"facility_renewal"}


# ---- the evidence tool ---------------------------------------------------------------------------------------------
class Stub:
    """Just enough context for product_usage_check: a facility repaid in the last month and closed in December."""
    def __init__(self, notes):
        months = pd.date_range("2024-04-01", "2025-01-01", freq="MS")
        loan = np.where(months < pd.Timestamp("2025-01-01"), 79619.0, 0.0)
        self.monthly = pd.DataFrame({"customer_id": "C-0001", "month": months, "loan_outstanding": loan, "dpd_days": 0.0, "payroll_employees": 0.0,
                                     "pos_volume": 0.0, "ecom_volume": 0.0, "active_pos_terminals": 0.0})
        self.products = pd.DataFrame([dict(customer_id="C-0001", product_code="WCF", open_date=pd.Timestamp("2020-06-15"), close_date=pd.Timestamp("2024-12-03")),
                                      dict(customer_id="C-0001", product_code="CASA", open_date=pd.Timestamp("2020-06-15"), close_date=pd.NaT)])
        self.notes = notes

    def upto(self, cid, end):
        return self.monthly[self.monthly.month <= pd.Timestamp(end)]

    def products_asof(self, cid, month):
        return {"CASA"}

    def products_ever(self, cid):
        return {"CASA", "WCF"}

    def customer(self, cid):
        return pd.Series(dict(employees_count=50))

    def events_upto(self, cid, as_of, days=120):
        return self.notes


def notes(renewal):
    return pd.DataFrame([dict(event_id="EV-1", customer_id="C-0001", event_date=pd.Timestamp("2024-12-04"), intent="inquiry", renewal_reference=renewal)])


def kinds(items):
    return {(e.hypothesis, e.direction, "financing" if "financing_outstanding_now_sar" in e.values else ("closure" if "closed_products" in e.values else "other"))
            for e in items if e.available}


def test_without_a_renewal_note_the_repayment_and_the_closure_count_as_before():
    k = kinds(product_usage_check(Stub(notes(False)), _alert()))
    assert ("deterioration", "for", "financing") in k and ("deterioration", "for", "closure") in k


def test_with_a_renewal_note_they_are_replaced_by_one_evidence_against():
    items = product_usage_check(Stub(notes(True)), _alert())
    k = kinds(items)
    assert ("deterioration", "for", "financing") not in k and ("deterioration", "for", "closure") not in k
    ag = [e for e in items if e.direction == "against" and e.hypothesis == "deterioration" and e.values.get("renewal_notes")]
    assert len(ag) == 1 and "renew" in ag[0].text.lower() and ag[0].strength >= 0.4


def test_a_renewal_note_does_not_excuse_other_product_closures():
    s = Stub(notes(True))
    s.products = pd.concat([s.products, pd.DataFrame([dict(customer_id="C-0001", product_code="PAYROLL", open_date=pd.Timestamp("2021-01-01"),
                                                           close_date=pd.Timestamp("2024-12-20"))])], ignore_index=True)
    items = product_usage_check(s, _alert())
    closed = [e.values["closed_products"] for e in items if "closed_products" in e.values]
    assert closed == ["PAYROLL"]


def test_context_without_the_renewal_column_still_works():
    n = notes(True).drop(columns=["renewal_reference"])
    k = kinds(product_usage_check(Stub(n), _alert()))
    assert ("deterioration", "for", "financing") in k           # no column, no renewal knowledge: unchanged behaviour

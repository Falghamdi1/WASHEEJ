"""Detection loop, iteration 1: a closed product and the same product's own activity drop are ONE event, not two families.

A closed working-capital facility shows up as 'financing: early repayment' AND 'products: 1 product closed'; a closed POS shows up as
'cards' AND 'products'; a closed payroll product as 'payroll' AND 'products'. Counting both made a single event reach the
two-family warning threshold (breadth 2). A closure still counts as its own family when nothing else explains it.
"""
import pytest

from tests.test_diagnosis_gate import _alert, ev
from washeej.diagnose import diagnose
from washeej.report import template_report
from washeej.team.concern import assess

FIN = dict(tool="product_usage_check", h="deterioration", d="for", s=0.5, values={"financing_outstanding_now_sar": 0, "financing_outstanding_usual_sar": 79619},
           text="Financing outstanding fell to SAR 0 from a usual SAR 79,619 with no arrears.")
POSV = dict(tool="product_usage_check", h="deterioration", d="for", s=0.5, values={"pos_change_pct": -80.0, "active_terminals_now": 0},
            text="POS sales changed -80.0% with no e-commerce channel.")
PAY = dict(tool="product_usage_check", h="deterioration", d="for", s=0.4, values={"payroll_employees_now": 40, "payroll_employees_usual": 88},
           text="Payroll through this bank now covers 40 employees against a usual 88.")
LIQ = dict(tool="transfer_destination_check", h="deterioration", d="for", s=0.4, values={"own_transfer_out_now": 90000}, text="Transfers to own accounts at other banks rose.")


def closure(codes, s=0.25):
    return dict(tool="product_usage_check", h="deterioration", d="for", s=s,
                values={"products_closed_last_6_months": len(codes), "lookback_months": 6, "closed_products": ", ".join(sorted(codes))},
                text=f"{len(codes)} operating product(s) closed in the last 6 months ({', '.join(sorted(codes))}).")


def run(*items):
    evs = [ev(f"E{i}", **it) for i, it in enumerate(items, 1)]
    a = _alert()
    dx = diagnose(a, evs)
    return assess(a, dx, template_report(a, dx))


def test_facility_closure_plus_repayment_is_one_family():
    r = run(FIN, closure(["WCF"]))
    assert r.families == ["financing"] and r.breadth == 1


def test_pos_closure_plus_pos_drop_is_one_family():
    r = run(POSV, closure(["POS"]))
    assert r.families == ["cards"] and r.breadth == 1


def test_payroll_closure_plus_headcount_drop_is_one_family():
    r = run(PAY, closure(["PAYROLL"]))
    assert r.families == ["payroll"] and r.breadth == 1


def test_a_closure_nothing_else_explains_still_counts_as_its_own_family():
    r = run(LIQ, closure(["WCF"]))                 # facility closed but no repayment evidence: still a separate signal
    assert r.families == ["liquidity", "products"] and r.breadth == 2


def test_a_closure_of_an_unmapped_product_still_counts():
    r = run(PAY, closure(["CARD"]))                # a card closure is not explained by payroll
    assert r.families == ["payroll", "products"]


def test_mixed_closures_are_merged_only_if_every_closed_product_is_explained():
    r = run(FIN, closure(["WCF", "CARD"]))         # CARD is not explained by financing: the closure family stays
    assert r.families == ["financing", "products"]
    r = run(FIN, PAY, closure(["WCF", "PAYROLL"]))  # both explained by their own families
    assert r.families == ["financing", "payroll"]


def test_independent_signals_still_reach_the_warning_threshold():
    r = run(FIN, LIQ, closure(["WCF"]))            # financing + liquidity are independent
    assert r.breadth == 2

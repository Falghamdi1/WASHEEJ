"""Detection loop, iteration 3: materiality floors on small numbers. A percentage on a tiny count or amount is not evidence.

  transfers   the 2%-of-money-in floor applies to the INCREASE (excess over the customer's usual level), not to the level
  headcount   a payroll drop needs at least 2 employees: one person leaving is turnover, not migration
  users       a portal-user pattern needs at least 3 usual users: one person leaving a 2-user account is not disengagement
Real movements stay evidence: the floors only remove changes too small to mean anything.
"""
import numpy as np
import pandas as pd
import pytest

from tests.test_diagnosis_gate import _alert
from washeej.team.tools import engagement_check, product_usage_check, transfer_destination_check

MONTHS = pd.date_range("2024-04-01", "2025-01-01", freq="MS")        # base 2024-05..2024-10, window 2024-11..2025-01 for as_of 2025-01-04


class Ctx:
    def __init__(self, **series):
        n = len(MONTHS)
        base = dict(inflow_amount=1_000_000.0, own_transfer_out_other_banks=10_000.0, payroll_employees=40.0, dpd_days=0.0, digital_logins=200.0,
                    active_users=10.0, pos_volume=0.0, ecom_volume=0.0, active_pos_terminals=0.0, loan_outstanding=0.0)
        self.monthly = pd.DataFrame({"customer_id": "C-0001", "month": MONTHS, **{k: np.full(n, v) for k, v in base.items()}})
        for k, (before, after) in series.items():
            self.monthly[k] = np.where(MONTHS < pd.Timestamp("2024-11-01"), before, after).astype(float)
        self.products = pd.DataFrame(columns=["customer_id", "product_code", "open_date", "close_date"])

    def upto(self, cid, end):
        return self.monthly[self.monthly.month <= pd.Timestamp(end)]

    def products_asof(self, cid, month):
        return set()

    products_ever = lambda self, cid: set()
    customer = lambda self, cid: pd.Series(dict(employees_count=50))
    events_upto = lambda self, cid, as_of, days=120: pd.DataFrame(columns=["event_id", "renewal_reference"])


def fors(items):
    return [e for e in items if e.available and e.direction == "for" and e.hypothesis == "deterioration"]


# ---- transfers ------------------------------------------------------------------------------------------------------
def test_a_rise_that_is_small_next_to_money_in_is_not_evidence_even_if_the_level_passes_the_floor():
    # usual 1.4k, now 2.4k on 117k money in: the level is 2.1% but the INCREASE is 0.9% of money in
    c = Ctx(inflow_amount=(117_000, 117_000), own_transfer_out_other_banks=(1_406, 2_456))
    assert fors(transfer_destination_check(c, _alert())) == []


def test_a_material_increase_is_still_evidence():
    c = Ctx(own_transfer_out_other_banks=(10_000, 40_000))              # +30k on 1M money in = 3%
    assert len(fors(transfer_destination_check(c, _alert()))) == 1


def test_the_boundary_is_two_percent_of_money_in():
    assert fors(transfer_destination_check(Ctx(own_transfer_out_other_banks=(10_000, 29_000)), _alert())) == []       # +19k = 1.9%
    assert len(fors(transfer_destination_check(Ctx(own_transfer_out_other_banks=(10_000, 31_000)), _alert()))) == 1  # +21k = 2.1%


# ---- headcount ------------------------------------------------------------------------------------------------------
def test_losing_one_employee_is_turnover_not_payroll_migration():
    assert fors(product_usage_check(Ctx(payroll_employees=(3, 2)), _alert())) == []
    assert fors(product_usage_check(Ctx(payroll_employees=(4, 3)), _alert())) == []


def test_losing_two_or_more_employees_is_still_evidence():
    assert len(fors(product_usage_check(Ctx(payroll_employees=(4, 2)), _alert()))) == 1
    assert len(fors(product_usage_check(Ctx(payroll_employees=(88, 60)), _alert()))) == 1


# ---- portal users ---------------------------------------------------------------------------------------------------
def test_one_user_leaving_a_two_user_account_is_not_disengagement():
    c = Ctx(digital_logins=(200, 100), active_users=(2, 1))
    assert fors(engagement_check(c, _alert())) == []


def test_a_real_drop_in_a_larger_user_base_is_still_evidence():
    c = Ctx(digital_logins=(200, 110), active_users=(8, 4))
    assert len(fors(engagement_check(c, _alert()))) == 1


def test_three_usual_users_is_enough_to_speak_of_a_pattern():
    c = Ctx(digital_logins=(200, 110), active_users=(3, 1))
    assert len(fors(engagement_check(c, _alert()))) == 1

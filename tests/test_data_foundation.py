"""Phase 0-1 acceptance tests: contracts, taxonomy, validation, customer isolation, aggregation."""
from datetime import date

import pandas as pd
import pytest

from tests.conftest import frame, make_txn
from washeej.ingest.validate import validate_transactions
from washeej.metrics.panel import weekly_panel
from washeej.schemas import Alert, EvidenceItem, MeasureChange, Report, Statement, Window
from washeej.taxonomy import validate_taxonomy

AS_OF = date(2024, 12, 31)


def test_taxonomy_consistent():
    validate_taxonomy()


def test_contract_round_trip():
    a = Alert(alert_id="A-1", customer_id="C-0001", as_of=date(2025, 1, 4),
              window=Window(start=date(2024, 11, 3), end=date(2025, 1, 4)), detector="x",
              measures=[MeasureChange(measure="collections_total", actual_sar=1.0, expected_sar=2.0, lower_band_sar=1.5,
                                      change_pct=-50.0, weeks_below_band=5, weeks_in_window=8)],
              trigger_measure="collections_total", anomaly_score=3.2, history_weeks=150)
    assert Alert.model_validate_json(a.model_dump_json()) == a
    r = Report(alert_id="A-1", customer_id="C-0001", verdict="inconclusive", confidence="n/a", headline="h",
               statements=[Statement(text="t", kind="unknown")], missing_evidence=["x"],
               recommended_action_id="PB-INC-01", next_investigation="n", generated_by="template")
    assert Report.model_validate_json(r.model_dump_json()) == r
    with pytest.raises(Exception):
        EvidenceItem(evidence_id="E1", tool="t", hypothesis="seasonal", direction="for", strength=1.5, values={}, text="")


def _validate(rows, accounts):
    return validate_transactions(frame(rows), accounts, as_of=AS_OF)


def test_customer_mismatch_is_quarantined_not_reassigned(accounts):
    rows = [make_txn("T1", "A1", "C1", date(2024, 5, 1)),
            make_txn("T2", "A1", "C2", date(2024, 5, 1))]          # account A1 belongs to C1
    clean, q, rep = _validate(rows, accounts)
    assert list(clean.txn_id) == ["T1"]
    assert q.set_index("txn_id").loc["T2", "reason"] == "customer_account_mismatch"
    assert rep.reconciles()


def test_missing_ids_unknown_account_bad_dates_currency_amount(accounts):
    rows = [make_txn("T1", None, "C1", date(2024, 5, 1)),
            make_txn("T2", "A9", "C1", date(2024, 5, 1)),
            make_txn("T3", "A1", "C1", date(2031, 1, 1)),
            make_txn("T4", "A1", "C1", date(2022, 6, 1)),            # before account opened
            make_txn("T5", "A1", "C1", date(2024, 5, 1), currency="USD"),
            make_txn("T6", "A1", "C1", date(2024, 5, 1), amount=-5.0),
            make_txn("T7", "A1", "C1", date(2024, 5, 1), flow_type="made_up"),
            make_txn("T8", "A1", "C1", date(2024, 5, 1), direction="out"),  # contradicts taxonomy
            make_txn("T9", "A1", "C1", date(2024, 5, 1))]
    clean, q, rep = _validate(rows, accounts)
    assert list(clean.txn_id) == ["T9"]
    reasons = q.set_index("txn_id")["reason"].to_dict()
    assert reasons == {"T1": "missing_account_id", "T2": "unknown_account", "T3": "date_out_of_range",
                       "T4": "before_account_open", "T5": "non_sar_currency", "T6": "non_positive_amount",
                       "T7": "unknown_flow_type", "T8": "taxonomy_inconsistent"}
    assert rep.reconciles()


def test_duplicates(accounts):
    r = make_txn("T1", "A1", "C1", date(2024, 5, 1))
    rows = [r, dict(r), make_txn("T2", "A1", "C1", date(2024, 5, 2), amount=10),
            make_txn("T2", "A1", "C1", date(2024, 5, 2), amount=99)]   # same id, different content
    clean, q, rep = _validate(rows, accounts)
    assert list(clean.txn_id) == ["T1"]
    assert rep.n_duplicates_removed == 1
    assert set(q.reason) == {"conflicting_duplicate_id"} and len(q) == 2
    assert rep.reconciles()


def test_reversals_net_out_and_orphans_quarantined(accounts):
    rows = [make_txn("T1", "A1", "C1", date(2024, 5, 1), amount=500),
            make_txn("T1R", "A1", "C1", date(2024, 5, 1), amount=500, status="reversal", reversal_of="T1"),
            make_txn("T2", "A1", "C1", date(2024, 5, 1), amount=70),
            make_txn("T3R", "A1", "C1", date(2024, 5, 1), amount=70, status="reversal", reversal_of="NOPE"),
            make_txn("T4", "A1", "C1", date(2024, 5, 1), amount=80),
            make_txn("T4R", "A1", "C1", date(2024, 5, 1), amount=81, status="reversal", reversal_of="T4")]
    clean, q, rep = _validate(rows, accounts)
    assert sorted(clean.txn_id) == ["T2", "T4"]
    assert rep.n_reversal_rows_netted == 2
    assert set(q.txn_id) == {"T3R", "T4R"}
    assert rep.reconciles()


def test_panel_isolation_zero_weeks_and_lifecycle(accounts, customers, holdings):
    rows = [make_txn("T1", "A1", "C1", date(2024, 5, 5), amount=100),   # Sunday
            make_txn("T2", "A1", "C1", date(2024, 5, 11), amount=50),   # Saturday, same Sun-Sat week
            make_txn("T3", "A2", "C2", date(2024, 5, 6), amount=7),
            make_txn("T4", "A1b", "C1", date(2024, 5, 7), flow_type="pos_settlement", amount=30),
            make_txn("T5", "A1", "C1", date(2024, 5, 19), amount=1)]
    clean, _, _ = _validate(rows, accounts)
    customers = customers.assign(onboard_date=date(2024, 5, 5))
    p = weekly_panel(clean, customers, holdings, end="2024-05-25")
    get = lambda c, m, w: p[(p.customer_id == c) & (p.measure == m) & (p.week_start == pd.Timestamp(w))]
    assert get("C1", "transfer_collections", "2024-05-05").value_sar.item() == 150
    assert get("C1", "collections_total", "2024-05-05").value_sar.item() == 180
    assert get("C2", "transfer_collections", "2024-05-05").value_sar.item() == 7      # never mixed with C1
    assert get("C1", "transfer_collections", "2024-05-12").value_sar.item() == 0      # explicit zero week
    assert get("C2", "pos_collections", "2024-05-05").empty                           # POS never adopted by C2
    assert (p.week_start.dt.day_of_week == 6).all()                                     # weeks start Sunday
    # totals reconcile with the clean ledger per customer
    tc = clean[clean.flow_type.isin(["transfer_collection", "pos_settlement"])].groupby("customer_id").amount_sar.sum()
    pc = p[p.measure == "collections_total"].groupby("customer_id").value_sar.sum()
    assert (tc.sort_index() == pc.sort_index()).all()

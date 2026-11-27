"""Program Phase 6, Workstream 4: canonical model and cross-bank mapping prototype (decision D-4). SYNTHETIC DATA ONLY.

Acceptance:
  - nothing ambiguous or critical is mapped without a person confirming it; nothing auto-mapped is wrong;
  - label-like fields are kept out of model inputs;
  - four differently shaped fictional banks round-trip to the money-in figures the product reads today;
  - coverage distinguishes received, genuine zero, late, missing and unavailable;
  - the canonical package never imports the generator, detection code or hidden truth.
"""
import ast
from pathlib import Path

import pandas as pd
import pytest

from canon import catalogue as K
from canon import coverage as CV
from canon import mapping as M
from tests import p6_banks as B


def status(props, field):
    return {p.source_field: p for p in props}[field]


# ---------------------------------------------------------------- never guess what is ambiguous or critical
@pytest.mark.parametrize("cols,field", [
    (["customer_id", "balance", "date"], "balance"),          # ledger or available balance?
    (["customer_id", "date", "amount"], "date"),               # booking or value date?
])
def test_ambiguous_headers_go_to_a_person(cols, field):
    df = pd.DataFrame({c: ([1.0, 2.0] if c in ("balance", "amount") else pd.to_datetime(["2025-01-01", "2025-01-02"]) if c == "date" else ["C1", "C2"]) for c in cols})
    p = status(M.propose(df, bank="X"), field)
    assert p.status == "confirm" and len(p.candidates) >= 2, p


def test_signed_amounts_are_not_silently_read_as_money_in():
    df = pd.DataFrame({"customer_id": ["C1", "C2"], "amount": [100.0, -40.0]})
    p = status(M.propose(df, bank="X"), "amount")
    assert p.status == "confirm" and "signed" in " ".join(p.reasons)


def test_a_code_list_is_never_translated_without_confirmation():
    """Same labels can mean different things at another bank ('A' active or approved?)."""
    df = pd.DataFrame({"customer_id": ["C1", "C2"], "status": ["A", "C"]})
    assert status(M.propose(df, bank="X"), "status").status in ("confirm", "unmapped")


@pytest.mark.parametrize("field", ["churn_flag", "closure_reason", "decline_next_90d", "سبب الإغلاق", "scenario"])
def test_label_like_fields_never_reach_inputs(field):
    df = pd.DataFrame({"customer_id": ["C1"], field: ["x"]})
    p = status(M.propose(df, bank="X"), field)
    assert p.status == "truth" and p.canonical is None


def test_every_critical_canonical_field_needs_confirmation():
    crit = [f for f in K.FIELDS.values() if f.criticality == "critical"]
    assert crit
    for f in crit:
        df = pd.DataFrame({f.name: [None]})
        p = status(M.propose(df, bank="X", table=f.table), f.name)
        assert p.status != "auto", f.key


# ---------------------------------------------------------------- coverage states
def test_five_coverage_states():
    sched = pd.DataFrame({"source": ["tx", "tx", "tx", "tx"], "period": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-03-01", "2025-04-01"]),
                          "due_at": pd.to_datetime(["2025-02-02", "2025-03-02", "2025-04-02", "2025-05-02"])})
    got = pd.DataFrame({"source": ["tx", "tx"], "period": pd.to_datetime(["2025-01-01", "2025-02-01"]), "rows": [120, 0]})
    s = CV.states(sched, got, available={"tx"}, as_of=pd.Timestamp("2025-05-04"), tolerance_days=5)
    assert list(s.state) == ["received", "genuine_zero", "missing", "late"]
    assert CV.states(sched, got, available=set(), as_of=pd.Timestamp("2025-05-04")).state.eq("unavailable").all()


# ---------------------------------------------------------------- four fictional banks
need_data = pytest.mark.skipif(not B.DEV.exists(), reason="v3.1 central development data not generated here")


@pytest.fixture(scope="module")
def s():
    return B.sample()


def _confirm_and_apply(tables, truths, bank):
    out = {}
    for name, df in tables.items():
        truth = truths[name]
        props = M.propose(df, bank=bank, table=name)
        for p in props:                                   # the check that matters: no silent wrong mapping
            exp = truth[p.source_field][0]
            if p.status == "auto":
                assert p.canonical == exp, (bank, p)
            if exp and K.FIELDS[exp].criticality == "critical":
                assert p.status != "auto", (bank, p)
            if truth[p.source_field][1] == "truth":
                assert p.status == "truth", (bank, p)
        answers = {f: v for f, v in truth.items() if v[0]}
        mp = M.confirm(props, answers, bank=bank, version="test-1")
        out[name] = M.apply(mp, df)
    return out


def _money_in(canon_tx):
    t = canon_tx[canon_tx.flow.isin(["collection", "pos", "ecom"]) & (canon_tx.direction == "in")]
    return t.groupby(["customer_id", t.booking_date.dt.to_period("M").dt.to_timestamp()]).amount.sum()


def _expected(s):
    m = s["monthly"].merge(s["cov"].rename(columns={"month": "month"}), on=["customer_id", "month"])
    m = m[m.status == "received"]
    return m.set_index(["customer_id", "month"]).inflow_amount


@need_data
@pytest.mark.parametrize("render", [B.bank_a, B.bank_d])
def test_event_banks_round_trip_to_the_money_in_the_product_reads(s, render):
    tables, truth = render(s)
    c = _confirm_and_apply(tables, truth, render.__name__)
    got, exp = _money_in(c["transactions"]), _expected(s)
    got.index.names = exp.index.names
    pd.testing.assert_series_equal(got.reindex(exp.index).fillna(0).round(), exp.astype(float), check_names=False, check_index_type=False, check_exact=False, rtol=0, atol=1)


@need_data
def test_account_keyed_bank_joins_through_accounts_and_reads_signed_amounts(s):
    tables, truth = B.bank_c(s)
    c = _confirm_and_apply(tables, truth, "bank_c")
    tx = M.attach_customer(c["transactions"], c["accounts"])
    got, exp = _money_in(tx), _expected(s)
    got.index.names = exp.index.names
    pd.testing.assert_series_equal(got.reindex(exp.index).fillna(0).round(), exp.astype(float), check_names=False, check_index_type=False, check_exact=False, rtol=0, atol=1)


@need_data
def test_monthly_only_bank_maps_to_monthly_flows_and_offers_no_short_horizon(s):
    tables, truth = B.bank_b(s)
    c = _confirm_and_apply(tables, truth, "bank_b")["monthly_flows"]
    got = c.groupby(["customer_id", "month"]).amount.sum()
    exp = _expected(s)
    got.index.names = exp.index.names
    pd.testing.assert_series_equal(got.reindex(exp.index).fillna(0).round(), exp.astype(float), check_names=False, check_index_type=False, check_exact=False, rtol=0, atol=1)
    assert K.horizons_supported({"monthly_flows"}) == [30, 60, 90]
    assert K.horizons_supported({"transactions"}) == [7, 30, 60, 90]


@need_data
def test_provenance_is_kept_on_every_row(s):
    tables, truth = B.bank_a(s)
    c = _confirm_and_apply(tables, truth, "bank_a")["transactions"]
    assert set(c["_bank"]) == {"bank_a"} and set(c["_mapping_version"]) == {"test-1"}


# ---------------------------------------------------------------- separation
def test_canon_imports_no_generator_detection_or_hidden_truth():
    root = Path(K.__file__).parent
    bad = ("washeej.sim", "washeej.detect", "washeej.team", "washeej.diagnose", "washeej.agent", "eval")
    for p in root.rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert "hidden" not in src.replace("hidden truth", ""), p
        for node in ast.walk(ast.parse(src)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else ([node.module] if isinstance(node, ast.ImportFrom) else [])
            assert not any(str(n).startswith(b) for n in names for b in bad), (p, names)


def test_auto_accepted_fields_are_listed_for_sign_off_and_a_person_can_override_them():
    df = pd.DataFrame({"customer_id": ["C1"], "cpty_ref": ["P1"], "txn_count": [3]})
    props = M.propose(df, bank="X", table="transactions")
    mp = M.confirm(props, {}, bank="X", version="v1")
    assert mp.auto == ["cpty_ref", "txn_count"] and mp.pending == ["customer_id"]
    mp2 = M.confirm(props, {"txn_count": ("transactions.count", None), "customer_id": ("transactions.customer_id", None)}, bank="X", version="v2")
    assert mp2.auto == ["cpty_ref"] and not mp2.pending


def test_duplicates_are_removed_by_reference_never_by_look_alike_rows():
    df = pd.DataFrame({"transaction_ref": ["R1", "R2", "R2"], "amount": [100.0, 100.0, 100.0]})
    out, n = M.dedupe(df)
    assert n == 1 and list(out.transaction_ref) == ["R1", "R2"]         # R1 and R2 look alike but are both genuine
    same, n2 = M.dedupe(df.drop(columns=["transaction_ref"]))
    assert n2 is None and len(same) == 3                                  # no reference: nothing is removed

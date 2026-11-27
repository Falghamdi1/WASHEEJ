"""Canonical field catalogue (Program Phase 6 prototype, decision D-4). SYNTHETIC DATA ONLY in this repository.

Every bank maps onto these fields. Each field has a type, a criticality and known names in English and Arabic.
  critical  a wrong mapping changes the evidence (keys, dates, amounts, direction, flow class): a person ALWAYS confirms
  useful    auto-mapped only when the header match is unambiguous
  optional  as useful
Code fields (closed value lists) are always confirmed: the same label can mean different things at another bank.
Derived from the v3 data model (deliverables/data_intelligence/02_Improved_Data_Architecture.md section 2).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Field:
    table: str
    name: str
    kind: str                       # id | datetime | number | code | bool | text
    criticality: str                # critical | useful | optional
    names: tuple[str, ...] = field(default_factory=tuple)

    @property
    def key(self) -> str:
        return f"{self.table}.{self.name}"


CUST = ("customer_id", "cust_ref", "client", "client_id", "cif", "customer_no", "رقم العميل", "العميل")
ACCT = ("account_id", "account_no", "accountno", "acct", "acct_no", "iban", "رقم الحساب")

_F = [
    Field("customers", "customer_id", "id", "critical", CUST),
    Field("customers", "sector", "code", "useful", ("sector", "industry", "القطاع")),
    Field("customers", "size_band", "code", "optional", ("size_band", "segment", "الشريحة")),
    Field("customers", "onboard_date", "datetime", "optional", ("onboard_date", "opening_date", "تاريخ الانضمام")),
    Field("accounts", "account_id", "id", "critical", ACCT),
    Field("accounts", "customer_id", "id", "critical", CUST),
    Field("accounts", "product", "code", "useful", ("product", "product_code", "المنتج")),
    Field("transactions", "customer_id", "id", "critical", CUST),
    Field("transactions", "account_id", "id", "critical", ACCT),
    Field("transactions", "booking_date", "datetime", "critical", ("booking_date", "txn_date", "posting_date", "transaction_date",
                                                                   "date", "تاريخ العملية", "تاريخ القيد")),
    Field("transactions", "value_date", "datetime", "useful", ("value_date", "valuedate", "date", "تاريخ الاستحقاق")),
    Field("transactions", "amount", "number", "critical", ("amount", "amt", "txn_amt", "value", "signed_amount", "المبلغ", "القيمة")),
    Field("transactions", "direction", "code", "critical", ("direction", "dr_cr", "in_out", "debit_credit", "الاتجاه")),
    Field("transactions", "flow", "code", "critical", ("flow", "txn_type", "txn_code", "category", "transaction_type", "نوع العملية")),
    Field("transactions", "counterparty_id", "id", "useful", ("counterparty_id", "cpty_ref", "cpty", "counterparty", "الطرف المقابل")),
    Field("transactions", "counterparty_bank", "code", "optional", ("counterparty_bank", "cpty_bank", "بنك الطرف المقابل")),
    Field("transactions", "is_own_account", "bool", "critical", ("is_own_account", "own_acct_flag", "own_account", "حساب خاص")),
    Field("transactions", "transaction_ref", "id", "useful", ("transaction_ref", "txn_id", "txn_ref", "reference", "ref", "رقم المرجع")),
    Field("transactions", "count", "number", "optional", ("count", "txn_count", "num_items", "items", "عدد العمليات")),
    Field("transactions", "available_at", "datetime", "useful", ("available_at", "load_date", "extract_date", "تاريخ التحميل")),
    Field("monthly_flows", "customer_id", "id", "critical", CUST),
    Field("monthly_flows", "month", "datetime", "critical", ("month", "period", "snapshot_month", "الشهر")),
    Field("monthly_flows", "flow", "code", "critical", ("flow", "flow_type", "category", "نوع التدفق")),
    Field("monthly_flows", "amount", "number", "critical", ("amount", "total", "المبلغ", "الإجمالي")),
    Field("monthly_flows", "count", "number", "optional", ("count", "txn_count", "العدد")),
    Field("balances", "customer_id", "id", "critical", CUST),
    Field("balances", "account_id", "id", "critical", ACCT),
    Field("balances", "date", "datetime", "critical", ("date", "balance_date", "as_of", "التاريخ")),
    Field("balances", "ledger_balance", "number", "critical", ("ledger_balance", "ledger_bal", "eod_balance", "balance", "الرصيد الدفتري", "الرصيد")),
    Field("balances", "available_balance", "number", "useful", ("available_balance", "avail_bal", "balance", "الرصيد المتاح", "الرصيد")),
    Field("payroll_files", "customer_id", "id", "critical", CUST),
    Field("payroll_files", "branch", "id", "useful", ("branch", "establishment", "الفرع", "المنشأة")),
    Field("payroll_files", "cycle", "datetime", "critical", ("cycle", "pay_period", "salary_month", "دورة الرواتب")),
    Field("payroll_files", "due_date", "datetime", "useful", ("due_date", "pay_date", "تاريخ الاستحقاق")),
    Field("payroll_files", "submitted_at", "datetime", "useful", ("submitted_at", "file_date", "upload_date", "تاريخ الرفع")),
    Field("payroll_files", "beneficiaries", "number", "critical", ("beneficiaries", "employees", "headcount", "عدد المستفيدين")),
    Field("payroll_files", "amount", "number", "useful", ("amount", "total_salaries", "إجمالي الرواتب")),
    Field("payroll_files", "rejected_items", "number", "optional", ("rejected_items", "rejected", "المرفوض")),
    Field("facility_events", "customer_id", "id", "critical", CUST),
    Field("facility_events", "event", "code", "critical", ("event", "event_type", "الحدث")),
    Field("facility_events", "date", "datetime", "critical", ("date", "event_date", "التاريخ")),
    Field("interactions", "customer_id", "id", "critical", CUST),
    Field("interactions", "occurred_at", "datetime", "critical", ("occurred_at", "interaction_date", "date", "تاريخ التفاعل")),
    Field("interactions", "available_at", "datetime", "useful", ("available_at", "recorded_at", "created_at", "تاريخ التسجيل")),
    Field("interactions", "event_type", "code", "critical", ("event_type", "interaction_type", "type", "نوع التفاعل")),
    Field("interactions", "channel", "code", "optional", ("channel", "القناة")),
    Field("interactions", "text", "text", "optional", ("text", "note", "notes", "الملاحظة", "النص")),
]
FIELDS: dict[str, Field] = {f.key: f for f in _F}
TABLES = sorted({f.table for f in _F})

# Header fragments of answers, outcomes and labels. Such a field gets the role `truth` and never becomes an input.
TRUTH_HINTS = ("label", "target", "churn", "attrition", "decline", "closure_reason", "close_reason", "closereason", "scenario",
               "outcome", "will_leave", "تسمية", "سبب الإغلاق", "سيناريو", "النتيجة", "مغادرة")

FAST = {"transactions", "balances", "payroll_files", "interactions", "facility_events"}     # event or daily grain


def horizons_supported(tables: set[str]) -> list[int]:
    """Horizons (days) a bank's data can support: 7 days needs event or daily data; monthly data support 30 days and up."""
    if tables & FAST:
        return [7, 30, 60, 90]
    if "monthly_flows" in tables:
        return [30, 60, 90]
    return []

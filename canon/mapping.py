"""Schema mapping: propose, confirm by a person, apply (Program Phase 6 prototype, decision D-4). Deterministic; no LLM.

propose()  scores each source column against the canonical catalogue (header names in English and Arabic, then type) and
           gives it a status:
             auto      unambiguous, not critical, not a code list: accepted unless a person overrides it
             confirm   a person must decide: ambiguous, critical, a code list, signed amounts, dates written as text
             truth     looks like a label or outcome: kept OUT of model inputs
             unmapped  no candidate
confirm()  combines the proposals with a person's answers into a versioned mapping. Unanswered `confirm` fields are NOT used.
apply()    renames and transforms, and stamps every row with the bank and the mapping version.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from canon.catalogue import FIELDS, TRUTH_HINTS

AMBIGUOUS_MARGIN, MIN_SCORE = 0.15, 0.5


def norm(s: str) -> str:
    s = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(s)).lower()
    return re.sub(r"[^0-9a-z؀-ۿ]+", "", s)


def kind_of(x: pd.Series) -> str:
    v = x.dropna()
    if v.empty:
        return "unknown"
    if pd.api.types.is_bool_dtype(v):
        return "bool"
    if pd.api.types.is_datetime64_any_dtype(v):
        return "datetime"
    if pd.api.types.is_numeric_dtype(v):
        return "number"
    if v.astype(str).str.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{4}").all():
        return "datetext"
    return "text"


COMPATIBLE = {"id": {"text", "number"}, "code": {"text", "number"}, "text": {"text"}, "number": {"number"}, "bool": {"bool", "number", "text"},
              "datetime": {"datetime", "datetext"}}


@dataclass
class Proposal:
    source_field: str
    canonical: str | None
    status: str
    score: float = 0.0
    candidates: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def _score(header: str, f) -> float:
    h = norm(header)
    names = [norm(n) for n in (f.name, *f.names)]
    if h in names:
        return 1.0
    if any(n and (n in h or h in n) and min(len(n), len(h)) >= 4 for n in names):
        return 0.6
    return 0.0


def propose(df: pd.DataFrame, bank: str, table: str | None = None) -> list[Proposal]:
    out = []
    for col in df.columns:
        h = norm(col)
        if any(norm(t) in h for t in TRUTH_HINTS):
            out.append(Proposal(col, None, "truth", reasons=["looks like a label or outcome: kept out of model inputs"]))
            continue
        k = kind_of(df[col])
        scored = sorted(((s, f) for f in FIELDS.values() if (table is None or f.table == table)
                         and (s := _score(col, f)) >= MIN_SCORE and (k == "unknown" or k in COMPATIBLE[f.kind])),
                        key=lambda x: -x[0])
        if not scored:
            out.append(Proposal(col, None, "unmapped", reasons=["no canonical field matches name and type"]))
            continue
        top_s, top = scored[0]
        close = [f.key for s, f in scored if top_s - s < AMBIGUOUS_MARGIN]
        reasons = []
        if len(close) > 1:
            reasons.append("ambiguous: " + ", ".join(close))
        if top.criticality == "critical":
            reasons.append("critical field: a person confirms")
        if top.kind == "code":
            reasons.append("code list: values must be translated by a person")
        if top.kind == "number" and k == "number" and (df[col].dropna() < 0).any():
            reasons.append("signed values: direction must be confirmed")
        if k == "datetext":
            reasons.append("dates written as text: day/month order must be confirmed")
        out.append(Proposal(col, top.key, "confirm" if reasons else "auto", top_s, close, reasons))
    return out


@dataclass
class Mapping:
    bank: str
    version: str
    fields: dict[str, tuple[str, object]]             # source -> (canonical key, transform)
    pending: list[str]
    excluded_truth: list[str]
    auto: list[str] = field(default_factory=list)     # accepted without a person: always listed for their sign-off


def confirm(props: list[Proposal], answers: dict[str, tuple[str, object]], bank: str, version: str) -> Mapping:
    """answers: a person's decisions, source -> (canonical key, transform). Transform: None, a code map (dict),
    'sign_to_direction' or 'dayfirst'. A person's answer overrides any proposal; truth fields can never be answered in."""
    fields, pending, truth, auto = {}, [], [], []
    for p in props:
        if p.status == "truth":
            truth.append(p.source_field)
        elif p.source_field in answers:
            fields[p.source_field] = answers[p.source_field]
        elif p.status == "auto":
            fields[p.source_field] = (p.canonical, None)
            auto.append(p.source_field)
        elif p.status == "confirm":
            pending.append(p.source_field)
    for src, (key, _) in fields.items():
        if key not in FIELDS:
            raise ValueError(f"{src}: unknown canonical field {key}")
    return Mapping(bank, version, fields, pending, truth, auto)


def apply(mp: Mapping, df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for src, (key, tr) in mp.fields.items():
        f = FIELDS[key]
        x = df[src]
        if isinstance(tr, dict):
            x = x.map(tr)                                   # values outside the confirmed code map become missing
        elif tr == "sign_to_direction":
            out["direction"] = (x >= 0).map({True: "in", False: "out"})
            x = x.abs()
        elif tr == "dayfirst":
            x = pd.to_datetime(x, format="%d/%m/%Y")
        if f.kind == "datetime":
            x = pd.to_datetime(x)
        out[f.name] = x
    out["_bank"], out["_mapping_version"] = mp.bank, mp.version
    return out


def dedupe(df: pd.DataFrame) -> tuple[pd.DataFrame, int | None]:
    """A row delivered twice carries the same bank reference: keep it once and report how many were removed.
    Without a reference nothing is removed (None): identical-looking rows can be genuine (same amount, same day)."""
    if "transaction_ref" not in df.columns:
        return df, None
    keep = ~df.transaction_ref.duplicated(keep="first")
    return df[keep], int((~keep).sum())


def attach_customer(tx: pd.DataFrame, accounts: pd.DataFrame) -> pd.DataFrame:
    """Banks that key transactions by account: the customer comes from the accounts table, never from a guess."""
    m = tx.merge(accounts[["account_id", "customer_id"]], on="account_id", how="left", validate="many_to_one")
    if m.customer_id.isna().any():
        raise ValueError("transactions on accounts with no known customer")
    return m

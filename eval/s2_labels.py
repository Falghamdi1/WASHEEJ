"""Program Stage 2: training-only label table (Amendment D1 / S2-0; protocol 02_Stage2_Protocol.md sections 1, 3 and A1).
SYNTHETIC DATA ONLY. Targets are built from the hidden truth's `onset_at` ONLY and kept in a table apart from the features.
Only code under eval/ calls this. Nothing here is a feature.

  E2  y_e2 = 1 for a decliner's assessment months with onset_at <= A <= onset_at + 60 days (current deterioration);
      0 for every eligible month of healthy and recovery customers. Decliner months before onset (the E1 population) and
      more than 60 days after onset are not E2 rows. Distress and payroll-split customers are not training rows.
  E1  y{h} = 1 if onset_at falls in (A, A + h days], h = 30, 60, 90; rows strictly before onset only (censored at onset),
      healthy and recovery customers as negatives (as eval/p7_dev.e1_rows).
"""
from __future__ import annotations

import json

import pandas as pd

from eval import p7_harness as H
from washeej import config

HORIZONS = (30, 60, 90)
E2_DAYS = 60


def truth(fr: str) -> pd.DataFrame:
    t = pd.read_parquet(config.SYNTH / fr / "hidden" / "v3_truth_hidden.parquet")[["customer_id", "role", "onset_at"]]
    return t.assign(onset_at=t.onset_at.where(t.role.isin(["decline", "distress"])))


def label_table(f: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """f: feature rows (customer_id, month, A, received). Returns customer_id, month, role, y_e2 (NaN = not an E2 row),
    e1_row (bool), y30, y60, y90 (NaN outside the E1 population)."""
    ti = t.set_index("customer_id")
    x = f[f.received][["customer_id", "month", "A"]].copy()
    x["role"] = x.customer_id.map(ti.role)
    onset = x.customer_id.map(ti.onset_at)
    dec = x.role.eq("decline")
    stress = x.role.isin(["healthy", "recovery"])
    after = dec & (onset <= x.A) & (x.A <= onset + pd.Timedelta(days=E2_DAYS))
    x["y_e2"] = pd.Series(float("nan"), index=x.index).mask(stress, 0.0).mask(after, 1.0)
    before = dec & (x.A < onset)
    x["e1_row"] = stress | before
    for h in HORIZONS:
        x[f"y{h}"] = pd.Series(float("nan"), index=x.index).mask(stress, 0.0).mask(
            before, ((onset > x.A) & (onset <= x.A + pd.Timedelta(days=h))).astype(float))
    return x.drop(columns="A")


def manifest(fr_names: list[str], code_commit: str) -> dict:
    """Written next to each label table (D1: manifest and as-of cutoff). The as-of cutoff of a row is its assessment date."""
    return dict(label=config.SYNTHETIC_LABEL, sources=fr_names, source_columns=["role", "onset_at"], never_features=sorted(H.HIDDEN_FIELDS),
                as_of="assessment date A of the row (a target is known only after A + horizon)", code_commit=code_commit,
                protocol="docs/program/02_Stage2_Protocol.md")

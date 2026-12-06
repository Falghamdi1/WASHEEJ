"""Program Stage 2 V2: memory-lean data access, identical in content to `eval.s2_dev.load_bank` for the central regime. SYNTHETIC DATA ONLY.

`s2_dev.load_bank` (hashed in the V1 freeze, so not edited) builds every regime of a bank (nine datasets) and rewrites the label tables.
V2's transfer work only scores the CENTRAL regime (stress customers are the same in every regime), so this loader reads only the three central datasets,
reads the label tables already written to stage2/labels instead of recomputing them, and never writes. The rows and columns are the same
(see tests/test_resource_guard.py); no number is converted or rounded.
"""
from __future__ import annotations

import pandas as pd

from eval import p7_dev as P7
from eval import s2_dev as S
from eval import s2_features as S2
from eval import s2_labels as L
from washeej import config

LABELS = config.RESULTS / "stage2" / "labels"


def load_central(bank: str, seeds=S.SEEDS) -> dict:
    D = {}
    for i in seeds:
        src, fr = P7.src(bank, "central", i), P7.fr(bank, "central", i)
        ft = S2.table(src, fr, bank)
        lab_path = LABELS / f"{fr}.parquet"
        lab = pd.read_parquet(lab_path) if lab_path.exists() else L.label_table(ft, L.truth(fr))
        ti = L.truth(fr).set_index("customer_id")
        df = ft[ft.received & (ft.mi >= S.MIN_HISTORY)].merge(lab.drop(columns="role"), on=["customer_id", "month"], how="left")
        df["role"] = df.customer_id.map(ti.role)
        df["onset"] = df.customer_id.map(ti.onset_at)
        df["customer_id"] = fr + ":" + df.customer_id
        df["dataset"] = fr
        D[("central", i)] = df.reset_index(drop=True)
        del ft, lab, df
    return D

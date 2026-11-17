"""Weekly customer x measure panel, computed in DuckDB SQL from validated transactions.

Weeks start on Sunday (Saudi working week). A measure is reported for a customer only from the week
of onboarding, and only if the customer has adopted at least one product that produces the measure
(no "decline" can be computed for a product the customer never used). Weeks with no activity for an
adopted product are explicit zeros, not missing rows.
"""
from __future__ import annotations

import duckdb
import pandas as pd

from washeej.taxonomy import FLOWS, MEASURES


def _measure_case() -> str:
    parts = []
    for m, flows in MEASURES.items():
        fl = ", ".join(f"'{f}'" for f in flows)
        parts.append(f"SELECT '{m}' AS measure, unnest([{fl}]) AS flow_type")
    return " UNION ALL ".join(parts)


def measure_products() -> dict[str, set[str]]:
    return {m: {FLOWS[f].product for f in fl} for m, fl in MEASURES.items()}


def weekly_panel(txns: pd.DataFrame, customers: pd.DataFrame, holdings: pd.DataFrame,
                 end: str | None = None) -> pd.DataFrame:
    con = duckdb.connect()
    con.register("t", txns)
    con.register("c", customers)
    con.register("h", holdings)
    mp = pd.DataFrame([(m, p) for m, ps in measure_products().items() for p in ps], columns=["measure", "product_code"])
    con.register("mp", mp)
    end_sql = f"DATE '{end}'" if end else "(SELECT max(value_date) FROM t)"
    sql = f"""
    WITH fm AS ({_measure_case()}),
    agg AS (
      SELECT t.customer_id, fm.measure,
             CAST(t.value_date AS DATE) - CAST(dayofweek(CAST(t.value_date AS DATE)) AS INTEGER) AS week_start,
             sum(t.amount_sar) AS value_sar, count(*) AS n_txn, sum(t.n_items) AS n_items,
             count(DISTINCT t.counterparty_id) AS n_counterparties
      FROM t JOIN fm ON t.flow_type = fm.flow_type
      GROUP BY ALL
    ),
    eligible AS (   -- customer x measure pairs where a producing product was adopted
      SELECT DISTINCT h.customer_id, mp.measure
      FROM h JOIN mp ON h.product_code = mp.product_code
      WHERE h.adopted_date IS NOT NULL
    ),
    weeks AS (
      SELECT CAST(w AS DATE) AS week_start FROM range(
        (SELECT min(CAST(value_date AS DATE)) - CAST(dayofweek(min(CAST(value_date AS DATE))) AS INTEGER) FROM t),
        {end_sql} + INTERVAL 1 DAY, INTERVAL 7 DAY) r(w)
    ),
    grid AS (
      SELECT e.customer_id, e.measure, w.week_start
      FROM eligible e JOIN c ON c.customer_id = e.customer_id
      JOIN weeks w ON w.week_start >= CAST(c.onboard_date AS DATE) - CAST(dayofweek(CAST(c.onboard_date AS DATE)) AS INTEGER)
    )
    SELECT g.customer_id, g.measure, g.week_start,
           coalesce(a.value_sar, 0) AS value_sar, coalesce(a.n_txn, 0) AS n_txn,
           coalesce(a.n_items, 0) AS n_items, coalesce(a.n_counterparties, 0) AS n_counterparties
    FROM grid g LEFT JOIN agg a USING (customer_id, measure, week_start)
    ORDER BY 1, 2, 3
    """
    out = con.execute(sql).df()
    out["week_start"] = pd.to_datetime(out["week_start"])
    return out

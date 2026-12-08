"""Load cleaned data into a DuckDB warehouse.

Tables and views created:
    sales_lines        one row per receipt line (the standard schema)
    orders             one row per order: totals, item count, customer
    daily_sales        one row per day, location and source
    data_quality_log   every cleaning rule and how many rows it touched

The AI agent (Week 3) will only be allowed to read these. It never
writes to the warehouse.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

try:
    import duckdb
except ImportError as e:  # pragma: no cover
    raise ImportError("DuckDB is not installed. Run: pip install -r requirements.txt") from e


VIEWS_SQL = """
CREATE OR REPLACE VIEW orders AS
SELECT
    source,
    order_id,
    MIN(order_ts)                              AS order_ts,
    CAST(MIN(order_ts) AS DATE)                AS order_date,
    ANY_VALUE(location)                        AS location,
    ANY_VALUE(channel)                         AS channel,
    ANY_VALUE(customer_id)                     AS customer_id,
    SUM(quantity)                              AS units,
    COUNT(*)                                   AS line_count,
    ROUND(SUM(line_revenue), 2)                AS order_revenue,
    BOOL_OR(is_return)                         AS is_return
FROM sales_lines
GROUP BY source, order_id;

CREATE OR REPLACE VIEW daily_sales AS
SELECT
    source,
    location,
    CAST(order_ts AS DATE)                                     AS sales_date,
    ROUND(SUM(CASE WHEN NOT is_return THEN line_revenue END), 2) AS gross_revenue,
    ROUND(SUM(line_revenue), 2)                                AS net_revenue,
    COUNT(DISTINCT CASE WHEN NOT is_return THEN order_id END)  AS orders,
    SUM(CASE WHEN NOT is_return THEN quantity END)             AS units
FROM sales_lines
GROUP BY source, location, CAST(order_ts AS DATE);
"""


def _plain_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas' nullable types to plain ones DuckDB reads everywhere."""
    out = df.copy()
    for col in out.columns:
        dtype = str(out[col].dtype)
        if dtype in ("string", "str") or dtype.startswith("string"):
            out[col] = out[col].astype(object).where(out[col].notna(), None)
        elif dtype == "Int64":
            out[col] = out[col].astype("float64") if out[col].isna().any() else out[col].astype("int64")
        elif dtype == "boolean":
            out[col] = out[col].fillna(False).astype(bool)
    return out


def connect(path: str | Path, read_only: bool = False):
    return duckdb.connect(str(path), read_only=read_only)


def build(path: str | Path, sales: pd.DataFrame, quality_log: pd.DataFrame) -> dict:
    """Replace the warehouse contents with the given data. Returns row counts."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sales = _plain_dtypes(sales)
    quality_log = _plain_dtypes(quality_log)
    con = connect(path)
    try:
        con.register("sales_df", sales)
        con.register("quality_df", quality_log)
        con.execute("CREATE OR REPLACE TABLE sales_lines AS SELECT * FROM sales_df")
        con.execute("CREATE OR REPLACE TABLE data_quality_log AS SELECT * FROM quality_df")
        con.execute(VIEWS_SQL)
        counts = {
            name: con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in ["sales_lines", "orders", "daily_sales", "data_quality_log"]
        }
    finally:
        con.close()
    return counts


def describe(path: str | Path) -> pd.DataFrame:
    """One summary row per source: date range, orders, revenue."""
    con = connect(path, read_only=True)
    try:
        return con.execute("""
            SELECT source,
                   MIN(order_ts)::DATE AS first_date,
                   MAX(order_ts)::DATE AS last_date,
                   COUNT(*) AS lines,
                   COUNT(DISTINCT order_id) AS orders,
                   ROUND(SUM(CASE WHEN NOT is_return THEN line_revenue END), 2) AS gross_revenue
            FROM sales_lines GROUP BY source ORDER BY source
        """).df()
    finally:
        con.close()

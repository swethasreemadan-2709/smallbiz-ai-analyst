"""The metrics layer: turn approved metric definitions into safe SQL.

Two ways to compute every metric:
  1. compile_query()  -> SQL for DuckDB (what the agent will use)
  2. pandas_metric()  -> the same number computed in pandas

Two independent methods are the basis of the "code checks" step: if SQL
and pandas disagree, the answer is not shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "metrics.yaml"
TIME_DIMENSIONS = {"day", "week", "month", "hour", "weekday"}


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    description: str
    sql: str | None
    format: str
    approved: bool


class MetricError(ValueError):
    """Raised when a request uses an unknown, unapproved or unsafe input."""


class MetricLayer:
    def __init__(self, path: str | Path = DEFAULT_PATH):
        with open(path) as f:
            cfg = yaml.safe_load(f)
        self.metrics = {
            name: Metric(name=name, label=m["label"], description=m["description"].strip(),
                         sql=m.get("sql"), format=m["format"], approved=bool(m["approved"]))
            for name, m in cfg["metrics"].items()
        }
        self.dimensions: dict[str, str] = cfg["dimensions"]

    def approved(self) -> list[Metric]:
        return [m for m in self.metrics.values() if m.approved and m.sql]

    def get(self, name: str) -> Metric:
        if name not in self.metrics:
            raise MetricError(f"Unknown metric '{name}'. Approved metrics: "
                              f"{[m.name for m in self.approved()]}")
        m = self.metrics[name]
        if not m.approved or not m.sql:
            raise MetricError(f"Metric '{name}' is not approved for use yet.")
        return m

    def compile_query(self, metrics: list[str], start: date, end: date,
                      group_by: list[str] | None = None,
                      filters: dict[str, str] | None = None) -> tuple[str, list]:
        """Build a parameterized DuckDB query. `end` is inclusive."""
        group_by = group_by or []
        filters = filters or {}
        if not metrics:
            raise MetricError("Ask for at least one metric.")
        if end < start:
            raise MetricError("The end date is before the start date.")

        selects, groups = [], []
        for dim in group_by:
            if dim not in self.dimensions:
                raise MetricError(f"Can't group by '{dim}'. Allowed: {list(self.dimensions)}")
            selects.append(f"{self.dimensions[dim]} AS {dim}")
            groups.append(self.dimensions[dim])
        for name in metrics:
            selects.append(f"{self.get(name).sql} AS {name}")

        where = ["order_ts >= ?", "order_ts < ?"]
        params: list = [start, end + timedelta(days=1)]
        for dim, value in filters.items():
            if dim not in self.dimensions or dim in TIME_DIMENSIONS:
                raise MetricError(f"Can't filter on '{dim}'. Use the date range for time.")
            where.append(f"{self.dimensions[dim]} = ?")
            params.append(value)

        sql = "SELECT " + ",\n       ".join(selects) + "\nFROM sales_lines\nWHERE " + " AND ".join(where)
        if groups:
            sql += "\nGROUP BY " + ", ".join(groups) + "\nORDER BY " + ", ".join(groups)
        return sql, params


# ---------------------------------------------------------------------------
# Second method: the same metrics in pandas, written separately on purpose.
# ---------------------------------------------------------------------------
def _filter(df: pd.DataFrame, start: date, end: date, filters: dict | None) -> pd.DataFrame:
    mask = (df["order_ts"] >= pd.Timestamp(start)) & (df["order_ts"] < pd.Timestamp(end) + pd.Timedelta(days=1))
    columns = {"location": "location", "product": "product_name", "category": "category",
               "channel": "channel", "source": "source"}
    for dim, value in (filters or {}).items():
        mask &= df[columns[dim]] == value
    return df[mask]


def pandas_metric(df: pd.DataFrame, name: str, start: date, end: date,
                  filters: dict | None = None) -> float:
    d = _filter(df, start, end, filters)
    sales = d[~d["is_return"].astype(bool)]
    refunds = d[d["is_return"].astype(bool)]
    gross = float(sales["line_revenue"].sum())
    n_orders = sales["order_id"].nunique()
    units = float(sales["quantity"].sum())
    if name == "gross_revenue":
        return gross
    if name == "refunds":
        return -float(refunds["line_revenue"].sum())
    if name == "net_revenue":
        return float(d["line_revenue"].sum())
    if name == "orders":
        return float(n_orders)
    if name == "units_sold":
        return units
    if name == "average_order_value":
        return gross / n_orders if n_orders else float("nan")
    if name == "items_per_order":
        return units / n_orders if n_orders else float("nan")
    if name == "unique_customers":
        return float(sales["customer_id"].dropna().nunique())
    if name == "loyalty_order_share":
        return sales.loc[sales["customer_id"].notna(), "order_id"].nunique() / n_orders if n_orders else float("nan")
    if name == "refund_rate":
        return -float(refunds["line_revenue"].sum()) / gross if gross else float("nan")
    raise MetricError(f"No pandas version of '{name}'.")

"""The key check: SQL in DuckDB and pandas must give the same numbers."""

from datetime import date

import pytest

duckdb = pytest.importorskip("duckdb")

from analyst import warehouse  # noqa: E402
from analyst.metrics import MetricLayer, pandas_metric  # noqa: E402

CASES = [
    (date(2025, 1, 1), date(2025, 12, 31), {}),
    (date(2025, 3, 1), date(2025, 3, 31), {"location": "Downtown"}),
    (date(2024, 12, 1), date(2024, 12, 31), {"category": "Bakery"}),
]


@pytest.fixture(scope="module")
def db(tmp_path_factory, clean_sales):
    path = tmp_path_factory.mktemp("wh") / "test.duckdb"
    import pandas as pd
    warehouse.build(path, clean_sales, pd.DataFrame({"rule": ["test"], "rows_affected": [0]}))
    return path


@pytest.mark.parametrize("start,end,filters", CASES)
def test_sql_matches_pandas(db, clean_sales, start, end, filters):
    layer = MetricLayer()
    names = [m.name for m in layer.approved()]
    sql, params = layer.compile_query(names, start, end, filters=filters)
    con = warehouse.connect(db, read_only=True)
    try:
        row = con.execute(sql, params).df().iloc[0]
    finally:
        con.close()
    for name in names:
        expected = pandas_metric(clean_sales, name, start, end, filters)
        assert float(row[name]) == pytest.approx(expected, rel=1e-9), name


def test_views_exist(db):
    con = warehouse.connect(db, read_only=True)
    try:
        orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        days = con.execute("SELECT COUNT(*) FROM daily_sales").fetchone()[0]
    finally:
        con.close()
    assert orders > 100_000
    assert days > 1_000

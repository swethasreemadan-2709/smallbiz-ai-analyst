from datetime import date

import pytest

from analyst.metrics import MetricError, MetricLayer, pandas_metric

Y25 = (date(2025, 1, 1), date(2025, 12, 31))


@pytest.fixture(scope="module")
def layer():
    return MetricLayer()


def test_only_approved_metrics_are_usable(layer):
    names = [m.name for m in layer.approved()]
    assert "gross_revenue" in names
    assert "repeat_customer_rate" not in names     # waiting for analyst sign-off
    with pytest.raises(MetricError, match="not approved"):
        layer.compile_query(["repeat_customer_rate"], *Y25)


def test_unknown_metric_and_dimension_are_refused(layer):
    with pytest.raises(MetricError, match="Unknown metric"):
        layer.compile_query(["profit"], *Y25)
    with pytest.raises(MetricError, match="Can't group by"):
        layer.compile_query(["orders"], *Y25, group_by=["employee"])
    with pytest.raises(MetricError, match="end date"):
        layer.compile_query(["orders"], date(2025, 2, 1), date(2025, 1, 1))


def test_filter_values_are_parameters_not_sql(layer):
    sneaky = "Downtown'; DROP TABLE sales_lines; --"
    sql, params = layer.compile_query(["orders"], *Y25, filters={"location": sneaky})
    assert sneaky not in sql
    assert sneaky in params


def test_query_shape(layer):
    sql, params = layer.compile_query(["gross_revenue", "orders"], *Y25,
                                      group_by=["month"], filters={"location": "Riverside"})
    assert "AS gross_revenue" in sql and "AS orders" in sql
    assert "GROUP BY" in sql and "date_trunc('month'" in sql
    assert params == [date(2025, 1, 1), date(2026, 1, 1), "Riverside"]   # end is inclusive


def test_pandas_metrics_are_consistent(clean_sales):
    gross = pandas_metric(clean_sales, "gross_revenue", *Y25)
    orders = pandas_metric(clean_sales, "orders", *Y25)
    aov = pandas_metric(clean_sales, "average_order_value", *Y25)
    assert aov == pytest.approx(gross / orders)
    net = pandas_metric(clean_sales, "net_revenue", *Y25)
    refunds = pandas_metric(clean_sales, "refunds", *Y25)
    assert net == pytest.approx(gross - refunds)

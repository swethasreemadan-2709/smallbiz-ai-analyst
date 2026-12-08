import pandas as pd

from analyst.clean import clean_online_retail, clean_pos_export
from analyst.schema import column_names


def test_pos_output_has_standard_schema(clean_sales):
    assert list(clean_sales.columns) == column_names()


def test_pos_removes_duplicates_and_zero_prices(raw_pos):
    df, report = clean_pos_export(raw_pos)
    steps = {s["rule"]: s["rows_affected"] for s in report.steps}
    assert steps["Exact duplicate rows"] > 0
    assert not df.duplicated().any()
    assert (df["unit_price"] > 0).all()
    assert report.rows_out == len(df)


def test_pos_refunds_are_negative_and_flagged(clean_sales):
    refunds = clean_sales[clean_sales["is_return"]]
    assert len(refunds) > 0
    assert (refunds["line_revenue"] < 0).all()


def test_online_retail_rules():
    raw = pd.DataFrame({
        "Invoice": ["489434", "489434", "C489449", "489435", "489436", "489436", "489436"],
        "StockCode": ["85048", "POST", "22087", "79323P", "M", "21523", "21523"],
        "Description": ["Lamp", "Postage", "Mug", None, "Manual", "Mat", "Mat"],
        "Quantity": [12, 1, -12, 6, 1, 10, 10],
        "InvoiceDate": ["2009-12-01 07:45"] * 7,
        "Price": [6.95, 18.0, 2.95, 0.0, 1.0, 5.95, 5.95],
        "Customer ID": [13085.0, 13085.0, 16321.0, None, None, None, None],
        "Country": ["United Kingdom"] * 7,
    })
    df, report = clean_online_retail(raw)
    steps = {s["rule"]: s["rows_affected"] for s in report.steps}
    assert steps["Exact duplicate rows"] == 1
    assert steps["Non-product codes (postage, fees, adjustments, tests)"] == 2
    assert steps["Zero or negative price"] == 1
    assert list(df["order_id"]) == ["489434", "C489449", "489436"]
    assert list(df["is_return"]) == [False, True, False]
    assert df.loc[0, "customer_id"] == "13085"   # float id converted to text
    assert df.loc[1, "line_revenue"] == -35.4

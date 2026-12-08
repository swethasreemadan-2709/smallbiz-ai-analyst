"""The standard table every data source is cleaned into.

Every source (Online Retail II, the synthetic cafe, later Shopify or Square)
is converted to this one shape, so the rest of the app never needs to know
where the data came from.

One row = one line on a receipt (one product in one order).
"""

SALES_COLUMNS = {
    # column name      : (pandas dtype, description)
    "source":          ("string",         "Which dataset the row came from"),
    "order_id":        ("string",         "Receipt or invoice number"),
    "order_ts":        ("datetime64[ns]", "Date and time of the order"),
    "location":        ("string",         "Store, branch or country"),
    "channel":         ("string",         "in_store or online"),
    "customer_id":     ("string",         "Loyalty or account id; empty if unknown"),
    "product_id":      ("string",         "SKU or stock code"),
    "product_name":    ("string",         "Product name as sold"),
    "category":        ("string",         "Product category; 'Uncategorized' if unknown"),
    "quantity":        ("Int64",          "Units; negative for returns"),
    "unit_price":      ("float64",        "Price per unit"),
    "line_revenue":    ("float64",        "quantity * unit_price; negative for returns"),
    "is_return":       ("boolean",        "True for refunds, returns and cancellations"),
}


def column_names() -> list[str]:
    return list(SALES_COLUMNS.keys())


def enforce_schema(df):
    """Keep only the standard columns, in order, with the right types."""
    missing = [c for c in SALES_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    out = df[column_names()].copy()
    for col, (dtype, _) in SALES_COLUMNS.items():
        out[col] = out[col].astype(dtype)
    return out

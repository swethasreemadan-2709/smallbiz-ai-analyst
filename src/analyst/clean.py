"""Clean raw exports into the standard sales table (see schema.py).

Cleaning is rule-based code, not AI: every rule is written down, counted
and reported, so a person can review exactly what was changed. That report
is one of the human checkpoints in the project.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .schema import enforce_schema


@dataclass
class CleaningReport:
    source: str
    rows_in: int = 0
    rows_out: int = 0
    steps: list[dict] = field(default_factory=list)

    def log(self, rule: str, rows: int, action: str) -> None:
        self.steps.append({"source": self.source, "rule": rule,
                           "rows_affected": int(rows), "action": action})

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.steps)

    def summary(self) -> str:
        lines = [f"[{self.source}] {self.rows_in:,} rows in -> {self.rows_out:,} rows out"]
        for s in self.steps:
            lines.append(f"  - {s['rule']}: {s['rows_affected']:,} rows ({s['action']})")
        return "\n".join(lines)


def _drop_duplicates(df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
    dupes = df.duplicated(keep="first")
    report.log("Exact duplicate rows", dupes.sum(), "removed")
    return df[~dupes]


# --------------------------------------------------------------------------
# Point-of-sale export (Square-style columns): used by the synthetic cafe
# --------------------------------------------------------------------------
POS_COLUMNS = ["Receipt", "Date", "Time", "Store", "Item", "SKU",
               "Category", "Qty", "Price", "Customer"]


def clean_pos_export(raw: pd.DataFrame, source: str = "celestial_coffee") -> tuple[pd.DataFrame, CleaningReport]:
    report = CleaningReport(source=source, rows_in=len(raw))
    missing = [c for c in POS_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"POS export is missing columns: {missing}")

    df = _drop_duplicates(raw.copy(), report)

    ts = pd.to_datetime(df["Date"].astype(str) + " " + df["Time"].astype(str),
                        format="%m/%d/%Y %H:%M", errors="coerce")
    bad_ts = ts.isna()
    report.log("Unreadable date or time", bad_ts.sum(), "removed")
    df, ts = df[~bad_ts], ts[~bad_ts]

    qty = pd.to_numeric(df["Qty"], errors="coerce")
    price = pd.to_numeric(df["Price"], errors="coerce")
    bad_num = qty.isna() | price.isna()
    report.log("Unreadable quantity or price", bad_num.sum(), "removed")
    keep = ~bad_num
    df, ts, qty, price = df[keep], ts[keep], qty[keep], price[keep]

    zero_price = price == 0
    report.log("Zero-price lines (staff drinks, comps)", zero_price.sum(),
               "removed from sales; not revenue")
    keep = ~zero_price
    df, ts, qty, price = df[keep], ts[keep], qty[keep], price[keep]

    is_return = (qty < 0) | df["Receipt"].astype(str).str.startswith("RF-")
    report.log("Refund lines", is_return.sum(), "kept, marked is_return")

    customer = df["Customer"].fillna("").astype(str).str.strip()
    report.log("Orders without a loyalty id", (customer == "").sum(), "kept, customer_id empty")

    out = pd.DataFrame({
        "source": source,
        "order_id": df["Receipt"].astype(str),
        "order_ts": ts,
        "location": df["Store"].astype(str),
        "channel": "in_store",
        "customer_id": customer.replace("", pd.NA),
        "product_id": df["SKU"].astype(str),
        "product_name": df["Item"].astype(str).str.strip(),
        "category": df["Category"].fillna("Uncategorized").astype(str),
        "quantity": qty.astype(int),
        "unit_price": price.astype(float),
        "line_revenue": (qty * price).round(2),
        "is_return": is_return,
    })
    out = enforce_schema(out).reset_index(drop=True)
    report.rows_out = len(out)
    return out, report


# --------------------------------------------------------------------------
# UCI Online Retail II (UK online gift retailer, 2009-2011)
# Columns: Invoice, StockCode, Description, Quantity, InvoiceDate, Price,
#          Customer ID, Country
# --------------------------------------------------------------------------
ONLINE_RETAIL_COLUMNS = ["Invoice", "StockCode", "Description", "Quantity",
                         "InvoiceDate", "Price", "Customer ID", "Country"]

# Real products have codes starting with 5 digits (e.g. 85123A). Others are
# postage, fees, manual adjustments and tests, which are not product sales.
PRODUCT_CODE = re.compile(r"^\d{5}")


def clean_online_retail(raw: pd.DataFrame, source: str = "online_retail_ii") -> tuple[pd.DataFrame, CleaningReport]:
    report = CleaningReport(source=source, rows_in=len(raw))
    missing = [c for c in ONLINE_RETAIL_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Online Retail II data is missing columns: {missing}")

    df = _drop_duplicates(raw.copy(), report)

    code = df["StockCode"].astype(str).str.strip()
    non_product = ~code.str.match(PRODUCT_CODE)
    report.log("Non-product codes (postage, fees, adjustments, tests)",
               non_product.sum(), "removed")
    df = df[~non_product]

    ts = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    qty = pd.to_numeric(df["Quantity"], errors="coerce")
    price = pd.to_numeric(df["Price"], errors="coerce")
    bad = ts.isna() | qty.isna() | price.isna()
    report.log("Unreadable date, quantity or price", bad.sum(), "removed")
    df, ts, qty, price = df[~bad], ts[~bad], qty[~bad], price[~bad]

    zero_price = price <= 0
    report.log("Zero or negative price", zero_price.sum(), "removed; no sale value")
    keep = ~zero_price
    df, ts, qty, price = df[keep], ts[keep], qty[keep], price[keep]

    invoice = df["Invoice"].astype(str).str.strip()
    is_return = invoice.str.startswith("C") | (qty < 0)
    report.log("Cancellations and returns", is_return.sum(), "kept, marked is_return")

    # Customer IDs arrive as floats like 13085.0 when read from Excel.
    cust = pd.to_numeric(df["Customer ID"], errors="coerce")
    report.log("Rows without a customer id", cust.isna().sum(), "kept, customer_id empty")
    customer = cust.map(lambda x: pd.NA if pd.isna(x) else str(int(x)))

    desc = df["Description"].fillna("Unknown product").astype(str).str.strip()

    out = pd.DataFrame({
        "source": source,
        "order_id": invoice,
        "order_ts": ts,
        "location": df["Country"].astype(str),
        "channel": "online",
        "customer_id": customer,
        "product_id": code[df.index],
        "product_name": desc,
        "category": "Uncategorized",   # the dataset has no categories
        "quantity": qty.astype(int),
        "unit_price": price.astype(float),
        "line_revenue": (qty * price).round(2),
        "is_return": is_return,
    })
    out = enforce_schema(out).reset_index(drop=True)
    report.rows_out = len(out)
    return out, report


def read_online_retail_excel(path: str) -> pd.DataFrame:
    """The UCI file has two sheets (2009-2010 and 2010-2011); read both."""
    sheets = pd.read_excel(path, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    return pd.concat(sheets.values(), ignore_index=True)

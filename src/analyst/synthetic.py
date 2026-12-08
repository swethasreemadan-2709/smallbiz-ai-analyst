"""Synthetic sales data for a fictional two-location cafe, with planted events.

Why synthetic data? For evaluation you need to KNOW the right answer.
Here you control the truth: a price increase, a stockout, a renovation
closure and so on are planted on known dates, and the list of events is
saved as ground truth. Later you test whether the agent and the weekly
report find them.

The output looks like a point-of-sale export (Square-style column names),
including realistic messiness: exact duplicate rows, $0 staff drinks and
refunds. The cleaning step has to handle these.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

BUSINESS_NAME = "Celestial Coffee Bar (fictional)"
START = date(2024, 7, 1)
END = date(2025, 12, 31)

LOCATIONS = {
    # name: (average orders per weekday, weekend multiplier)
    "Downtown": (150, 0.85),   # office crowd: quieter weekends
    "Riverside": (100, 1.35),  # neighborhood spot: busier weekends
}


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    category: str
    price: float
    weight: float   # how popular it is, relative to the others
    season: str     # "hot", "iced" or "neutral"


PRODUCTS = [
    Product("CF-001", "Drip Coffee", "Coffee", 3.25, 14, "hot"),
    Product("CF-002", "Latte", "Coffee", 4.75, 16, "neutral"),
    Product("CF-003", "Cappuccino", "Coffee", 4.50, 8, "hot"),
    Product("CF-004", "Americano", "Coffee", 3.75, 7, "neutral"),
    Product("CF-005", "Iced Coffee", "Coffee", 4.25, 9, "iced"),
    Product("CF-006", "Cold Brew", "Coffee", 4.95, 8, "iced"),
    Product("CF-007", "Mocha", "Coffee", 5.25, 5, "hot"),
    Product("CF-008", "Pumpkin Spice Latte", "Coffee", 5.95, 0, "hot"),  # seasonal launch
    Product("TE-001", "Chai Latte", "Tea", 4.95, 7, "neutral"),
    Product("TE-002", "Green Tea", "Tea", 3.25, 3, "hot"),
    Product("TE-003", "Iced Tea", "Tea", 3.50, 4, "iced"),
    Product("BK-001", "Butter Croissant", "Bakery", 3.75, 9, "neutral"),
    Product("BK-002", "Blueberry Muffin", "Bakery", 3.50, 7, "neutral"),
    Product("BK-003", "Chocolate Chip Cookie", "Bakery", 2.75, 6, "neutral"),
    Product("BK-004", "Banana Bread", "Bakery", 3.95, 4, "neutral"),
    Product("FD-001", "Breakfast Sandwich", "Food", 7.50, 6, "neutral"),
    Product("FD-002", "Avocado Toast", "Food", 9.25, 4, "neutral"),
    Product("FD-003", "Turkey Panini", "Food", 10.50, 4, "neutral"),
    Product("MR-001", "Reusable Cup", "Merchandise", 15.00, 0.6, "neutral"),
    Product("MR-002", "Coffee Beans 12oz", "Merchandise", 16.50, 0.8, "neutral"),
]

# The planted events: this is the ground truth for evaluation.
EVENTS = [
    {
        "id": "latte_price_increase",
        "type": "price_change",
        "start": "2025-03-01", "end": None,
        "location": "all", "product": "Latte",
        "description": "Latte price rises from $4.75 to $5.30 (+11.6%); latte units fall about 12%.",
    },
    {
        "id": "festival_spike",
        "type": "spike",
        "start": "2025-05-17", "end": "2025-05-17",
        "location": "Downtown", "product": None,
        "description": "Street festival: Downtown orders are about 2.5 times a normal Saturday.",
    },
    {
        "id": "muffin_stockout",
        "type": "stockout",
        "start": "2025-06-10", "end": "2025-06-16",
        "location": "Downtown", "product": "Blueberry Muffin",
        "description": "Supplier problem: no Blueberry Muffin sales at Downtown for 7 days.",
    },
    {
        "id": "riverside_renovation",
        "type": "closure",
        "start": "2025-08-04", "end": "2025-08-10",
        "location": "Riverside", "product": None,
        "description": "Riverside closed for renovation: zero sales for 7 days.",
    },
    {
        "id": "psl_launch",
        "type": "launch",
        "start": "2025-09-01", "end": "2025-11-30",
        "location": "all", "product": "Pumpkin Spice Latte",
        "description": "Seasonal Pumpkin Spice Latte sold Sep 1 to Nov 30, 2025 only.",
    },
    {
        "id": "chai_decline",
        "type": "trend",
        "start": "2025-01-01", "end": "2025-12-31",
        "location": "all", "product": "Chai Latte",
        "description": ("Chai Latte demand weight falls steadily through 2025 (40% lower by "
                        "year end); January to December units drop by roughly a quarter."),
    },
    {
        "id": "christmas_closure",
        "type": "closure",
        "start": "2024-12-25", "end": "2024-12-25",
        "location": "all", "product": None,
        "description": "Both locations closed on Christmas Day 2024 (and 2025).",
    },
]

LATTE_NEW_PRICE = 5.30


def _in_range(d: pd.Timestamp, start: str, end: str | None) -> bool:
    return d >= pd.Timestamp(start) and (end is None or d <= pd.Timestamp(end))


def _season_factor(month: int, season: str) -> float:
    winter = {12: 1.3, 1: 1.35, 2: 1.25, 3: 1.1, 11: 1.2, 10: 1.05}
    summer = {6: 1.3, 7: 1.45, 8: 1.4, 5: 1.15, 9: 1.1}
    if season == "hot":
        return winter.get(month, 1.0) / summer.get(month, 1.0) ** 0.5
    if season == "iced":
        return summer.get(month, 1.0) / winter.get(month, 1.0) ** 0.8
    return 1.0


def _orders_for_day(d: pd.Timestamp, location: str, rng: np.random.Generator) -> int:
    base, weekend_mult = LOCATIONS[location]
    if d.month == 12 and d.day == 25:
        return 0
    if location == "Riverside" and _in_range(d, "2025-08-04", "2025-08-10"):
        return 0
    expected = base * (weekend_mult if d.day_of_week >= 5 else 1.0)
    months_since_start = (d.year - START.year) * 12 + d.month - START.month
    expected *= 1 + 0.006 * months_since_start          # slow, steady growth
    if location == "Downtown" and d == pd.Timestamp("2025-05-17"):
        expected *= 2.5
    if d.month == 12 and 18 <= d.day <= 23:
        expected *= 1.15                                  # holiday shopping bump
    return int(rng.poisson(expected))


def _product_weights(d: pd.Timestamp, location: str) -> np.ndarray:
    w = []
    for p in PRODUCTS:
        weight = p.weight * _season_factor(d.month, p.season)
        if p.name == "Latte" and d >= pd.Timestamp("2025-03-01"):
            weight *= 0.88
        if p.name == "Pumpkin Spice Latte" and _in_range(d, "2025-09-01", "2025-11-30"):
            weight = 9.0
        if p.name == "Chai Latte" and d.year == 2025:
            weight *= 1 - 0.4 * (d.day_of_year / 365)
        if (p.name == "Blueberry Muffin" and location == "Downtown"
                and _in_range(d, "2025-06-10", "2025-06-16")):
            weight = 0.0
        w.append(weight)
    w = np.array(w, dtype=float)
    return w / w.sum()


def _price(p: Product, d: pd.Timestamp) -> float:
    if p.name == "Latte" and d >= pd.Timestamp("2025-03-01"):
        return LATTE_NEW_PRICE
    return p.price


def generate(seed: int = 42) -> pd.DataFrame:
    """Return a messy point-of-sale export as a DataFrame."""
    rng = np.random.default_rng(seed)
    hours = np.arange(6, 19)  # open 6am to 7pm
    hour_w = np.array([3, 9, 12, 9, 5, 5, 8, 7, 4, 5, 4, 3, 2], dtype=float)
    hour_w /= hour_w.sum()

    # Loyalty customers: a few regulars visit often, most visit rarely.
    n_customers = 4000
    cust_w = 1 / np.arange(1, n_customers + 1) ** 0.9
    cust_w /= cust_w.sum()

    frames = []
    receipt_no = 100000
    for d in pd.date_range(START, END, freq="D"):
        for loc in LOCATIONS:
            n_orders = _orders_for_day(d, loc, rng)
            if n_orders == 0:
                continue
            items_per_order = rng.choice([1, 2, 3], size=n_orders, p=[0.6, 0.3, 0.1])
            n_lines = int(items_per_order.sum())
            order_idx = np.repeat(np.arange(n_orders), items_per_order)

            prod_idx = rng.choice(len(PRODUCTS), size=n_lines, p=_product_weights(d, loc))
            qty = np.where(rng.random(n_lines) < 0.08, 2, 1)

            order_hours = rng.choice(hours, size=n_orders, p=hour_w)
            order_minutes = rng.integers(0, 60, size=n_orders)
            has_loyalty = rng.random(n_orders) < 0.45
            cust = rng.choice(n_customers, size=n_orders, p=cust_w)
            loc_prefix = "D" if loc == "Downtown" else "R"

            receipts = np.array([f"{loc_prefix}{receipt_no + i}" for i in range(n_orders)])
            receipt_no += n_orders
            times = [f"{h:02d}:{m:02d}" for h, m in zip(order_hours, order_minutes)]
            customers = np.where(has_loyalty, [f"LOY{c:05d}" for c in cust], "")

            frames.append(pd.DataFrame({
                "Receipt": receipts[order_idx],
                "Date": d.strftime("%m/%d/%Y"),
                "Time": np.array(times)[order_idx],
                "Store": loc,
                "Item": [PRODUCTS[i].name for i in prod_idx],
                "SKU": [PRODUCTS[i].sku for i in prod_idx],
                "Category": [PRODUCTS[i].category for i in prod_idx],
                "Qty": qty,
                "Price": [_price(PRODUCTS[i], d) for i in prod_idx],
                "Customer": customers[order_idx],
            }))

    df = pd.concat(frames, ignore_index=True)
    # A register shows the same item twice on one receipt as one line with a
    # higher quantity, so merge those before adding the planted problems.
    keys = [c for c in df.columns if c != "Qty"]
    df = df.groupby(keys, sort=False, as_index=False)["Qty"].sum()[df.columns]
    return _add_messiness(df, rng)


def _add_messiness(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Add the problems real exports have, so cleaning has something to do."""
    n = len(df)
    # 1. Staff drinks rung up at $0 (about 0.3% of lines).
    comp = rng.random(n) < 0.003
    df.loc[comp, "Price"] = 0.0

    # 2. Refunds: copies of real lines with negative quantity (about 0.15%).
    refunds = df.sample(frac=0.0015, random_state=int(rng.integers(1_000_000))).copy()
    refunds["Receipt"] = "RF-" + refunds["Receipt"]
    refunds["Qty"] = -refunds["Qty"]

    # 3. Exact duplicate rows from a double export (about 0.3%).
    dupes = df.sample(frac=0.003, random_state=int(rng.integers(1_000_000)))

    out = pd.concat([df, refunds, dupes], ignore_index=True)
    out["_sort"] = pd.to_datetime(out["Date"] + " " + out["Time"], format="%m/%d/%Y %H:%M")
    out = out.sort_values(["_sort", "Receipt"], kind="stable").drop(columns="_sort")
    return out.reset_index(drop=True)


def save(out_csv: str, events_json: str, seed: int = 42) -> pd.DataFrame:
    df = generate(seed)
    df.to_csv(out_csv, index=False)
    with open(events_json, "w") as f:
        json.dump({"business": BUSINESS_NAME, "seed": seed, "events": EVENTS}, f, indent=2)
    return df

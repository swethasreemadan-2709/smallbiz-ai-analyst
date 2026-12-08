"""Compute the correct answer to every evaluation question, in pandas.

The answer key is computed independently of the SQL the agent will use,
straight from the cleaned data. Review eval/answer_key.json by hand before
trusting it.

Usage (from the project folder):
    python scripts/generate_synthetic.py      # if you haven't yet
    python scripts/build_answer_key.py
"""

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyst.clean import clean_pos_export  # noqa: E402
from analyst.metrics import pandas_metric  # noqa: E402

Y25 = (date(2025, 1, 1), date(2025, 12, 31))


def load() -> pd.DataFrame:
    raw = pd.read_csv(ROOT / "data" / "raw" / "celestial_coffee_pos_export.csv",
                      dtype=str, keep_default_na=False)
    df, _ = clean_pos_export(raw)
    df["is_return"] = df["is_return"].astype(bool)
    df["quantity"] = df["quantity"].astype(int)
    return df


def sales_in(df, start, end, location=None):
    d = df[(~df.is_return) & (df.order_ts >= pd.Timestamp(start))
           & (df.order_ts < pd.Timestamp(end) + pd.Timedelta(days=1))]
    return d if location is None else d[d.location == location]


def fmt_day(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def answers(df: pd.DataFrame) -> dict:
    a = {}
    a["q01"] = round(pandas_metric(df, "gross_revenue", *Y25), 2)
    a["q02"] = round(pandas_metric(df, "gross_revenue", date(2025, 1, 1), date(2025, 3, 31),
                                   {"location": "Downtown"}), 2)
    a["q03"] = int(pandas_metric(df, "orders", date(2025, 7, 1), date(2025, 7, 31)))
    a["q04"] = round(pandas_metric(df, "average_order_value", *Y25, {"location": "Riverside"}), 2)
    a["q14"] = round(pandas_metric(df, "refund_rate", *Y25), 5)
    a["q15"] = round(pandas_metric(df, "loyalty_order_share", *Y25), 4)
    a["q16"] = int(pandas_metric(df, "unique_customers", date(2025, 12, 1), date(2025, 12, 31),
                                 {"location": "Riverside"}))
    a["q22"] = round(pandas_metric(df, "items_per_order", *Y25), 3)

    s25 = sales_in(df, *Y25)
    a["q05"] = s25.groupby("product_name")["line_revenue"].sum().nlargest(3).index.tolist()

    wk = s25[s25.order_ts.dt.day_of_week >= 5].groupby("location")["line_revenue"].sum()
    a["q06"] = f"{wk.idxmax()} (${wk.max():,.2f} vs ${wk.min():,.2f})"

    down = s25[s25.location == "Downtown"]
    a["q07"] = int(down.groupby(down.order_ts.dt.hour)["order_id"].nunique().idxmax())

    cat = s25.groupby("category")["line_revenue"].sum()
    a["q20"] = f"{cat.idxmax()} ({cat.max() / cat.sum():.1%} of gross revenue)"

    nov = pandas_metric(df, "gross_revenue", date(2025, 11, 1), date(2025, 11, 30))
    dec = pandas_metric(df, "gross_revenue", date(2025, 12, 1), date(2025, 12, 31))
    a["q21"] = round((dec - nov) / nov, 4)

    latte = df[(~df.is_return) & (df.product_name == "Latte")].sort_values("order_ts")
    price_now = latte["unit_price"].iloc[-1]
    changed = latte[latte["unit_price"] != latte["unit_price"].shift()]["order_ts"].iloc[-1]
    a["q08"] = f"${price_now:.2f}, changed on {fmt_day(changed)}"

    river_days = set(sales_in(df, *Y25, "Riverside").order_ts.dt.normalize())
    all_days = pd.date_range(*Y25, freq="D")
    missing = [d for d in all_days if d not in river_days and not (d.month == 12 and d.day == 25)]
    a["q09"] = f"{fmt_day(missing[0])} to {fmt_day(missing[-1])} ({len(missing)} days)"

    june = pd.date_range("2025-06-01", "2025-06-30", freq="D")
    jd = sales_in(df, "2025-06-01", "2025-06-30", "Downtown")
    found = []
    for product in sorted(jd.product_name.unique()):
        days = set(jd[jd.product_name == product].order_ts.dt.normalize())
        if len(days) < 20:          # slow sellers go days without a sale; skip them
            continue
        run, best = [], []
        for d in june:              # longest run of consecutive days with no sales
            run = run + [d] if d not in days else []
            best = run if len(run) > len(best) else best
        if len(best) >= 7:
            found.append(f"{product}, {fmt_day(best[0])} to {fmt_day(best[-1])}")
    a["q10"] = "; ".join(found) if found else None

    a["q11"] = fmt_day(down.groupby(down.order_ts.dt.normalize())["order_id"].nunique().idxmax())

    jan = sales_in(df, "2025-01-01", "2025-01-31").groupby("product_name")["quantity"].sum()
    decu = sales_in(df, "2025-12-01", "2025-12-31").groupby("product_name")["quantity"].sum()
    both = jan.index.intersection(decu.index)
    change = (decu[both] - jan[both]) / jan[both]
    a["q12"] = f"{change.idxmin()} ({change.min():.1%})"

    psl = s25[s25.product_name == "Pumpkin Spice Latte"]
    a["q13"] = (f"{fmt_day(psl.order_ts.min())} to {fmt_day(psl.order_ts.max())}, "
                f"${psl.line_revenue.sum():,.2f}")
    return a


def main() -> None:
    with open(ROOT / "eval" / "questions.yaml") as f:
        questions = yaml.safe_load(f)["questions"]
    computed = answers(load())

    key = []
    for q in questions:
        entry = {"id": q["id"], "question": q["question"], "type": q["type"]}
        if q["type"] == "refuse":
            entry["expected"] = q["expected"]
        else:
            if q["id"] not in computed:
                sys.exit(f"No answer function for {q['id']}: add one to answers().")
            entry["expected"] = computed[q["id"]]
            if "tolerance" in q:
                entry["tolerance"] = q["tolerance"]
        key.append(entry)

    out = ROOT / "eval" / "answer_key.json"
    with open(out, "w") as f:
        json.dump(key, f, indent=2, default=str)
    for e in key:
        print(f"{e['id']}: {e['expected']}")
    print(f"\nSaved {len(key)} answers to {out.relative_to(ROOT)}. Review them by hand.")


if __name__ == "__main__":
    main()

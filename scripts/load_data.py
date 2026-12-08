"""Clean the raw files and build the DuckDB warehouse.

Usage (from the project folder):
    python scripts/load_data.py                 # every dataset found in data/raw
    python scripts/load_data.py --only synthetic

Raw files it looks for in data/raw/:
    celestial_coffee_pos_export.csv   made by scripts/generate_synthetic.py
    online_retail_II.xlsx         downloaded from the UCI repository (optional)

After it runs, read data/processed/cleaning_report.csv: that is your
human review step for the data.
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyst import clean, warehouse  # noqa: E402

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["synthetic", "online_retail"])
    args = parser.parse_args()

    frames, reports = [], []

    pos_file = RAW / "celestial_coffee_pos_export.csv"
    if args.only in (None, "synthetic"):
        if pos_file.exists():
            raw = pd.read_csv(pos_file, dtype=str, keep_default_na=False)
            df, rep = clean.clean_pos_export(raw)
            frames.append(df), reports.append(rep)
            print(rep.summary())
        else:
            print(f"Skipping synthetic data: {pos_file.name} not found. "
                  "Run scripts/generate_synthetic.py first.")

    retail_file = RAW / "online_retail_II.xlsx"
    if args.only in (None, "online_retail"):
        if retail_file.exists():
            print("Reading Online Retail II (about a minute for the Excel file)...")
            raw = clean.read_online_retail_excel(str(retail_file))
            df, rep = clean.clean_online_retail(raw)
            frames.append(df), reports.append(rep)
            print(rep.summary())
        else:
            print(f"Skipping Online Retail II: {retail_file.name} not found in data/raw.")

    if not frames:
        sys.exit("No data loaded. See the README for how to get the raw files.")

    sales = pd.concat(frames, ignore_index=True)
    quality = pd.concat([r.to_frame() for r in reports], ignore_index=True)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    quality.to_csv(PROCESSED / "cleaning_report.csv", index=False)

    db_path = ROOT / os.getenv("WAREHOUSE_PATH", "warehouse/analyst.duckdb")
    counts = warehouse.build(db_path, sales, quality)
    print(f"\nWarehouse built at {db_path.relative_to(ROOT)}: {counts}")
    print(warehouse.describe(db_path).to_string(index=False))
    print("\nNext: review data/processed/cleaning_report.csv")


if __name__ == "__main__":
    main()

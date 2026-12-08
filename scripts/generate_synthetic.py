"""Create the synthetic cafe dataset and its ground-truth event list.

Usage (from the project folder):
    python scripts/generate_synthetic.py
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyst import synthetic  # noqa: E402


def main() -> None:
    out_csv = ROOT / "data" / "raw" / "celestial_coffee_pos_export.csv"
    events_json = ROOT / "data" / "raw" / "celestial_coffee_events.json"
    t0 = time.time()
    df = synthetic.save(str(out_csv), str(events_json))
    print(f"Wrote {len(df):,} rows to {out_csv.relative_to(ROOT)} in {time.time() - t0:.1f}s")
    print(f"Wrote ground-truth events to {events_json.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

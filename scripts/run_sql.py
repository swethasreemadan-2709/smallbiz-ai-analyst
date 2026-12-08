"""Run the queries in a .sql file against the warehouse and print the results.

Usage:
    python scripts/run_sql.py sql/explore.sql
"""

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse" / "analyst.duckdb"
MAX_ROWS = 40


def is_only_comments(stmt: str) -> bool:
    return all(not line.strip() or line.strip().startswith("--") for line in stmt.splitlines())


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/run_sql.py path/to/file.sql")
    text = Path(sys.argv[1]).read_text()
    statements = [s.strip() for s in text.split(";") if s.strip() and not is_only_comments(s)]

    con = duckdb.connect(str(DB), read_only=True)
    try:
        for i, stmt in enumerate(statements, 1):
            comments = [l.strip()[2:].strip() for l in stmt.splitlines() if l.strip().startswith("--")]
            print(f"\n=== {comments[0] if comments else f'Query {i}'} ===")
            try:
                df = con.sql(stmt).df()
                print(df.head(MAX_ROWS).to_string(index=False))
                if len(df) > MAX_ROWS:
                    print(f"... {len(df) - MAX_ROWS} more rows")
            except duckdb.Error as e:
                print(f"Error: {e}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
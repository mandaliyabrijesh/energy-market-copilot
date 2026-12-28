"""Copy the tables the Copilot needs from the DE-1 warehouse into data/snapshot.duckdb.

The Copilot only ever reads this snapshot, never the live DE-1 warehouse.
Usage: uv run python scripts/snapshot.py [output_path]
"""

import os
import sys
from pathlib import Path

import duckdb
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

SOURCE = (ROOT / os.getenv("DE1_WAREHOUSE", "../energy-market-lakehouse/data/warehouse.duckdb")).resolve()
TARGET = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / os.getenv("WAREHOUSE_SNAPSHOT", "data/snapshot.duckdb")


def main() -> None:
    if not SOURCE.exists():
        sys.exit(f"DE-1 warehouse not found: {SOURCE}")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.unlink(missing_ok=True)

    con = duckdb.connect(str(TARGET))
    con.execute(f"ATTACH '{SOURCE}' AS src (READ_ONLY)")
    con.execute((ROOT / "scripts" / "snapshot.sql").read_text())
    con.execute("DETACH src")

    for (table,) in con.execute("SELECT table_name FROM duckdb_tables() ORDER BY 1").fetchall():
        rows = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"{table:<20} {rows:>10,} rows")
    con.close()
    print(f"Snapshot written to {TARGET}")


if __name__ == "__main__":
    main()

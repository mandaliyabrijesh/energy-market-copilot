from contextlib import contextmanager

import duckdb

from copilot.config import settings


@contextmanager
def connect():
    """Read-only connection to the snapshot; nothing can be written."""
    con = duckdb.connect(str(settings.warehouse_snapshot), read_only=True)
    try:
        con.execute("SET TimeZone = 'UTC'")
        yield con
    finally:
        con.close()


def schema_text() -> str:
    """Tables and columns as plain text for the LLM prompt."""
    with connect() as con:
        rows = con.execute(
            """
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'main'
            ORDER BY table_name, ordinal_position
            """
        ).fetchall()
    lines, current = [], None
    for table, column, dtype in rows:
        if table != current:
            lines.append(f"\nTable {table}:")
            current = table
        lines.append(f"  - {column} ({dtype})")
    return "\n".join(lines)
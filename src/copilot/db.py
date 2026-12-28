import threading
from contextlib import contextmanager

import duckdb

from copilot.config import settings

QUERY_TIMEOUT_S = 10


class QueryTimeoutError(RuntimeError):
    """The query ran too long and was stopped."""


@contextmanager
def connect():
    """Read-only connection to the snapshot.

    read_only: nothing can be written.
    enable_external_access=False: no other files, no network, no extensions.
    """
    con = duckdb.connect(
        str(settings.warehouse_snapshot),
        read_only=True,
        config={"enable_external_access": False},
    )
    try:
        con.execute("SET TimeZone = 'UTC'")
        yield con
    finally:
        con.close()


def run_query(sql: str, timeout_s: float = QUERY_TIMEOUT_S) -> tuple[list[str], list[tuple]]:
    """Run a query that already passed check_sql; stop it after timeout_s seconds."""
    with connect() as con:
        timer = threading.Timer(timeout_s, con.interrupt)
        timer.start()
        try:
            cursor = con.execute(sql)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        except duckdb.InterruptException as err:
            raise QueryTimeoutError(f"The query ran longer than {timeout_s} s and was stopped.") from err
        finally:
            timer.cancel()
    return columns, rows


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

"""Tools the agent can call."""

import json

import duckdb
from langchain_core.tools import tool

from copilot.db import QueryTimeoutError, run_query
from copilot.sql_guard import UnsafeQueryError, check_sql


@tool
def run_sql(query: str) -> str:
    """Run one read-only DuckDB SELECT on the energy-market tables and return the rows as JSON.

    Tables: hourly_market, daily_summary, series, hourly_generation. At most 200 rows come back.
    """
    try:
        safe_sql = check_sql(query)
        columns, rows = run_query(safe_sql)
    except (UnsafeQueryError, QueryTimeoutError) as err:
        return f"ERROR: {err}"
    except duckdb.Error as err:
        return f"ERROR: the query failed: {err}"
    return json.dumps(
        {"sql": safe_sql, "columns": columns, "rows": rows, "row_count": len(rows)},
        default=str,
    )

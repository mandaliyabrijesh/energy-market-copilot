"""Check SQL from the LLM before it runs.

Only one read-only SELECT on the Copilot's own tables gets through, and it always
gets a LIMIT. Anything else raises UnsafeQueryError with a reason the LLM can read.
"""

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

ALLOWED_TABLES = frozenset({"hourly_market", "daily_summary", "series", "hourly_generation"})
MAX_ROWS = 200

# Functions that read files, the network, the environment or the database's own settings.
BLOCKED_FUNCTION_PREFIXES = (
    "read_", "glob", "getenv", "query", "sniff_", "parquet_", "sqlite_", "postgres_", "mysql_",
    "current_setting", "duckdb_", "pragma_",
)

# Statement types that change data or the database, even when nested.
WRITE_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Drop, exp.Create, exp.Alter, exp.Command)


class UnsafeQueryError(ValueError):
    """The query was refused; the message says why."""


def check_sql(sql: str, max_rows: int = MAX_ROWS) -> str:
    """Return a safe version of `sql` (with LIMIT) or raise UnsafeQueryError."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except SqlglotError as err:
        raise UnsafeQueryError(f"Could not parse the SQL: {err}") from err

    if len(statements) != 1:
        raise UnsafeQueryError("Send exactly one SQL statement.")
    tree = statements[0]

    if not isinstance(tree, exp.Query):
        raise UnsafeQueryError(f"Only SELECT queries are allowed, not {tree.key.upper()}.")

    for node in tree.walk():
        if isinstance(node, WRITE_NODES):
            raise UnsafeQueryError(f"{node.key.upper()} is not allowed.")
        if isinstance(node, exp.Func):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name.startswith(BLOCKED_FUNCTION_PREFIXES):
                raise UnsafeQueryError(f"The function {name}() is not allowed.")

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if name in cte_names:
            continue
        if name not in ALLOWED_TABLES:
            shown = name or table.sql(dialect="duckdb")
            raise UnsafeQueryError(f"Table '{shown}' is not allowed. Use: {', '.join(sorted(ALLOWED_TABLES))}.")

    current = tree.args.get("limit")
    if current is None or _limit_value(current) is None or _limit_value(current) > max_rows:
        tree = tree.limit(max_rows)

    return tree.sql(dialect="duckdb")


def _limit_value(limit: exp.Limit) -> int | None:
    value = limit.expression
    return int(value.name) if isinstance(value, exp.Literal) and value.is_int else None

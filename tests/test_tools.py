import json

import pytest

from copilot.config import settings
from copilot.db import QueryTimeoutError, run_query
from copilot.tools import run_sql

needs_snapshot = pytest.mark.skipif(
    not settings.warehouse_snapshot.exists(), reason="data/snapshot.duckdb not built (run make snapshot)"
)


@needs_snapshot
def test_run_sql_returns_rows():
    result = json.loads(run_sql.invoke({"query": "SELECT count(*) AS n FROM series"}))
    assert result["columns"] == ["n"]
    assert result["rows"][0][0] == 21
    assert "LIMIT" in result["sql"]


@needs_snapshot
def test_run_sql_reports_blocked_query():
    assert run_sql.invoke({"query": "DROP TABLE series"}).startswith("ERROR: Only SELECT")


@needs_snapshot
def test_run_sql_reports_sql_error():
    assert run_sql.invoke({"query": "SELECT no_such_column FROM series"}).startswith("ERROR: the query failed")


@needs_snapshot
def test_files_outside_the_database_cannot_be_read():
    with pytest.raises(Exception, match="disabled"):
        run_query("SELECT * FROM read_csv('/etc/hosts')")


@needs_snapshot
def test_slow_query_is_stopped():
    slow = "SELECT sum(a.price_eur_mwh * b.price_eur_mwh) FROM hourly_market a, hourly_market b, range(50) c"
    with pytest.raises(QueryTimeoutError):
        run_query(slow, timeout_s=0.5)

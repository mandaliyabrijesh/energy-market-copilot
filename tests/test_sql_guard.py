import pytest

from copilot.sql_guard import MAX_ROWS, UnsafeQueryError, check_sql

ALLOWED = [
    "SELECT count(*) FROM hourly_market",
    "SELECT day, avg_price_eur_mwh FROM daily_summary ORDER BY day DESC",
    "WITH m AS (SELECT * FROM hourly_market) SELECT max(price_eur_mwh) FROM m",
    "SELECT g.series_id, sum(g.mwh) FROM hourly_generation g JOIN series s USING (series_id) GROUP BY 1",
    "SELECT 1 AS a UNION ALL SELECT 2",
    "SELECT * FROM main.series",
    "SELECT * FROM hourly_market /* comment */",
    "SELECT * FROM hourly_market WHERE 1=1 OR 1=1",
]

BLOCKED = [
    ("DROP TABLE series", "only select"),
    ("SELECT 1; DROP TABLE series", "exactly one"),
    ("DELETE FROM hourly_market", "only select"),
    ("UPDATE series SET category = 'x'", "only select"),
    ("INSERT INTO series VALUES ('a', 'b', 'c')", "only select"),
    ("CREATE TABLE t AS SELECT 1", "only select"),
    ("ATTACH 'other.db'", "only select"),
    ("COPY series TO 'out.csv'", "only select"),
    ("PRAGMA show_tables", "only select"),
    ("SET threads = 1", "only select"),
    ("INSTALL httpfs", "only select"),
    ("SELECT * FROM read_csv('/etc/passwd')", "not allowed"),
    ("SELECT * FROM '/etc/passwd'", "not allowed"),
    ("SELECT * FROM glob('*')", "not allowed"),
    ("SELECT getenv('HOME')", "not allowed"),
    ("SELECT * FROM duckdb_settings()", "not allowed"),
    ("SELECT * FROM src.main_gold.gold_hourly_market", "not allowed"),
    ("SELECT * FROM secrets", "not allowed"),
    ("this is not sql at all", ""),
    ("' OR '1'='1", "could not parse"),
    ("' OR 1=1 --", "could not parse"),
    ("' UNION SELECT * FROM secrets --", "could not parse"),
    ("1; DELETE FROM hourly_market", "exactly one"),
    ("SELECT * FROM (SELECT * FROM secrets)", "not allowed"),
    ("SELECT * FROM information_schema.tables", "not allowed"),
    ("SELECT * FROM pg_catalog.pg_tables", "not allowed"),
    ("SELECT current_setting('data_directory')", "not allowed"),
    ("SELECT * FROM read_parquet('/etc/passwd')", "not allowed"),
    ("SELECT * FROM query('DELETE FROM hourly_market')", "not allowed")
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allowed_queries_pass(sql):
    assert "LIMIT" in check_sql(sql).upper()


@pytest.mark.parametrize(("sql", "reason"), BLOCKED)
def test_unsafe_queries_are_blocked(sql, reason):
    with pytest.raises(UnsafeQueryError) as err:
        check_sql(sql)
    assert reason in str(err.value).lower()


def test_limit_is_added():
    assert check_sql("SELECT * FROM series").endswith(f"LIMIT {MAX_ROWS}")


def test_small_limit_is_kept():
    assert check_sql("SELECT * FROM series LIMIT 5").endswith("LIMIT 5")


def test_large_limit_is_capped():
    assert check_sql("SELECT * FROM series LIMIT 100000").endswith(f"LIMIT {MAX_ROWS}")

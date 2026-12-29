import datetime as dt

from copilot.evaluation import results_match


def test_same_result_matches():
    assert results_match(["a"], [(1.0,)], ["x"], [(1.0,)])[0]


def test_column_order_and_names_are_ignored():
    ref = (["day", "price"], [(dt.date(2026, 1, 1), 50.0)])
    got = (["avg_price", "d"], [(50.004, dt.date(2026, 1, 1))])
    assert results_match(*ref, *got)[0]


def test_extra_agent_columns_are_fine():
    assert results_match(["n"], [(5,)], ["n", "note"], [(5, "five")])[0]


def test_small_rounding_differences_pass():
    assert results_match(["p"], [(110.039,)], ["p"], [(110.04,)])[0]


def test_wrong_value_fails():
    ok, reason = results_match(["p"], [(110.0,)], ["p"], [(95.0,)])
    assert not ok and "no column matches" in reason


def test_row_count_must_match():
    ok, reason = results_match(["p"], [(1.0,), (2.0,)], ["p"], [(1.0,)])
    assert not ok and "row count" in reason


def test_label_columns_are_skipped():
    ref = (["year", "price"], [(2025, 64.0), (2026, 109.5)])
    got = (["label", "price"], [("June 2025", 64.0), ("June 2026", 109.5)])
    assert results_match(*ref, *got, label_columns=["year"])[0]


def test_utc_hour_instead_of_berlin_hour_fails():
    ref = (["hour_berlin"], [(dt.datetime(2026, 12, 3, 16, 0),)])
    got = (["hour_utc"], [(dt.datetime(2026, 12, 3, 15, 0),)])
    assert not results_match(*ref, *got)[0]

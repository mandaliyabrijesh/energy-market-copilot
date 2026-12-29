import datetime as dt

from copilot.answer_check import answer_contains


def check(answer, cols, rows, labels=()):
    return answer_contains(answer, cols, rows, labels)[0]


def test_plain_number_with_rounding():
    assert check("The average is about **110.04 EUR/MWh**.", ["p"], [(110.039,)])


def test_rounded_whole_number():
    assert check("Wind onshore produced about 105 TWh.", ["name", "twh"], [("Wind onshore", 105.1)])


def test_fraction_as_percent():
    assert check("Renewables supplied 59.8% of generation.", ["share"], [(0.5978,)])


def test_negative_with_unicode_minus_and_timestamp():
    answer = "The lowest price was \u2212499.00 \u20ac/MWh at 13:00 Berlin time on 2026-05-01."
    assert check(answer, ["hour_berlin", "price"], [(dt.datetime(2026, 5, 1, 13, 0), -499.0)])


def test_date_written_in_words():
    assert check("It peaked on 3 December 2026 at 558.05.", ["day", "p"], [(dt.date(2026, 12, 3), 558.049)])


def test_thousands_separator():
    assert check("There were 1,058 negative hours.", ["n"], [(1058,)])


def test_wrong_number_fails():
    assert not check("The average is 95 EUR/MWh.", ["p"], [(110.039,)])


def test_wrong_hour_fails():
    assert not check("At 12:00 on 2026-05-01 the price was -499.", ["h", "p"], [(dt.datetime(2026, 5, 1, 13), -499.0)])


def test_labels_are_skipped():
    assert check("June 2025: 63.99, June 2026: 109.52", ["year", "p"], [(2025, 63.988), (2026, 109.516)], ["year"])


def test_too_many_values_not_scored():
    rows = [(i, float(i)) for i in range(24)]
    assert answer_contains("...", ["hour", "p"], rows, ["hour"])[0] is None


def test_month_number_written_as_name():
    assert check("January 2025 had the largest spread, 584.41 EUR/MWh.", ["month", "spread"], [(1, 584.41)])


def test_typographic_hyphens_and_spaces():
    answer = "The lowest price was **\u2011499\u202fEUR/MWh**, at **2026\u201105\u201101\u202f13:00**."
    assert check(answer, ["hour_berlin", "price"], [(dt.datetime(2026, 5, 1, 13, 0), -499.0)])


def test_date_with_narrow_spaces():
    answer = "at **16:00\u202fon\u202f3\u202fDecember\u202f2026**, \u20ac936.87"
    assert check(answer, ["hour_berlin", "price"], [(dt.datetime(2026, 12, 3, 16, 0), 936.865)])

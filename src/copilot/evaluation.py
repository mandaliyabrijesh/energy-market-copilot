"""Compare an agent's SQL result with the reference result (execution accuracy).

Lenient on purpose, like common Text-to-SQL benchmarks:
- column names and column order are ignored; extra columns in the agent's result are fine,
- every reference column must match one agent column (values sorted, numbers within 1%),
- label columns (such as `year` beside a value) are skipped,
- the number of rows must be equal.
"""

import datetime as dt
import math
from decimal import Decimal


def normalize(value):
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def _sort_key(value):
    return (type(value).__name__, value if value is not None else 0)


def values_match(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=0.01, abs_tol=0.01)
    return a == b


def columns_match(ref: list, got: list) -> bool:
    if len(ref) != len(got):
        return False
    return all(values_match(a, b) for a, b in zip(sorted(ref, key=_sort_key), sorted(got, key=_sort_key)))


def results_match(ref_cols, ref_rows, got_cols, got_rows, label_columns=()) -> tuple[bool, str]:
    if len(ref_rows) != len(got_rows):
        return False, f"row count {len(got_rows)} instead of {len(ref_rows)}"
    got_columns = [[normalize(row[j]) for row in got_rows] for j in range(len(got_cols))]
    used: set[int] = set()
    for i, name in enumerate(ref_cols):
        if name in label_columns:
            continue
        ref = [normalize(row[i]) for row in ref_rows]
        match = next((j for j, got in enumerate(got_columns) if j not in used and columns_match(ref, got)), None)
        if match is None:
            return False, f"no column matches reference column '{name}'"
        used.add(match)
    return True, "match"

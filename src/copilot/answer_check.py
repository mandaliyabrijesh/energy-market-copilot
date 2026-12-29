"""Answer accuracy: does the final answer text contain the reference result?

Execution accuracy checks the SQL result; this checks what the user actually reads.
Every value of the reference result (except label columns) must appear in the answer:
- numbers within 1.5% or within the rounding the answer shows ("about 105 TWh" matches 105.1),
- a fraction may appear as a percentage (0.598 matches "59.8%"),
- dates as 2026-05-01, "1 May 2026" or "May 1, 2026"; times as 13:00; a month number as its name.
Questions whose reference has more than MAX_VALUES values are not scored (None).
"""

import datetime as dt
import math
import re
from decimal import Decimal

MAX_VALUES = 12
REL_TOL = 0.015

_NUMBER = re.compile(r"(?<![\w.])[-\u2212\u2013]?\d[\d,]*(?:\.\d+)?(\s*%)?")
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"]


# Models write typographic characters: non-breaking hyphens, minus signs, narrow no-break spaces.
_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212\ufe63\uff0d"), "-")
_SPACES = dict.fromkeys(map(ord, "\u00a0\u2007\u2009\u200a\u202f\u205f\u3000"), " ")


def normalize_text(text: str) -> str:
    return text.translate(_DASHES).translate(_SPACES).replace("**", "")


def _numbers_in(text: str) -> list[tuple[float, int, bool]]:
    """(value, decimals shown, followed by %) for every number in the text."""
    found = []
    for m in _NUMBER.finditer(text):
        raw = m.group(0)
        is_pct = raw.rstrip().endswith("%")
        core = raw.replace("%", "").strip().replace("\u2212", "-").replace("\u2013", "-").replace(",", "")
        try:
            value = float(core)
        except ValueError:
            continue
        decimals = len(core.split(".")[1]) if "." in core else 0
        found.append((value, decimals, is_pct))
    return found


def _number_matches(ref: float, numbers) -> bool:
    for value, decimals, is_pct in numbers:
        candidates = [value / 100] if is_pct else [value]
        if is_pct:
            candidates.append(value)  # the reference itself may be in percent
        for v in candidates:
            scale = 100 if (is_pct and v is not value) else 1
            rounding = 0.5 * 10 ** (-decimals) / scale
            if math.isclose(v, ref, rel_tol=REL_TOL) or abs(v - ref) <= rounding + 1e-9:
                return True
    return False


def _date_forms(day: dt.date) -> list[str]:
    month = _MONTHS[day.month - 1]
    return [day.isoformat(), f"{day.day} {month} {day.year}", f"{month} {day.day}, {day.year}",
            f"{day.day} {month[:3]} {day.year}", f"{month[:3]} {day.day}, {day.year}",
            f"{day.day}. {month} {day.year}", f"{day.day:02d}.{day.month:02d}.{day.year}"]


def _date_matches(value, text: str) -> bool:
    day = value.date() if isinstance(value, dt.datetime) else value
    if not any(form.lower() in text.lower() for form in _date_forms(day)):
        return False
    if isinstance(value, dt.datetime):
        return f"{value.hour:02d}:{value.minute:02d}" in text or f"{value.hour}:{value.minute:02d}" in text
    return True


def answer_contains(answer: str, ref_cols, ref_rows, label_columns=()) -> tuple[bool | None, str]:
    """True/False with a reason, or None when there are too many values to check fairly."""
    checks = [(name, row[i]) for row in ref_rows for i, name in enumerate(ref_cols)
              if name not in label_columns and row[i] is not None]
    if len(checks) > MAX_VALUES:
        return None, f"not scored ({len(checks)} values)"
    if not answer:
        return False, "no answer"
    answer = normalize_text(answer)
    numbers = _numbers_in(answer)
    for name, value in checks:
        if isinstance(value, bool):
            continue
        if isinstance(value, (dt.date, dt.datetime)):
            ok = _date_matches(value, answer)
        elif name.lower() == "month" and isinstance(value, int) and 1 <= value <= 12:
            month = _MONTHS[value - 1]  # a month number may be written as its name
            ok = month.lower() in answer.lower() or month[:3].lower() in answer.lower() or _number_matches(value, numbers)
        elif isinstance(value, (int, float, Decimal)):
            ok = _number_matches(float(value), numbers)
        else:
            ok = str(value).lower() in answer.lower()
        if not ok:
            return False, f"answer is missing {name}={value}"
    return True, "answer contains the reference values"

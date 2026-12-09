"""Date parsing and calendar arithmetic for Indian ledgers (day-first dates, April-March financial year)."""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from . import config

_SEP_RE = re.compile(r"[./\\-]")
_ORDINAL_RE = re.compile(r"(\d)(st|nd|rd|th)\b", re.I)
_DAY_FIRST_FORMATS = ("%d/%m/%Y", "%d/%m/%y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%d/%b/%Y", "%b %d, %Y", "%B %d, %Y",
                      "%d %b %y", "%d/%b/%y", "%Y%m%d", "%d %b, %Y")
_MONTH_FIRST_FORMATS = ("%m/%d/%Y", "%m/%d/%y") + _DAY_FIRST_FORMATS[2:]
_EXCEL_EPOCH = date(1899, 12, 30)


def parse_date(value: object, *, day_first: bool = True) -> date | None:
    """Best-effort date from a cell: date/datetime, Excel serial, or text in common Indian shapes."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 20000 <= value <= 80000:  # Excel serial, 1954..2119
            return _EXCEL_EPOCH + timedelta(days=int(value))
        return None
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[T ].*)?", text):
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    if re.fullmatch(r"\d{5}(?:\.0+)?", text):
        return parse_date(float(text))
    text = _ORDINAL_RE.sub(r"\1", text)
    text = _SEP_RE.sub("/", text)
    text = re.sub(r"\s+", " ", text).replace(",/", ",")
    for fmt in (_DAY_FIRST_FORMATS if day_first else _MONTH_FIRST_FORMATS):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def infer_day_first(samples: list[str]) -> bool:
    """True unless some sample's second field exceeds 12 while no first field does (then it is month-first)."""
    first_big = second_big = False
    for s in samples:
        m = re.match(r"\s*(\d{1,2})[./\-](\d{1,2})[./\-]\d{2,4}", str(s))
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        first_big |= a > 12
        second_big |= b > 12
    if second_big and not first_big:
        return False
    return True


def add_months(d: date, n: int) -> date:
    """Same day n months later, clamped to the end of the month."""
    month_index = d.month - 1 + n
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def months_and_days_between(start: date, end: date) -> tuple[int, int]:
    """Whole calendar months from start to end, then the leftover days. (start, start) -> (0, 0)."""
    if end <= start:
        return 0, 0
    k = 0
    while add_months(start, k + 1) <= end:
        k += 1
    return k, (end - add_months(start, k)).days


def fy_of(d: date) -> int:
    """Indian financial year label by its starting calendar year: 2025-03-31 -> 2024, 2025-04-01 -> 2025."""
    return d.year if d.month >= config.FY_START_MONTH else d.year - 1


def fy_label(fy: int) -> str:
    return f"FY {fy}-{(fy + 1) % 100:02d}"


def fy_start(fy: int) -> date:
    return date(fy, config.FY_START_MONTH, 1)


def fy_end(fy: int) -> date:
    return fy_start(fy + 1) - timedelta(days=1)

from datetime import date, datetime

import pytest

from app.dates import add_months, fy_end, fy_label, fy_of, fy_start, infer_day_first, months_and_days_between, parse_date
from app.money import inr, parse_amount


@pytest.mark.parametrize("text, expected", [
    ("12/03/2025", date(2025, 3, 12)),
    ("12-03-25", date(2025, 3, 12)),
    ("12.03.2025", date(2025, 3, 12)),
    ("12 Mar 2025", date(2025, 3, 12)),
    ("12th March 2025", date(2025, 3, 12)),
    ("Mar 12, 2025", date(2025, 3, 12)),
    ("2025-03-12", date(2025, 3, 12)),
    ("2025-03-12T10:00:00", date(2025, 3, 12)),
    ("12/Mar/25", date(2025, 3, 12)),
    ("20250312", date(2025, 3, 12)),
    ("45728", date(2025, 3, 12)),          # Excel serial as text
    (45728, date(2025, 3, 12)),            # Excel serial as number
    (datetime(2025, 3, 12, 9, 30), date(2025, 3, 12)),
    ("", None), (None, None), ("not a date", None), ("31/02/2025", None),
])
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_month_first_when_asked():
    assert parse_date("03/12/2025", day_first=False) == date(2025, 3, 12)
    assert infer_day_first(["03/14/2025", "01/02/2025"]) is False
    assert infer_day_first(["14/03/2025", "01/02/2025"]) is True
    assert infer_day_first(["01/02/2025"]) is True  # ambiguous -> Indian default


def test_add_months_clamps_to_month_end():
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2025, 11, 15), 2) == date(2026, 1, 15)


def test_months_and_days_between():
    assert months_and_days_between(date(2025, 1, 16), date(2025, 4, 16)) == (3, 0)
    assert months_and_days_between(date(2025, 1, 16), date(2025, 4, 30)) == (3, 14)
    assert months_and_days_between(date(2025, 1, 16), date(2025, 1, 16)) == (0, 0)
    assert months_and_days_between(date(2025, 1, 16), date(2025, 1, 10)) == (0, 0)
    assert months_and_days_between(date(2025, 1, 31), date(2025, 3, 1)) == (1, 1)  # 31 Jan -> 28 Feb -> 1 Mar


def test_financial_year():
    assert fy_of(date(2025, 3, 31)) == 2024
    assert fy_of(date(2025, 4, 1)) == 2025
    assert fy_label(2024) == "FY 2024-25"
    assert fy_label(2099) == "FY 2099-00"
    assert fy_start(2025) == date(2025, 4, 1)
    assert fy_end(2024) == date(2025, 3, 31)


@pytest.mark.parametrize("text, expected", [
    ("₹1,23,456.00", 123456.0),
    ("Rs. 1,23,456", 123456.0),
    ("Rs 1200", 1200.0),
    ("INR 12,345.5", 12345.5),
    ("123,456.78", 123456.78),
    ("(1,000)", -1000.0),
    ("1,000 Cr", -1000.0),
    ("1,000 Dr", 1000.0),
    ("-250.5", -250.5),
    (1500, 1500.0),
    ("", None), (None, None), ("abc", None), ("12 pcs", None), (True, None),
])
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


def test_inr_formatting():
    assert inr(1234567.5) == "12,34,567.50"
    assert inr(999) == "999.00"
    assert inr(1000) == "1,000.00"
    assert inr(-100000) == "-1,00,000.00"

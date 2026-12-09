from datetime import date

import pytest

from app.errors import AppError
from app.ledger.model import Invoice, Payment, make_id, normalise


def inv(**kw) -> Invoice:
    base = dict(id="", buyer=" Meridian  Auto ", invoice_no="INV-1", invoice_date=date(2025, 1, 1), amount=1000.0)
    base.update(kw)
    return normalise(Invoice(**base))


def test_normalise_trims_and_ids():
    i = inv()
    assert i.buyer == "Meridian Auto"
    assert i.id == make_id("Meridian Auto", "INV-1", date(2025, 1, 1)) == "meridian auto|inv-1|2025-01-01"


def test_payments_and_settlement():
    i = inv(payments=[Payment(date(2025, 3, 1), 600), Payment(date(2025, 2, 1), 399.8)])
    assert [p.date for p in i.payments] == [date(2025, 2, 1), date(2025, 3, 1)]
    assert i.paid_amount == pytest.approx(999.8)
    assert i.outstanding(date(2025, 2, 15)) == pytest.approx(600.2)
    assert i.is_settled(date(2025, 3, 1)) is True       # within the 0.5 rupee tolerance
    assert i.settled_on(date(2025, 12, 31)) == date(2025, 3, 1)
    assert i.settled_on(date(2025, 2, 15)) is None


def test_acceptance_and_agreed_days():
    assert inv().acceptance_day == date(2025, 1, 1)
    assert inv(delivery_date=date(2025, 1, 5)).acceptance_day == date(2025, 1, 5)
    assert inv(delivery_date=date(2025, 1, 5), acceptance_date=date(2025, 1, 9)).acceptance_day == date(2025, 1, 9)
    assert inv().agreed_days is None
    assert inv(terms_days=60).agreed_days == 60
    assert inv(due_date=date(2025, 2, 15)).agreed_days == 45


@pytest.mark.parametrize("bad", [
    dict(buyer="   "),
    dict(amount=0),
    dict(payments=[Payment(date(2024, 12, 31), 10)]),
    dict(terms_days=-1),
])
def test_invalid_records(bad):
    with pytest.raises(AppError) as e:
        inv(**bad)
    assert e.value.code == "INVALID_INVOICE"

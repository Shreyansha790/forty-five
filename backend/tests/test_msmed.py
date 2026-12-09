from datetime import date

import pytest

from app.ledger.model import Invoice, Payment, SupplierProfile, normalise
from app.statutory.msmed import compound_interest, msmed_deadline, statutory_position

MICRO = SupplierProfile(udyam_category="micro")


def inv(**kw) -> Invoice:
    base = dict(id="", buyer="Meridian", invoice_no="M-1", invoice_date=date(2024, 12, 1), amount=100000.0)
    base.update(kw)
    return normalise(Invoice(**base))


def test_deadline_rules():
    assert msmed_deadline(inv()) == date(2024, 12, 16)                      # no terms -> 15 days
    assert msmed_deadline(inv(terms_days=30)) == date(2024, 12, 31)
    assert msmed_deadline(inv(terms_days=60)) == date(2025, 1, 15)          # capped at 45
    assert msmed_deadline(inv(terms_days=60, delivery_date=date(2024, 12, 5))) == date(2025, 1, 19)
    assert msmed_deadline(inv(due_date=date(2025, 1, 31))) == date(2025, 1, 15)   # 61 days stated -> capped


def test_compound_interest_hand_cases():
    # 1,00,000 at bank rate 6.5% -> 19.5% p.a., 1.625% per month
    i, k, d = compound_interest(100000, date(2025, 1, 15), date(2025, 4, 15), 0.195)
    assert (k, d) == (3, 0)
    assert i == pytest.approx(4954.65, abs=0.01)
    i2, k2, d2 = compound_interest(100000, date(2025, 1, 15), date(2025, 4, 29), 0.195)
    assert (k2, d2) == (3, 14)
    assert i2 == pytest.approx(104954.65 * (1 + 0.195 * 14 / 365) - 100000, abs=0.05)
    assert compound_interest(100000, date(2025, 1, 15), date(2025, 1, 15), 0.195) == (0.0, 0, 0)
    # ten days of stub only: simple interest
    i3, _, _ = compound_interest(100000, date(2025, 1, 15), date(2025, 1, 25), 0.195)
    assert i3 == pytest.approx(100000 * 0.195 * 10 / 365, abs=0.01)
    # published worked example: 5,00,000 for three months at 6.5% bank rate ~ 24,773
    assert compound_interest(500000, date(2025, 1, 15), date(2025, 4, 15), 0.195)[0] == pytest.approx(24773, abs=50)


def test_position_paid_on_time():
    pos = statutory_position(inv(terms_days=60, payments=[Payment(date(2025, 1, 15), 100000)]), date(2025, 6, 30), 6.5, MICRO)
    assert pos.applicable and not pos.breached and pos.late_days == 0 and pos.interest_accrued == 0
    assert pos.terms_exceed_cap is True
    assert pos.contractual_due == date(2025, 1, 30)
    assert pos.appointed_day == date(2025, 1, 16)
    assert pos.interest_rate_pa_pct == 19.5


def test_position_paid_late():
    pos = statutory_position(inv(terms_days=60, payments=[Payment(date(2025, 4, 15), 100000)]), date(2025, 6, 30), 6.5, MICRO)
    assert pos.breached and pos.late_days == 90 and pos.settled_on == date(2025, 4, 15)
    assert pos.interest_accrued == pytest.approx(4954.65, abs=0.01)
    assert len(pos.segments) == 1 and pos.segments[0].months == 3


def test_position_open_accrues_to_as_of():
    pos = statutory_position(inv(terms_days=45), date(2025, 4, 15), 6.5, MICRO)
    assert pos.breached and pos.settled_on is None and pos.late_days == 90
    assert pos.interest_accrued == pytest.approx(4954.65, abs=0.01)


def test_partial_payments_make_segments():
    i = inv(terms_days=45, payments=[Payment(date(2025, 1, 10), 20000), Payment(date(2025, 2, 15), 50000)])
    pos = statutory_position(i, date(2025, 4, 15), 6.5, MICRO)
    # 20,000 paid before the deadline reduces principal; 80,000 accrues 15 Jan -> 15 Feb, then 30,000 to 15 Apr
    assert [s.principal for s in pos.segments] == [80000.0, 30000.0]
    assert (pos.segments[0].months, pos.segments[0].stub_days) == (1, 0)
    assert (pos.segments[1].months, pos.segments[1].stub_days) == (2, 0)
    expected = 80000 * 0.01625 + 30000 * (1.01625 ** 2 - 1)
    assert pos.interest_accrued == pytest.approx(expected, abs=0.02)
    assert pos.interest_accrued == pytest.approx(sum(s.interest for s in pos.segments), abs=0.02)


@pytest.mark.parametrize("supplier, reason_part", [
    (SupplierProfile(udyam_category="medium"), "Medium"),
    (SupplierProfile(udyam_category="none"), "Udyam"),
    (SupplierProfile(udyam_category="small", is_trader=True), "Traders"),
    (SupplierProfile(udyam_category="micro", udyam_from=date(2025, 1, 1)), "predates"),
])
def test_not_applicable(supplier, reason_part):
    pos = statutory_position(inv(terms_days=45), date(2025, 4, 15), 6.5, supplier)
    assert pos.applicable is False and reason_part in pos.reason
    assert pos.interest_accrued == 0 and pos.segments == []
    assert pos.breached is True  # the facts are still reported, only the statutory claim is off

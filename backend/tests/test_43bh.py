from datetime import date

import pytest

from app.ledger.model import Invoice, Payment, SupplierProfile, normalise
from app.statutory.msmed import statutory_position
from app.statutory.tax_43bh import exposure_43bh

MICRO = SupplierProfile(udyam_category="micro")


def exposure(as_of: date, supplier=MICRO, **kw):
    base = dict(id="", buyer="Kaveri", invoice_no="K-1", invoice_date=date(2025, 3, 1), amount=100000.0, terms_days=45)
    base.update(kw)
    i = normalise(Invoice(**base))
    return exposure_43bh(i, statutory_position(i, as_of, 5.5, supplier), as_of)


def test_within_limit_even_if_paid_after_year_end():
    e = exposure(date(2025, 6, 30), payments=[Payment(date(2025, 4, 10), 100000)])
    assert e.status == "within_limit" and e.incurred_fy_label == "FY 2024-25"
    assert e.within_limit_amount == 100000 and e.deferred_amount == 0 and e.deductible_fy is None


def test_deferred_to_fy_of_payment():
    e = exposure(date(2025, 6, 30), payments=[Payment(date(2025, 5, 20), 100000)])
    assert e.status == "deferred" and e.deductible_fy_label == "FY 2025-26" and e.deferred_amount == 100000


def test_paid_late_same_fy():
    e = exposure(date(2025, 6, 30), invoice_date=date(2024, 11, 1), payments=[Payment(date(2025, 3, 20), 100000)])
    assert e.status == "paid_late_same_fy" and e.late_same_fy_amount == 100000 and e.deferred_amount == 0


def test_open_at_risk_then_lost():
    at_risk = exposure(date(2025, 3, 10), invoice_date=date(2025, 1, 10), terms_days=None)
    assert at_risk.status == "at_risk_open" and at_risk.cure_by == date(2025, 3, 31) and at_risk.at_risk_amount == 100000
    lost = exposure(date(2025, 4, 5), invoice_date=date(2025, 1, 10), terms_days=None)
    assert lost.status == "lost_for_fy_open" and lost.lost_amount == 100000 and lost.cure_by is None


def test_open_but_not_yet_due_is_fine():
    e = exposure(date(2025, 3, 20))
    assert e.status == "within_limit" and e.at_risk_amount == 0


def test_split_tranches_use_taxable_basis():
    e = exposure(date(2025, 6, 30), taxable_value=80000.0,
                 payments=[Payment(date(2025, 4, 10), 60000), Payment(date(2025, 5, 20), 40000)])
    assert e.status == "deferred" and e.basis == 80000 and e.basis_includes_gst is False
    assert e.within_limit_amount == pytest.approx(48000) and e.deferred_amount == pytest.approx(32000)


def test_not_applicable_cases():
    assert exposure(date(2025, 6, 30), supplier=SupplierProfile(udyam_category="medium")).status == "not_applicable"
    old = exposure(date(2023, 6, 30), invoice_date=date(2023, 1, 10), payments=[Payment(date(2023, 6, 1), 100000)])
    assert old.status == "not_applicable" and "FY 2023-24" in old.note

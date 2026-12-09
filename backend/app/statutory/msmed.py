"""MSMED Act 2006: the payment deadline (s.15) and delayed-payment interest (s.16) per invoice.

Conventions (see config.py):
- deadline = acceptance day + min(agreed days, 45), or + 15 with no written terms
- paid on the deadline is on time; interest accrues for every day after it, i.e. from the
  appointed day, and the accrual period is measured from the deadline
- compounding: whole calendar months compound, leftover days earn simple interest (actual/365)
- a part payment closes a segment; interest already accrued is kept as a separate claim and the
  next segment runs on the reduced principal from the payment date
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .. import config
from ..dates import months_and_days_between
from ..ledger.model import SETTLED_TOLERANCE, Invoice, SupplierProfile
from ..money import round2


@dataclass
class InterestSegment:
    start: date            # accrual measured from here (exclusive)
    end: date              # inclusive
    principal: float
    months: int
    stub_days: int
    interest: float


@dataclass
class StatutoryPosition:
    applicable: bool
    reason: str | None
    acceptance_day: date
    agreed_days: int | None
    contractual_due: date | None
    deadline: date
    appointed_day: date
    terms_exceed_cap: bool
    breached: bool
    late_days: int
    settled_on: date | None
    interest_rate_pa_pct: float
    interest_accrued: float
    segments: list[InterestSegment] = field(default_factory=list)


def msmed_deadline(inv: Invoice) -> date:
    agreed = inv.agreed_days
    days = config.MSMED_DEFAULT_DAYS if agreed is None else min(agreed, config.MSMED_MAX_DAYS)
    return inv.acceptance_day + timedelta(days=days)


def applicability(inv: Invoice, supplier: SupplierProfile) -> tuple[bool, str | None]:
    if supplier.udyam_category not in config.COVERED_CATEGORIES:
        if supplier.udyam_category == "medium":
            return False, "Medium enterprises are outside the delayed-payment provisions of the MSMED Act."
        return False, "Only Udyam-registered micro and small enterprises are covered."
    if supplier.is_trader:
        return False, "Traders are registered on Udyam for priority-sector lending only; the delayed-payment provisions do not extend to them."
    if supplier.udyam_from and inv.invoice_date < supplier.udyam_from:
        return False, f"Invoice predates the Udyam registration ({supplier.udyam_from.isoformat()})."
    return True, None


def compound_interest(principal: float, start: date, end: date, rate_pa: float) -> tuple[float, int, int]:
    """Interest on `principal` for the period after `start` up to and including `end`.

    Returns (interest, whole_months, stub_days).
    """
    if end <= start or principal <= 0 or rate_pa <= 0:
        return 0.0, 0, 0
    k, d = months_and_days_between(start, end)
    m = rate_pa / 12
    grown = principal * (1 + m) ** k * (1 + rate_pa * d / 365)
    return grown - principal, k, d


def statutory_position(inv: Invoice, as_of: date, bank_rate_pct: float, supplier: SupplierProfile) -> StatutoryPosition:
    applicable, reason = applicability(inv, supplier)
    acceptance = inv.acceptance_day
    agreed = inv.agreed_days
    deadline = msmed_deadline(inv)
    contractual_due = acceptance + timedelta(days=agreed) if agreed is not None else None
    settled_on = inv.settled_on(as_of)
    end_of_count = settled_on or as_of
    late_days = max(0, (end_of_count - deadline).days)
    breached = late_days > 0 and not (settled_on is None and inv.outstanding(as_of) <= SETTLED_TOLERANCE)
    rate_pa = config.MSMED_INTEREST_MULTIPLIER * bank_rate_pct / 100

    segments: list[InterestSegment] = []
    total = 0.0
    if applicable and breached:
        # principal still owed when the deadline passed
        balance = inv.amount - sum(p.amount for p in inv.payments if p.date <= deadline)
        seg_start = deadline
        for p in inv.payments:
            if p.date <= deadline or p.date > as_of:
                continue
            if balance > SETTLED_TOLERANCE:
                interest, k, d = compound_interest(balance, seg_start, p.date, rate_pa)
                segments.append(InterestSegment(seg_start, p.date, round2(balance), k, d, round2(interest)))
                total += interest
            balance -= p.amount
            seg_start = p.date
        if balance > SETTLED_TOLERANCE and as_of > seg_start:
            interest, k, d = compound_interest(balance, seg_start, as_of, rate_pa)
            segments.append(InterestSegment(seg_start, as_of, round2(balance), k, d, round2(interest)))
            total += interest

    return StatutoryPosition(
        applicable=applicable,
        reason=reason,
        acceptance_day=acceptance,
        agreed_days=agreed,
        contractual_due=contractual_due,
        deadline=deadline,
        appointed_day=deadline + timedelta(days=1),
        terms_exceed_cap=agreed is not None and agreed > config.MSMED_MAX_DAYS,
        breached=breached,
        late_days=late_days,
        settled_on=settled_on,
        interest_rate_pa_pct=round(rate_pa * 100, 4),
        interest_accrued=round2(total),
        segments=segments,
    )

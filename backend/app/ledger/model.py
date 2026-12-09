"""The invoice ledger as the engines see it. Nothing here is stored server-side."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from ..errors import AppError

SETTLED_TOLERANCE = 0.5  # rupees; ledgers round


@dataclass
class Payment:
    date: date
    amount: float


@dataclass
class Invoice:
    id: str
    buyer: str
    invoice_no: str
    invoice_date: date
    amount: float                              # gross, including GST
    buyer_gstin: str | None = None
    delivery_date: date | None = None
    acceptance_date: date | None = None        # explicit override (objection resolved, etc.)
    terms_days: int | None = None              # None = no written agreement
    due_date: date | None = None               # contractual due date if stated
    taxable_value: float | None = None
    payments: list[Payment] = field(default_factory=list)
    po_no: str | None = None
    source: str = "manual"

    # ---- derived helpers -------------------------------------------------
    @property
    def paid_amount(self) -> float:
        return sum(p.amount for p in self.payments)

    def paid_until(self, as_of: date) -> float:
        return sum(p.amount for p in self.payments if p.date <= as_of)

    def outstanding(self, as_of: date) -> float:
        return max(0.0, self.amount - self.paid_until(as_of))

    def is_settled(self, as_of: date) -> bool:
        return self.outstanding(as_of) <= SETTLED_TOLERANCE

    def settled_on(self, as_of: date) -> date | None:
        """Date the running balance first reached zero (within tolerance), or None."""
        balance = self.amount
        for p in sorted(self.payments, key=lambda p: p.date):
            if p.date > as_of:
                break
            balance -= p.amount
            if balance <= SETTLED_TOLERANCE:
                return p.date
        return None

    @property
    def acceptance_day(self) -> date:
        return self.acceptance_date or self.delivery_date or self.invoice_date

    @property
    def agreed_days(self) -> int | None:
        """Credit period the parties agreed: stated terms, else derived from a stated due date."""
        if self.terms_days is not None:
            return self.terms_days
        if self.due_date is not None:
            return max(0, (self.due_date - self.acceptance_day).days)
        return None


def make_id(buyer: str, invoice_no: str, invoice_date: date) -> str:
    key = f"{buyer}|{invoice_no}|{invoice_date.isoformat()}".lower()
    return re.sub(r"\s+", " ", key).strip()


def normalise(inv: Invoice) -> Invoice:
    """Trim, order payments, validate. Raises AppError on impossible records."""
    inv.buyer = re.sub(r"\s+", " ", inv.buyer).strip()
    inv.invoice_no = inv.invoice_no.strip()
    if not inv.buyer:
        raise AppError("INVALID_INVOICE", f"Invoice {inv.invoice_no or '?'} has no buyer name.")
    if inv.amount <= 0:
        raise AppError("INVALID_INVOICE", f"Invoice {inv.invoice_no} of {inv.buyer} has a non-positive amount.")
    inv.payments = sorted((p for p in inv.payments if p.amount > 0), key=lambda p: p.date)
    for p in inv.payments:
        if p.date < inv.invoice_date:
            raise AppError("INVALID_INVOICE", f"Invoice {inv.invoice_no} of {inv.buyer} has a payment dated before the invoice.")
    if inv.terms_days is not None and inv.terms_days < 0:
        raise AppError("INVALID_INVOICE", f"Invoice {inv.invoice_no} of {inv.buyer} has negative credit terms.")
    if not inv.id:
        inv.id = make_id(inv.buyer, inv.invoice_no, inv.invoice_date)
    return inv


@dataclass
class SupplierProfile:
    """Who is running the tool. Decides whether the statutory sections apply."""
    name: str = ""
    gstin: str | None = None
    udyam_category: str = "micro"          # micro | small | medium | none
    udyam_from: date | None = None         # registration date; invoices before it are not covered
    is_trader: bool = False

"""Income-tax Act s.43B(h): when the buyer may deduct what it owes a micro/small supplier.

Per payment tranche: paid within the s.15 limit -> deductible in the FY the expense was incurred
(even if that payment falls after 31 March); paid late but inside the same FY -> deduction kept
for that FY (the interest under s.16 is still due); paid in a later FY -> deductible only in the
FY of payment ("deferred"). An unpaid balance past the limit is "at risk" while the incurred FY
is still running and "lost for the FY" once 31 March has passed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from .. import config
from ..dates import fy_end, fy_label, fy_of
from ..ledger.model import SETTLED_TOLERANCE, Invoice
from ..money import round2
from .msmed import StatutoryPosition

Status43B = Literal["not_applicable", "within_limit", "paid_late_same_fy", "at_risk_open", "deferred", "lost_for_fy_open"]
_SEVERITY: dict[str, int] = {"within_limit": 0, "paid_late_same_fy": 1, "at_risk_open": 2, "deferred": 3, "lost_for_fy_open": 4}


@dataclass
class Exposure43B:
    status: Status43B
    incurred_fy: int
    incurred_fy_label: str
    deductible_fy: int | None            # FY in which the deferred part becomes deductible
    deductible_fy_label: str | None
    basis: float                         # taxable value if known, else the gross amount
    basis_includes_gst: bool
    within_limit_amount: float
    late_same_fy_amount: float
    deferred_amount: float
    at_risk_amount: float
    lost_amount: float
    cure_by: date | None                 # 31 March of the incurred FY while it can still be cured
    note: str


def exposure_43bh(inv: Invoice, pos: StatutoryPosition, as_of: date) -> Exposure43B:
    incurred_fy = fy_of(inv.invoice_date)
    basis = inv.taxable_value if inv.taxable_value else inv.amount
    includes_gst = not inv.taxable_value
    scale = basis / inv.amount
    labels = (incurred_fy, fy_label(incurred_fy))

    def na(note: str) -> Exposure43B:
        return Exposure43B("not_applicable", *labels, None, None, round2(basis), includes_gst, 0, 0, 0, 0, 0, None, note)

    if not pos.applicable:
        return na(pos.reason or "Not applicable.")
    if incurred_fy < config.IT_43BH_FIRST_FY:
        return na(f"s.43B(h) applies from {fy_label(config.IT_43BH_FIRST_FY)}; this invoice is earlier.")

    within = late_same = deferred = 0.0
    deductible_fy: int | None = None
    remaining = inv.amount
    for p in inv.payments:
        if p.date > as_of:
            break
        tranche = min(p.amount, remaining)
        remaining -= tranche
        if p.date <= pos.deadline:
            within += tranche
        elif fy_of(p.date) == incurred_fy:
            late_same += tranche
        else:
            deferred += tranche
            deductible_fy = max(deductible_fy or 0, fy_of(p.date))
        if remaining <= SETTLED_TOLERANCE:
            break
    open_balance = remaining if remaining > SETTLED_TOLERANCE else 0.0

    at_risk = lost = 0.0
    cure_by: date | None = None
    if open_balance and as_of > pos.deadline:
        if as_of <= fy_end(incurred_fy):
            at_risk, cure_by = open_balance, fy_end(incurred_fy)
        else:
            lost = open_balance

    statuses: list[str] = []
    if within or (open_balance and not at_risk and not lost):
        statuses.append("within_limit")   # open but not yet past the limit counts as fine for now
    if late_same:
        statuses.append("paid_late_same_fy")
    if at_risk:
        statuses.append("at_risk_open")
    if deferred:
        statuses.append("deferred")
    if lost:
        statuses.append("lost_for_fy_open")
    status = max(statuses, key=lambda s: _SEVERITY[s]) if statuses else "within_limit"

    notes = {
        "within_limit": "Paid within the s.15 limit; deductible for the buyer in the year incurred.",
        "paid_late_same_fy": "Paid after the limit but within the same financial year; the buyer keeps the deduction, s.16 interest still applies.",
        "at_risk_open": f"Unpaid past the limit. If still unpaid on {cure_by.isoformat() if cure_by else '31 March'}, the buyer loses this deduction for {labels[1]}.",
        "deferred": f"Paid in a later year; the buyer can deduct this amount only in {fy_label(deductible_fy) if deductible_fy else 'the year of payment'}.",
        "lost_for_fy_open": f"Unpaid at the end of {labels[1]}; the buyer's deduction moves to whichever year it finally pays.",
    }
    return Exposure43B(
        status=status,  # type: ignore[arg-type]
        incurred_fy=incurred_fy,
        incurred_fy_label=labels[1],
        deductible_fy=deductible_fy,
        deductible_fy_label=fy_label(deductible_fy) if deductible_fy else None,
        basis=round2(basis),
        basis_includes_gst=includes_gst,
        within_limit_amount=round2(within * scale),
        late_same_fy_amount=round2(late_same * scale),
        deferred_amount=round2(deferred * scale),
        at_risk_amount=round2(at_risk * scale),
        lost_amount=round2(lost * scale),
        cure_by=cure_by,
        note=notes[status],
    )

"""Whole-ledger view: KPIs for the overview page, aging, concentration."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .. import config
from ..ledger.model import Invoice
from ..money import round2
from ..statutory.msmed import StatutoryPosition
from ..statutory.tax_43bh import Exposure43B
from .buyers import Bucket, BuyerMetrics, bucketise


@dataclass
class Overview:
    as_of: date
    invoices: int
    buyers: int
    billed: float
    collected: float
    outstanding: float                 # cash tied up
    overdue: float                     # past contractual due
    overdue_beyond_45: float           # past the MSMED deadline
    open_within_terms: float
    interest_accrued: float            # s.16 claim across the ledger (open + settled late)
    interest_per_day: float            # accruing today on open breached balances
    tax_deferred: float                # 43B(h): amounts buyers can no longer deduct in the year incurred
    tax_at_risk: float
    tax_illustrative_effect: float     # deferred x illustrative corporate rate
    cost_of_delay: float
    cost_of_terms: float
    dso_weighted: float | None
    aging: list[Bucket]                # open balances by days outstanding
    hhi: float                         # Herfindahl index of billing by buyer, 0..1
    top_buyer_share: float
    statutory_applicable: bool
    statutory_reason: str | None
    worst_buyers: list[str]            # slugs, by cost of delay


def overview(invoices: list[Invoice], buyers: list[BuyerMetrics], positions: dict[str, StatutoryPosition],
             tax: dict[str, Exposure43B], as_of: date, bank_rate_pct: float) -> Overview:
    billed = sum(i.amount for i in invoices)
    rate_pa = config.MSMED_INTEREST_MULTIPLIER * bank_rate_pct / 100
    per_day = within_terms = 0.0
    open_pairs: list[tuple[int, float]] = []
    for inv in invoices:
        pos = positions[inv.id]
        bal = inv.outstanding(as_of)
        if bal <= 0.5:
            continue
        open_pairs.append(((as_of - inv.invoice_date).days, bal))
        due = pos.contractual_due or pos.deadline
        if as_of <= due:
            within_terms += bal
        if pos.applicable and as_of > pos.deadline:
            per_day += (bal + pos.interest_accrued) * rate_pa / 365
    shares = [b.billed / billed for b in buyers] if billed else []
    deferred = sum(t.deferred_amount + t.lost_amount for t in tax.values())
    at_risk = sum(t.at_risk_amount for t in tax.values())
    pairs = [(b.dso_weighted, b.collected) for b in buyers if b.dso_weighted is not None and b.collected]
    dso = sum(d * a for d, a in pairs) / sum(a for _, a in pairs) if pairs else None
    first_pos = next(iter(positions.values()), None)
    return Overview(
        as_of=as_of, invoices=len(invoices), buyers=len(buyers),
        billed=round2(billed), collected=round2(sum(b.collected for b in buyers)),
        outstanding=round2(sum(b.outstanding for b in buyers)),
        overdue=round2(sum(b.overdue for b in buyers)), overdue_beyond_45=round2(sum(b.overdue_beyond_45 for b in buyers)),
        open_within_terms=round2(within_terms),
        interest_accrued=round2(sum(b.interest_claim for b in buyers)), interest_per_day=round2(per_day),
        tax_deferred=round2(deferred), tax_at_risk=round2(at_risk),
        tax_illustrative_effect=round2(deferred * config.ILLUSTRATIVE_CORPORATE_TAX_RATE),
        cost_of_delay=round2(sum(b.cost_of_delay for b in buyers)), cost_of_terms=round2(sum(b.cost_of_terms for b in buyers)),
        dso_weighted=round(dso, 1) if dso is not None else None,
        aging=bucketise(open_pairs), hhi=round(sum(s * s for s in shares), 4),
        top_buyer_share=round(max(shares), 4) if shares else 0.0,
        statutory_applicable=bool(first_pos and first_pos.applicable),
        statutory_reason=first_pos.reason if first_pos else None,
        worst_buyers=[b.slug for b in sorted(buyers, key=lambda b: -b.cost_of_delay)[:5]],
    )

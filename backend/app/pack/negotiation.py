"""Assemble the one-page negotiation pack for a buyer from the computed analytics."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .. import config
from ..analytics.buyers import BuyerMetrics
from ..analytics.simulate import breakeven_discount
from ..errors import AppError
from ..ledger.model import Invoice, SupplierProfile
from ..money import inr, round2
from ..statutory.msmed import StatutoryPosition
from ..statutory.tax_43bh import Exposure43B
from .writer import get_writer


@dataclass
class Section:
    heading: str
    body: str
    kind: str = "text"
    rows: list[list[str]] = field(default_factory=list)


@dataclass
class Pack:
    title: str
    buyer: str
    supplier: str
    as_of: date
    sections: list[Section]
    cover_note: str
    disclaimer: str
    markdown: str
    writer: str


def _money(x: float) -> str:
    return f"₹{inr(x)}"


def build_pack(buyer: BuyerMetrics, invoices: list[Invoice], positions: dict[str, StatutoryPosition],
               tax: dict[str, Exposure43B], supplier: SupplierProfile, as_of: date, borrowing_rate: float,
               *, terms_days: int, early_pay_days: int, discount_pct: float | None, offer_treds: bool) -> Pack:
    if terms_days > config.MSMED_MAX_DAYS:
        raise AppError("INVALID_PROPOSAL", f"Proposed terms cannot exceed {config.MSMED_MAX_DAYS} days.")
    rows = [i for i in invoices if i.buyer == buyer.buyer]
    if not rows:
        raise AppError("UNKNOWN_BUYER", f"No invoices for '{buyer.buyer}'.")
    writer = get_writer()
    first, last = min(i.invoice_date for i in rows), max(i.invoice_date for i in rows)
    months = max(1, (last.year - first.year) * 12 + last.month - first.month + 1)
    typical = buyer.dso_weighted or float(buyer.typical_terms_days or config.MSMED_MAX_DAYS)
    accel = max(0, round(typical) - early_pay_days)
    breakeven = breakeven_discount(borrowing_rate, accel)
    if discount_pct is None:
        discount_pct = round(100 * breakeven * config.DISCOUNT_SHARE_OFFERED, 2)
    if discount_pct > 100 * breakeven + 1e-9:
        raise AppError("INVALID_PROPOSAL", f"A {discount_pct:.2f}% discount costs more than borrowing; the break-even is {100 * breakeven:.2f}%.")
    terms_text = f"{buyer.typical_terms_days} days" if buyer.typical_terms_days is not None else "no written terms (15 days under the Act)"
    supplier_name = supplier.name or "the supplier"
    facts = dict(
        buyer=buyer.buyer, supplier=supplier_name, months=months, invoices=buyer.invoices, dso=typical, terms_text=terms_text,
        cost_of_delay=buyer.cost_of_delay * 12 / months, proposed_terms=terms_days, discount_pct=discount_pct if discount_pct > 0 else None,
        early_days=early_pay_days, offer_treds=offer_treds, category=supplier.udyam_category, billed=buyer.billed,
        first_invoice=first.strftime("%d %b %Y"), last_invoice=last.strftime("%d %b %Y"),
    )
    applicable = any(positions[i.id].applicable for i in rows)
    breached = [i for i in rows if positions[i.id].breached]
    open_breached = [i for i in breached if not i.settled_on(as_of)]
    interest = round2(sum(positions[i.id].interest_claim if hasattr(positions[i.id], "interest_claim") else positions[i.id].interest_accrued for i in rows))
    deferred = round2(sum(tax[i.id].deferred_amount + tax[i.id].lost_amount for i in rows))
    at_risk = round2(sum(tax[i.id].at_risk_amount for i in rows))

    sections: list[Section] = [
        Section("Our relationship", writer.opening(facts)),
        Section("How payments have actually run", "", "table", [
            ["Invoices", str(buyer.invoices)],
            ["Billed", _money(buyer.billed)],
            ["Agreed terms", terms_text],
            ["Average days to payment (amount-weighted)", f"{typical:.0f} days"],
            ["Paid after the agreed date", f"{100 * buyer.late_share:.0f}% of settled invoices"],
            ["Paid after 45 days from acceptance", f"{100 * buyer.breach_share:.0f}% of invoices"],
            ["Outstanding today", _money(buyer.outstanding) + (f" ({_money(buyer.overdue_beyond_45)} past 45 days)" if buyer.overdue_beyond_45 else "")],
            ["Working-capital cost of the delay to us", f"{_money(buyer.cost_of_delay)} over {months} months at {100 * borrowing_rate:.0f}%"],
        ]),
    ]
    if applicable:
        body = (
            f"Under s.15 of the MSMED Act 2006 the period agreed for payment to a micro or small enterprise cannot exceed 45 days from "
            f"the day of acceptance. Under s.16 the Act provides for compound interest with monthly rests at three times the RBI bank rate "
            f"on amounts paid after that period, and under s.23 that interest is not deductible for the buyer. "
            f"On the invoices in this summary, {len(breached)} were paid after the 45-day period"
            + (f" and {len(open_breached)} remain open past it" if open_breached else "")
            + f". The interest the Act provides for, computed at {positions[rows[0].id].interest_rate_pa_pct:.1f}% per year to {as_of.strftime('%d %b %Y')}, comes to {_money(interest)}."
        )
        if deferred or at_risk:
            body += (
                f"\n\nUnder s.43B(h) of the Income-tax Act, amounts owed to a micro or small enterprise and paid after the s.15 period are deductible "
                f"for the buyer only in the year of payment. On these invoices, {_money(deferred)} has moved to a later year"
                + (f" and {_money(at_risk)} is at risk of doing so if it stays unpaid at 31 March" if at_risk else "")
                + "."
            )
        sections.append(Section("The position under the Act", body))
    else:
        sections.append(Section("The position under the Act", "The delayed-payment provisions of the MSMED Act are not applied in this summary: "
                                + (positions[rows[0].id].reason or "the supplier is outside the covered categories.")))
    proposal_rows = [
        ["Payment terms", f"{terms_days} days from acceptance, from the next order"],
    ]
    if discount_pct and discount_pct > 0:
        proposal_rows.append(["Early-payment option", f"{discount_pct:.2f}% off any invoice paid within {early_pay_days} days"])
    if offer_treds:
        proposal_rows.append(["TReDS", "Invoices accepted on RXIL / M1xchange / Invoicemart can be discounted by us at no cost to you"])
    proposal_rows.append(["Acceptance", "Please confirm acceptance or raise any objection within 15 days of delivery so that the clock is clear for both sides"])
    sections.append(Section("What we propose", "", "table", proposal_rows))
    sections.append(Section("In closing", writer.closing(facts)))

    cover = writer.cover_note(facts)
    md = [f"# Payment terms proposal: {supplier_name} to {buyer.buyer}", f"_Prepared {as_of.strftime('%d %b %Y')}_", ""]
    for s in sections:
        md.append(f"## {s.heading}")
        if s.kind == "table":
            md += ["| | |", "|---|---|"] + [f"| {a} | {b} |" for a, b in s.rows]
        else:
            md.append(s.body)
        md.append("")
    md += ["---", "", "## Cover note", "", cover, "", "---", "", f"_{config.DISCLAIMER}_", "",
           "Sources: " + "; ".join(f"{c['title']} ({c['source']})" for k, c in config.CITATIONS.items() if k in ("msmed_s15", "msmed_s16", "msmed_s23", "it_43bh", "samadhaan"))]
    return Pack(
        title=f"Payment terms proposal: {buyer.buyer}", buyer=buyer.buyer, supplier=supplier_name, as_of=as_of,
        sections=sections, cover_note=cover, disclaimer=config.DISCLAIMER, markdown="\n".join(md), writer=writer.name,
    )

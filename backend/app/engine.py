"""Glue between the API schemas and the pure engines: build the ledger, run every analysis once, shape the output."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date

from . import config
from .analytics.buyers import BuyerMetrics, buyer_metrics, group_by_buyer, slugify
from .analytics.portfolio import overview
from .errors import AppError
from .ledger.model import Invoice, Payment, SupplierProfile, normalise
from .schemas import InvoiceIn, SettingsIn
from .statutory.msmed import StatutoryPosition, statutory_position
from .statutory.tax_43bh import Exposure43B, exposure_43bh
from .dates import fy_label


def to_invoices(items: list[InvoiceIn]) -> list[Invoice]:
    if not items:
        raise AppError("EMPTY_LEDGER", "Add some invoices first: import a ledger, parse an invoice, or load the demo.")
    out: list[Invoice] = []
    seen: set[str] = set()
    for it in items:
        inv = Invoice(
            id=it.id, buyer=it.buyer, invoice_no=it.invoice_no, invoice_date=it.invoice_date, amount=it.amount,
            buyer_gstin=it.buyer_gstin, delivery_date=it.delivery_date, acceptance_date=it.acceptance_date,
            terms_days=it.terms_days, due_date=it.due_date, taxable_value=it.taxable_value,
            payments=[Payment(p.date, p.amount) for p in it.payments], po_no=it.po_no, source=it.source,
        )
        inv = normalise(inv)
        if inv.id in seen:
            continue
        seen.add(inv.id)
        out.append(inv)
    return out


def to_supplier(s) -> SupplierProfile:
    return SupplierProfile(name=s.name, gstin=s.gstin, udyam_category=s.udyam_category, udyam_from=s.udyam_from, is_trader=s.is_trader)



class Analysis:
    def __init__(self, items: list[InvoiceIn], settings: SettingsIn):
        self.settings = settings
        self.invoices = to_invoices(items)
        self.supplier = to_supplier(settings.supplier)
        self.as_of = settings.as_of or date.today()
        self.borrowing_rate = settings.borrowing_rate_pct / 100
        self.positions: dict[str, StatutoryPosition] = {
            i.id: statutory_position(i, self.as_of, settings.bank_rate_pct, self.supplier) for i in self.invoices
        }
        self.tax: dict[str, Exposure43B] = {i.id: exposure_43bh(i, self.positions[i.id], self.as_of) for i in self.invoices}
        total = sum(i.amount for i in self.invoices)
        self.groups = group_by_buyer(self.invoices)
        self.buyers: list[BuyerMetrics] = sorted(
            (buyer_metrics(b, rows, self.positions, self.as_of, self.borrowing_rate, total) for b, rows in self.groups.items()),
            key=lambda m: -m.cost_of_delay,
        )
        self.overview = overview(self.invoices, self.buyers, self.positions, self.tax, self.as_of, settings.bank_rate_pct)
        self.warnings: list[str] = []
        future = [i for i in self.invoices if i.invoice_date > self.as_of]
        if future:
            self.warnings.append(f"{len(future)} invoice(s) are dated after the as-of date and are treated as not yet due.")
        if any(self.positions[i.id].terms_exceed_cap for i in self.invoices):
            self.warnings.append("Some invoices carry agreed terms beyond 45 days; the Act caps the period at 45 days, so the statutory deadline is earlier than the contractual due date.")
        if any(i.taxable_value is None for i in self.invoices) and self.overview.statutory_applicable:
            self.warnings.append("Some invoices have no taxable value; 43B(h) amounts for those use the gross (GST-inclusive) amount.")

    def find_buyer(self, name_or_slug: str) -> BuyerMetrics:
        key = name_or_slug.strip().lower()
        for b in self.buyers:
            if b.buyer.lower() == key or b.slug == slugify(name_or_slug):
                return b
        raise AppError("UNKNOWN_BUYER", f"No buyer named '{name_or_slug}' in the ledger.")

    def typical_days(self, buyer: str | None = None) -> float:
        pool = [self.find_buyer(buyer)] if buyer else self.buyers
        pairs = [(b.dso_weighted, b.collected) for b in pool if b.dso_weighted is not None and b.collected]
        if pairs:
            return sum(d * a for d, a in pairs) / sum(a for _, a in pairs)
        terms = [b.typical_terms_days for b in pool if b.typical_terms_days]
        return float(sum(terms) / len(terms)) if terms else float(config.MSMED_MAX_DAYS)

    # ---- output shaping ----------------------------------------------------
    def invoice_rows(self) -> list[dict]:
        out = []
        for inv in self.invoices:
            pos = self.positions[inv.id]
            settled = inv.settled_on(self.as_of)
            due = pos.contractual_due or pos.deadline
            if settled:
                status = "settled_late" if settled > due or pos.late_days > 0 else "settled"
            elif pos.late_days > 0:
                status = "breach"
            elif self.as_of > due:
                status = "overdue"
            else:
                status = "open"
            out.append({
                "id": inv.id, "buyer": inv.buyer, "buyer_slug": slugify(inv.buyer), "invoice_no": inv.invoice_no,
                "invoice_date": inv.invoice_date, "amount": inv.amount, "paid": round(inv.paid_until(self.as_of), 2),
                "outstanding": round(inv.outstanding(self.as_of), 2), "status": status,
                "days_to_pay": (settled - inv.invoice_date).days if settled else None,
                "days_outstanding": max(0, (self.as_of - inv.invoice_date).days),
                "statutory": asdict(pos), "tax": asdict(self.tax[inv.id]),
            })
        return out

    def buyer_rows(self) -> list[dict]:
        out = []
        for b in self.buyers:
            by_fy: dict[int, dict] = {}
            for inv in self.groups[b.buyer]:
                t = self.tax[inv.id]
                row = by_fy.setdefault(t.incurred_fy, {"fy": t.incurred_fy_label, "billed": 0.0, "within_limit": 0.0, "late_same_fy": 0.0, "deferred": 0.0, "at_risk": 0.0})
                row["billed"] += inv.amount
                row["within_limit"] += t.within_limit_amount
                row["late_same_fy"] += t.late_same_fy_amount
                row["deferred"] += t.deferred_amount + t.lost_amount
                row["at_risk"] += t.at_risk_amount
            d = asdict(b)
            d["tax_by_fy"] = [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in by_fy[fy].items()} for fy in sorted(by_fy)]
            out.append(d)
        return out

    def rules(self) -> dict:
        return rules_payload(self.settings.bank_rate_pct)


def rules_payload(bank_rate_pct: float | None = None) -> dict:
    rate = bank_rate_pct if bank_rate_pct is not None else config.RBI_BANK_RATE_PCT
    return {
        "msmed_max_days": config.MSMED_MAX_DAYS,
        "msmed_default_days": config.MSMED_DEFAULT_DAYS,
        "interest_multiplier": config.MSMED_INTEREST_MULTIPLIER,
        "bank_rate_pct": rate,
        "bank_rate_as_of": config.RBI_BANK_RATE_AS_OF,
        "interest_rate_pa_pct": round(config.MSMED_INTEREST_MULTIPLIER * rate, 4),
        "compounding": config.COMPOUNDING_CONVENTION,
        "covered_categories": list(config.COVERED_CATEGORIES),
        "it_43bh_first_fy": fy_label(config.IT_43BH_FIRST_FY),
        "illustrative_tax_rate_pct": round(100 * config.ILLUSTRATIVE_CORPORATE_TAX_RATE, 3),
        "treds_settlement_days": config.TREDS_SETTLEMENT_DAYS,
        "discount_share_offered": config.DISCOUNT_SHARE_OFFERED,
        "buckets": [f"{lo}-{hi}" if hi is not None else f"{lo}+" for lo, hi in config.DSO_BUCKETS],
        "citations": config.CITATIONS,
        "disclaimer": config.DISCLAIMER,
    }

"""A deterministic synthetic ledger: one micro supplier, six buyers with distinct payment habits."""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

from ..dates import add_months
from .model import Invoice, Payment, SupplierProfile, make_id, normalise

SEED = 20240601
AS_OF = date(2025, 9, 30)
START = date(2024, 4, 1)          # 18 months of history
MONTHS = 18
SUPPLIER = SupplierProfile(name="Vardhan Precision Components", gstin="27AAFCV2449K1ZY", udyam_category="micro",
                           udyam_from=date(2021, 7, 1), is_trader=False)


@dataclass(frozen=True)
class Persona:
    buyer: str
    gstin: str
    terms: int | None
    per_month: tuple[int, int]
    amount: tuple[int, int]
    note: str


PERSONAS = [
    Persona("Ashoka Steelworks Ltd", "27AADCA1234F1Z7", 30, (2, 3), (80_000, 240_000), "Pays around day 28 on 30-day terms."),
    Persona("Meridian Auto Components Pvt Ltd", "27AAACM5678G1Z8", 60, (2, 4), (150_000, 600_000), "60-day terms, actually pays near day 78; two invoices open past 90 days."),
    Persona("Trident Consumer Goods Ltd", "24AABCT9012H1ZK", 45, (1, 3), (60_000, 300_000), "Was paying at ~80 days, now ~38: improving."),
    Persona("Kaveri Infra Projects Ltd", "29AAACK3456J1ZB", 45, (1, 2), (400_000, 1_400_000), "Largest buyer; paid ~35 days, slipped to ~85 from January 2025; four invoices open."),
    Persona("Nilgiri Retail Chain Pvt Ltd", "33AAACN7890L1Z1", 30, (2, 3), (40_000, 180_000), "Pays 60-70% around day 40, the rest at 95-130 days or not yet."),
    Persona("Sharma Traders", "07AAAPS1122M1ZT", None, (1, 2), (15_000, 60_000), "No written terms (15-day statutory limit); pays around day 18."),
]


def _rnd_amount(rng: random.Random, lo: int, hi: int) -> float:
    return float(round(rng.uniform(lo, hi) / 100) * 100)


def _pay(inv: Invoice, days: int, amount: float | None = None) -> None:
    d = inv.invoice_date + timedelta(days=max(1, days))
    if d <= AS_OF:
        inv.payments.append(Payment(d, amount if amount is not None else inv.amount - inv.paid_amount))


def demo_ledger() -> list[Invoice]:
    rng = random.Random(SEED)
    out: list[Invoice] = []
    counters = {p.buyer: 0 for p in PERSONAS}
    for m in range(MONTHS):
        month_start = add_months(START, m)
        for p in PERSONAS:
            for _ in range(rng.randint(*p.per_month)):
                counters[p.buyer] += 1
                inv_date = month_start + timedelta(days=rng.randint(0, 27))
                if inv_date > AS_OF:
                    continue
                amount = _rnd_amount(rng, *p.amount)
                prefix = "VPC"
                inv = Invoice(id="", buyer=p.buyer, buyer_gstin=p.gstin, invoice_no=f"{prefix}/{inv_date.strftime('%y%m')}/{counters[p.buyer]:03d}",
                              invoice_date=inv_date, amount=amount, terms_days=p.terms, delivery_date=inv_date + timedelta(days=rng.randint(0, 3)),
                              taxable_value=round(amount / 1.18, 2), po_no=f"PO-{rng.randint(10000, 99999)}", source="demo")
                age = (AS_OF - inv_date).days
                if p.buyer.startswith("Ashoka"):
                    _pay(inv, rng.randint(24, 32))
                elif p.buyer.startswith("Meridian"):
                    _pay(inv, rng.randint(68, 90))
                elif p.buyer.startswith("Trident"):
                    base = 82 - int(44 * m / (MONTHS - 1))      # 82 -> 38 days over the window
                    _pay(inv, max(20, base + rng.randint(-5, 5)))
                elif p.buyer.startswith("Kaveri"):
                    days = rng.randint(30, 40) if m < 9 else rng.randint(78, 95)
                    _pay(inv, days)
                elif p.buyer.startswith("Nilgiri"):
                    share = rng.uniform(0.6, 0.7)
                    _pay(inv, rng.randint(36, 44), round(amount * share, 2))
                    if rng.random() < 0.85 or age > 150:
                        _pay(inv, rng.randint(95, 130))
                else:  # Sharma
                    _pay(inv, rng.randint(14, 22))
                inv.id = make_id(inv.buyer, inv.invoice_no, inv.invoice_date)
                out.append(normalise(inv))
    # Make sure the headline open invoices exist regardless of random draws
    meridian_open = [i for i in out if i.buyer.startswith("Meridian") and not i.settled_on(AS_OF) and (AS_OF - i.invoice_date).days > 90]
    if len(meridian_open) < 2:
        for i in sorted((i for i in out if i.buyer.startswith("Meridian") and 90 < (AS_OF - i.invoice_date).days < 150), key=lambda i: i.invoice_date)[: 2 - len(meridian_open)]:
            i.payments.clear()
    kaveri_open = [i for i in out if i.buyer.startswith("Kaveri") and not i.settled_on(AS_OF)]
    if len(kaveri_open) < 4:
        for i in sorted((i for i in out if i.buyer.startswith("Kaveri") and i.settled_on(AS_OF) and (AS_OF - i.invoice_date).days < 120),
                        key=lambda i: -i.invoice_date.toordinal())[: 4 - len(kaveri_open)]:
            i.payments.clear()
    out.sort(key=lambda i: (i.invoice_date, i.buyer))
    return out


def demo_settings() -> dict:
    return {
        "as_of": AS_OF.isoformat(),
        "bank_rate_pct": 5.5,
        "borrowing_rate_pct": 20.0,
        "treds_rate_pct": 9.0,
        "payables_days": 30,
        "cost_ratio": 0.7,
        "supplier": {
            "name": SUPPLIER.name, "gstin": SUPPLIER.gstin, "udyam_category": SUPPLIER.udyam_category,
            "udyam_from": SUPPLIER.udyam_from.isoformat() if SUPPLIER.udyam_from else None, "is_trader": SUPPLIER.is_trader,
        },
    }


def demo_personas() -> list[dict]:
    return [{"buyer": p.buyer, "terms_days": p.terms, "note": p.note} for p in PERSONAS]

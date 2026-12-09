from datetime import date

import pytest

from app.analytics.buyers import buyer_metrics, group_by_buyer
from app.analytics.portfolio import overview
from app.ledger.model import Invoice, Payment, SupplierProfile, normalise
from app.statutory.msmed import statutory_position
from app.statutory.tax_43bh import exposure_43bh

AS_OF = date(2025, 9, 30)
MICRO = SupplierProfile()


def inv(no, d, amount, paid=None, terms=45, buyer="Meridian", **kw):
    payments = [Payment(date.fromisoformat(pd), pa) for pd, pa in (paid or [])]
    return normalise(Invoice(id="", buyer=buyer, invoice_no=no, invoice_date=date.fromisoformat(d), amount=amount,
                             terms_days=terms, payments=payments, **kw))


def metrics(invoices, rate=0.20):
    pos = {i.id: statutory_position(i, AS_OF, 5.5, MICRO) for i in invoices}
    total = sum(i.amount for i in invoices)
    return {b: buyer_metrics(b, rows, pos, AS_OF, rate, total) for b, rows in group_by_buyer(invoices).items()}, pos


def test_weighted_dso_and_late_share():
    rows = [inv("1", "2025-01-01", 100000, [("2025-02-10", 100000)]),      # 40 days, on time
            inv("2", "2025-01-01", 300000, [("2025-03-02", 300000)])]      # 60 days, 15 late
    m = metrics(rows)[0]["Meridian"]
    assert m.dso_weighted == pytest.approx((40 * 100000 + 60 * 300000) / 400000, abs=0.05)
    assert m.dso_median == 50
    assert m.late_share == 0.5 and m.breach_share == 0.5
    assert m.avg_delay_vs_terms == 7.5
    assert m.cost_of_delay == pytest.approx(300000 * 0.20 * 15 / 365, abs=0.01)
    assert m.cost_of_terms == m.cost_of_delay   # terms == 45
    assert sum(b.count for b in m.distribution) == 2


def test_cost_of_terms_when_terms_exceed_cap():
    rows = [inv("1", "2025-01-01", 100000, [("2025-03-02", 100000)], terms=60)]   # on terms, 15 past the cap
    m = metrics(rows)[0]["Meridian"]
    assert m.cost_of_delay == 0
    assert m.cost_of_terms == pytest.approx(100000 * 0.2 * 15 / 365, abs=0.01)
    assert m.terms_exceed_cap and m.typical_terms_days == 60


def test_open_balances_overdue_and_shares():
    rows = [inv("1", "2025-08-01", 50000), inv("2", "2025-09-20", 70000),
            inv("3", "2025-07-01", 10000, [("2025-07-20", 4000), ("2025-08-15", 6000)])]
    m = metrics(rows)[0]["Meridian"]
    assert m.open == 2 and m.outstanding == 120000 and m.overdue == 50000 and m.overdue_beyond_45 == 50000
    assert m.partial_share == pytest.approx(1 / 3, abs=1e-4)
    assert m.persona == "partial payer"


def test_trend_direction():
    rows = []
    for k in range(12):
        d = date(2024, k + 1, 1)
        pay = date.fromordinal(d.toordinal() + (80 if k < 6 else 35))
        rows.append(inv(str(k), d.isoformat(), 10000, [(pay.isoformat(), 10000)], buyer="Trident"))
    m = metrics(rows)[0]["Trident"]
    assert m.trend_direction == "improving" and m.persona == "improving"
    assert len(m.trend) == 12
    assert metrics(rows[:3])[0]["Trident"].trend_direction == "insufficient"
    rev = [inv(str(k), r.invoice_date.isoformat(), 10000,
               [(date.fromordinal(r.invoice_date.toordinal() + (35 if k < 6 else 80)).isoformat(), 10000)], buyer="K")
           for k, r in enumerate(rows)]
    assert metrics(rev)[0]["K"].trend_direction == "deteriorating"


def test_personas():
    prompt = [inv(str(k), f"2025-0{k+1}-01", 10000, [(f"2025-0{k+2}-10", 10000)], terms=45) for k in range(4)]
    assert metrics(prompt)[0]["Meridian"].persona == "prompt"
    chronic = [inv(str(k), f"2025-0{k+1}-01", 10000, [(f"2025-0{k+4}-01", 10000)], terms=45) for k in range(4)]
    assert metrics(chronic)[0]["Meridian"].persona == "chronic late payer"
    assert metrics([inv("1", "2025-09-01", 100)])[0]["Meridian"].persona == "unproven"


def test_overview_aggregates():
    rows = [inv("1", "2025-01-01", 100000, [("2025-02-10", 100000)], buyer="A"),
            inv("2", "2025-06-01", 300000, buyer="B"),
            inv("3", "2025-09-25", 50000, buyer="B")]
    bm, pos = metrics(rows)
    tax = {i.id: exposure_43bh(i, pos[i.id], AS_OF) for i in rows}
    ov = overview(rows, list(bm.values()), pos, tax, AS_OF, 5.5)
    assert ov.billed == 450000 and ov.collected == 100000 and ov.outstanding == 350000
    assert ov.overdue == 300000 and ov.open_within_terms == 50000
    assert ov.top_buyer_share == pytest.approx(350000 / 450000, abs=1e-4)
    assert ov.hhi == pytest.approx((100 / 450) ** 2 + (350 / 450) ** 2, abs=1e-4)
    assert ov.interest_accrued > 0 and ov.interest_per_day > 0
    assert ov.tax_at_risk == 300000 and ov.worst_buyers[0] == "b"
    assert sum(b.amount for b in ov.aging) == 350000
    assert ov.statutory_applicable is True

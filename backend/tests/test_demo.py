from datetime import date

from app.analytics.buyers import buyer_metrics, group_by_buyer
from app.ledger.demo import AS_OF, SUPPLIER, demo_ledger, demo_personas, demo_settings
from app.parsing.invoice import gstin_valid
from app.statutory.msmed import statutory_position


def test_demo_invariants():
    a, b = demo_ledger(), demo_ledger()
    assert [(i.id, i.amount, [(p.date, p.amount) for p in i.payments]) for i in a] == \
           [(i.id, i.amount, [(p.date, p.amount) for p in i.payments]) for i in b]
    assert 150 <= len(a) <= 300
    assert len({i.buyer for i in a}) == 6 and len({i.id for i in a}) == len(a)
    for i in a:
        assert all(p.date >= i.invoice_date for p in i.payments) and i.paid_amount <= i.amount + 0.01
        assert i.buyer_gstin and gstin_valid(i.buyer_gstin), i.buyer_gstin
    open_share = sum(1 for i in a if not i.settled_on(AS_OF)) / len(a)
    assert open_share >= 0.08
    assert date(2024, 4, 1) <= min(i.invoice_date for i in a) and max(i.invoice_date for i in a) <= AS_OF


def test_demo_buyer_behaviour():
    rows = demo_ledger()
    pos = {i.id: statutory_position(i, AS_OF, 5.5, SUPPLIER) for i in rows}
    total = sum(i.amount for i in rows)
    m = {b: buyer_metrics(b, g, pos, AS_OF, 0.2, total) for b, g in group_by_buyer(rows).items()}
    ashoka = next(v for k, v in m.items() if k.startswith("Ashoka"))
    meridian = next(v for k, v in m.items() if k.startswith("Meridian"))
    trident = next(v for k, v in m.items() if k.startswith("Trident"))
    kaveri = next(v for k, v in m.items() if k.startswith("Kaveri"))
    nilgiri = next(v for k, v in m.items() if k.startswith("Nilgiri"))
    sharma = next(v for k, v in m.items() if k.startswith("Sharma"))
    assert ashoka.dso_weighted < 35 and ashoka.persona.startswith("prompt")
    assert meridian.dso_weighted > 70 and sum(1 for i in group_by_buyer(rows)[meridian.buyer] if not i.settled_on(AS_OF) and (AS_OF - i.invoice_date).days > 90) >= 2
    assert trident.trend_direction == "improving"
    assert kaveri.trend_direction == "deteriorating" and kaveri.open >= 4
    assert kaveri.concentration_share == max(b.concentration_share for b in m.values())
    assert nilgiri.partial_share > 0.5 and nilgiri.persona == "partial payer"
    assert sharma.typical_terms_days is None and sharma.dso_weighted < 25


def test_demo_settings_and_personas():
    s = demo_settings()
    assert s["as_of"] == "2025-09-30" and s["supplier"]["udyam_category"] == "micro"
    assert len(demo_personas()) == 6

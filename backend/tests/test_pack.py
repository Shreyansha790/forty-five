import pytest

from app import config
from app.analytics.simulate import breakeven_discount
from app.engine import Analysis
from app.errors import AppError
from app.ledger.demo import demo_ledger, demo_settings
from app.pack.negotiation import build_pack
from app.schemas import InvoiceIn, SettingsIn


@pytest.fixture(scope="module")
def analysis():
    items = [InvoiceIn(**{**i.__dict__, "payments": [p.__dict__ for p in i.payments]}) for i in demo_ledger()]
    return Analysis(items, SettingsIn(**demo_settings()))


def pack_for(analysis, buyer="Meridian Auto Components Pvt Ltd", **kw):
    b = analysis.find_buyer(buyer)
    args = dict(terms_days=45, early_pay_days=10, discount_pct=None, offer_treds=True)
    args.update(kw)
    return build_pack(b, analysis.invoices, analysis.positions, analysis.tax, analysis.supplier, analysis.as_of, analysis.borrowing_rate, **args)


def test_pack_content(analysis):
    p = pack_for(analysis)
    assert p.buyer.startswith("Meridian") and p.supplier == "Vardhan Precision Components"
    md = p.markdown.lower()
    for needle in ("s.15", "s.16", "s.23", "43b(h)", "samadhaan", config.DISCLAIMER.lower()[:40]):
        assert needle in md, needle
    for forbidden in ("you owe", "you must", "legal action", "we demand"):
        assert forbidden not in md
    assert any(s.kind == "table" and s.heading == "What we propose" for s in p.sections)


def test_default_discount_is_below_breakeven(analysis):
    p = pack_for(analysis)
    b = analysis.find_buyer("Meridian Auto Components Pvt Ltd")
    be = breakeven_discount(analysis.borrowing_rate, round(b.dso_weighted) - 10)
    row = next(r for s in p.sections if s.kind == "table" for r in s.rows if r[0] == "Early-payment option")
    offered = float(row[1].split("%")[0])
    assert offered == pytest.approx(100 * be * config.DISCOUNT_SHARE_OFFERED, abs=0.01) and offered < 100 * be


def test_invalid_proposals(analysis):
    with pytest.raises(AppError) as e:
        pack_for(analysis, terms_days=60)
    assert e.value.code == "INVALID_PROPOSAL"
    with pytest.raises(AppError) as e:
        pack_for(analysis, discount_pct=15)
    assert e.value.code == "INVALID_PROPOSAL"
    with pytest.raises(AppError) as e:
        analysis.find_buyer("Nobody Ltd")
    assert e.value.code == "UNKNOWN_BUYER"


def test_pack_without_statutory(analysis):
    s = SettingsIn(**{**demo_settings(), "supplier": {**demo_settings()["supplier"], "udyam_category": "medium"}})
    items = [InvoiceIn(**{**i.__dict__, "payments": [p.__dict__ for p in i.payments]}) for i in demo_ledger()]
    a = Analysis(items, s)
    p = pack_for(a)
    body = next(sec.body for sec in p.sections if sec.heading == "The position under the Act")
    assert "not applied" in body and "Medium" in body

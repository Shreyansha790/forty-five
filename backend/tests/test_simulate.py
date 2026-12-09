from datetime import date

import pytest

from app.analytics.simulate import (Scenario, annualised_discount_cost, breakeven_discount, breakeven_table,
                                    simulate, treds_charge)
from app.errors import AppError
from app.ledger.model import Invoice, Payment, normalise


def test_hand_values():
    assert annualised_discount_cost(0.02, 10, 60) * 100 == pytest.approx(14.90, abs=0.01)
    assert breakeven_discount(0.20, 50) * 100 == pytest.approx(2.67, abs=0.01)
    assert treds_charge(100000, 0.09, 60) == pytest.approx(1479.45, abs=0.01)
    assert breakeven_discount(0.2, 0) == 0
    with pytest.raises(AppError):
        annualised_discount_cost(0.02, 60, 60)


def one_invoice():
    return [normalise(Invoice(id="", buyer="M", invoice_no="1", invoice_date=date(2025, 1, 1), amount=100000,
                              terms_days=60, payments=[Payment(date(2025, 3, 2), 100000)]))]


KW = dict(as_of=date(2025, 3, 31), borrowing_rate=0.20, payables_days=30, cost_ratio=0.7, typical_days=60, horizon_days=0)


def test_single_invoice_gap_cost():
    # payable 70,000 at day 30, paid day 60: 30 days of 70,000 at 20% = 1,150.68
    base = simulate(one_invoice(), [], **KW)[0]
    assert base.kind == "baseline"
    assert base.financing_cost == pytest.approx(1150.68, abs=0.01)
    assert base.peak_gap == 70000 and base.days_in_deficit == 30
    assert base.series and all(p.gap >= 0 for p in base.series)


def test_terms_scenario_never_worse_than_baseline():
    res = simulate(one_invoice(), [Scenario("terms", "45 days", terms_days=45), Scenario("terms", terms_days=30)], **KW)
    assert res[1].total_cost <= res[0].total_cost and res[1].saving_vs_baseline >= 0
    assert res[1].financing_cost == pytest.approx(70000 * 0.2 * 15 / 365, abs=0.01)
    assert res[2].total_cost == 0   # paid the day the payable falls due


def test_early_pay_treds_loan():
    res = simulate(one_invoice(), [Scenario("early_pay", discount_pct=2, early_days=10, uptake=1.0),
                                   Scenario("treds", rate_pct=9), Scenario("loan", rate_pct=12)], **KW)
    early, treds, loan = res[1:]
    assert early.explicit_cost == 2000 and early.financing_cost == 0
    assert treds.explicit_cost == pytest.approx(treds_charge(100000, 0.09, 58), abs=0.01)
    assert treds.financing_cost == 0
    assert loan.financing_cost == pytest.approx(70000 * 0.12 * 30 / 365, abs=0.01)


@pytest.mark.parametrize("sc", [Scenario("terms", terms_days=0), Scenario("terms", terms_days=200),
                                Scenario("early_pay", discount_pct=101, early_days=10),
                                Scenario("early_pay", discount_pct=2, early_days=10, uptake=1.5),
                                Scenario("weird")])
def test_invalid_scenarios(sc):
    with pytest.raises(AppError) as e:
        simulate(one_invoice(), [sc], **KW)
    assert e.value.code == "INVALID_SCENARIO"


def test_too_many_scenarios_and_empty_ledger():
    with pytest.raises(AppError) as e:
        simulate(one_invoice(), [Scenario("terms", terms_days=45)] * 9, **KW)
    assert e.value.code == "INVALID_SCENARIO"
    with pytest.raises(AppError) as e:
        simulate([], [], **KW)
    assert e.value.code == "EMPTY_LEDGER"


def test_breakeven_table():
    rows = breakeven_table({"Meridian": 78.0, "Ashoka": 28.0}, 0.20)
    assert rows[0].accelerated_days == 68
    assert rows[0].offered_discount_pct == pytest.approx(rows[0].max_discount_pct * 0.8, abs=0.01)
    assert rows[1].accelerated_days == 18

"""Working-capital simulator: what the funding gap costs today and under alternative terms.

Model: every invoice creates a payable of amount x cost_ratio due payables_days after the invoice
date (the supplier's own input costs). Inflows are the actual payments (baseline) or the payments a
scenario would have produced. The daily cumulative gap = outflows - inflows; its positive part is
financed at the borrowing rate (or the loan rate in that scenario). Explicit costs (discount given,
TReDS charges) are added separately.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .. import config
from ..errors import AppError
from ..ledger.model import Invoice
from ..money import round2


@dataclass
class Scenario:
    kind: str                           # baseline | terms | early_pay | treds | loan
    label: str = ""
    terms_days: int | None = None       # terms: buyer pays on acceptance + N
    discount_pct: float | None = None   # early_pay: discount for paying early
    early_days: int | None = None       # early_pay: paid within N days of invoice
    uptake: float = 1.0                 # early_pay: share of billing that takes the discount
    rate_pct: float | None = None       # treds / loan rate p.a.


@dataclass
class SeriesPoint:
    day: date
    gap: float


@dataclass
class ScenarioResult:
    kind: str
    label: str
    peak_gap: float
    avg_gap: float
    days_in_deficit: int
    financing_cost: float
    explicit_cost: float
    total_cost: float
    annualised_pct: float              # total cost / billed in window, annualised
    saving_vs_baseline: float
    series: list[SeriesPoint] = field(default_factory=list)


@dataclass
class Breakeven:
    buyer: str
    typical_days: float
    accelerated_days: int
    max_discount_pct: float
    offered_discount_pct: float


def annualised_discount_cost(discount: float, early_days: int, net_days: int) -> float:
    """Annualised cost of giving `discount` (fraction) to be paid at early_days instead of net_days."""
    if net_days <= early_days:
        raise AppError("INVALID_SCENARIO", "Net days must exceed the early-payment days.")
    if not 0 <= discount < 1:
        raise AppError("INVALID_SCENARIO", "Discount must be between 0 and 100%.")
    return (discount / (1 - discount)) * 365 / (net_days - early_days)


def breakeven_discount(rate: float, accelerated_days: int) -> float:
    """Largest discount worth giving to be paid `accelerated_days` sooner when borrowing at `rate`."""
    if accelerated_days <= 0:
        return 0.0
    x = rate * accelerated_days / 365
    return x / (1 + x)


def treds_charge(amount: float, rate: float, days: int) -> float:
    return amount * rate * max(0, days) / 365


def _baseline_payments(inv: Invoice, as_of: date, typical_days: float) -> list[tuple[date, float]]:
    """Actual payments; an open balance is expected at acceptance + typical days, or tomorrow if that passed."""
    out = [(p.date, p.amount) for p in inv.payments if p.date <= as_of]
    open_bal = inv.outstanding(as_of)
    if open_bal > 0.5:
        expected = inv.acceptance_day + timedelta(days=round(typical_days))
        out.append((max(expected, as_of + timedelta(days=1)), open_bal))
    return out


def _validate(sc: Scenario) -> None:
    if sc.kind == "terms" and not (0 < (sc.terms_days or 0) <= 120):
        raise AppError("INVALID_SCENARIO", "Terms must be between 1 and 120 days.")
    if sc.kind == "early_pay":
        if not (0 < (sc.early_days or 0) < 120) or not (0 <= (sc.discount_pct or 0) < 100):
            raise AppError("INVALID_SCENARIO", "Early-payment days must be 1-119 and the discount under 100%.")
        if not 0 <= sc.uptake <= 1:
            raise AppError("INVALID_SCENARIO", "Uptake must be between 0 and 1.")
    if sc.kind in ("treds", "loan") and sc.rate_pct is not None and not (0 <= sc.rate_pct <= 100):
        raise AppError("INVALID_SCENARIO", "Rate must be between 0 and 100%.")
    if sc.kind not in ("baseline", "terms", "early_pay", "treds", "loan"):
        raise AppError("INVALID_SCENARIO", f"Unknown scenario kind '{sc.kind}'.")


def run_scenario(invoices: list[Invoice], scenario: Scenario, *, as_of: date, borrowing_rate: float,
                 payables_days: int, cost_ratio: float, typical_days: float, horizon_days: int) -> ScenarioResult:
    """Each invoice is financed on its own: from the day its input costs fall due until the buyer pays,
    cost_ratio x the unpaid share has to be funded. Margin earned on other invoices is not treated as
    free float, so the series is the receivables book's true funding need."""
    if not invoices:
        raise AppError("EMPTY_LEDGER", "There are no invoices to simulate.")
    _validate(scenario)
    start = min(i.invoice_date for i in invoices)
    end = max(as_of, start) + timedelta(days=horizon_days)
    n_days = (end - start).days + 1
    delta = [0.0] * (n_days + 1)           # difference array of the total financed balance
    explicit = 0.0
    financing_rate = borrowing_rate
    if scenario.kind == "loan" and scenario.rate_pct is not None:
        financing_rate = scenario.rate_pct / 100

    def idx(d: date) -> int:
        return min(max((d - start).days, 0), n_days)

    def finance(inv: Invoice, payments: list[tuple[date, float]], share: float) -> None:
        """Add one invoice's financed balance (scaled by `share`) to the difference array."""
        payable_on = inv.invoice_date + timedelta(days=payables_days)
        remaining = inv.amount * cost_ratio * share    # what the payments still have to cover
        opening = remaining                             # financed from the payable day
        for d, a in sorted(payments):
            repay = min(remaining, a * cost_ratio * share)
            if repay <= 0:
                continue
            remaining -= repay
            if d <= payable_on:
                opening -= repay                        # paid before the costs fell due: never financed
            else:
                delta[idx(d)] -= repay
        delta[idx(payable_on)] += opening

    for inv in invoices:
        baseline = _baseline_payments(inv, as_of, typical_days)
        if scenario.kind in ("baseline", "loan"):
            finance(inv, baseline, 1.0)
        elif scenario.kind == "terms":
            due = inv.acceptance_day + timedelta(days=scenario.terms_days or config.MSMED_MAX_DAYS)
            finance(inv, [(min(d, due), a) for d, a in baseline], 1.0)
        elif scenario.kind == "early_pay":
            disc = (scenario.discount_pct or 0.0) / 100
            uptake = scenario.uptake
            early = inv.invoice_date + timedelta(days=scenario.early_days or 10)
            finance(inv, [(early, inv.amount)], uptake)
            explicit += inv.amount * disc * uptake
            if uptake < 1:
                finance(inv, baseline, 1 - uptake)
        elif scenario.kind == "treds":
            rate = (scenario.rate_pct if scenario.rate_pct is not None else config.DEFAULT_TREDS_RATE_PCT) / 100
            held = max(0, round(typical_days) - config.TREDS_SETTLEMENT_DAYS)
            explicit += treds_charge(inv.amount, rate, held)
            finance(inv, [(inv.acceptance_day + timedelta(days=config.TREDS_SETTLEMENT_DAYS), inv.amount)], 1.0)

    series: list[SeriesPoint] = []
    gap = financing = peak = total_gap = 0.0
    deficit_days = 0
    for i in range(n_days):
        gap += delta[i]
        g = max(gap, 0.0)
        if g > 0.005:
            financing += g * financing_rate / 365
            deficit_days += 1
            total_gap += g
            peak = max(peak, g)
        if i % 7 == 0 or i == n_days - 1:
            series.append(SeriesPoint(start + timedelta(days=i), round2(g)))
    billed = sum(i.amount for i in invoices)
    years = max(n_days, 1) / 365
    total = financing + explicit
    return ScenarioResult(
        kind=scenario.kind, label=scenario.label or scenario.kind,
        peak_gap=round2(peak), avg_gap=round2(total_gap / n_days), days_in_deficit=deficit_days,
        financing_cost=round2(financing), explicit_cost=round2(explicit), total_cost=round2(total),
        annualised_pct=round(100 * total / billed / years, 2) if billed else 0.0,
        saving_vs_baseline=0.0, series=series,
    )


def simulate(invoices: list[Invoice], scenarios: list[Scenario], *, as_of: date, borrowing_rate: float,
             payables_days: int, cost_ratio: float, typical_days: float, horizon_days: int = 90) -> list[ScenarioResult]:
    if len(scenarios) > 8:
        raise AppError("INVALID_SCENARIO", "At most 8 scenarios per request.")
    kw = dict(as_of=as_of, borrowing_rate=borrowing_rate, payables_days=payables_days,
              cost_ratio=cost_ratio, typical_days=typical_days, horizon_days=horizon_days)
    baseline = run_scenario(invoices, Scenario("baseline", "As it is today"), **kw)
    results = [baseline]
    for sc in scenarios:
        if sc.kind == "baseline":
            continue
        r = run_scenario(invoices, sc, **kw)
        r.saving_vs_baseline = round2(baseline.total_cost - r.total_cost)
        results.append(r)
    return results


def breakeven_table(buyer_days: dict[str, float], borrowing_rate: float, target_days: int = 10) -> list[Breakeven]:
    out = []
    for buyer, days in buyer_days.items():
        accel = max(0, round(days) - target_days)
        be = breakeven_discount(borrowing_rate, accel)
        out.append(Breakeven(buyer, round(days, 1), accel, round(100 * be, 2),
                             round(100 * be * config.DISCOUNT_SHARE_OFFERED, 2)))
    return out

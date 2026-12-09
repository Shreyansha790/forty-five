"""Per-buyer payment behaviour computed from the ledger: how long they really take, how often they
breach, which way they are trending, and what the delay costs the supplier at its borrowing rate."""
from __future__ import annotations

import re
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .. import config
from ..ledger.model import Invoice
from ..money import round2
from ..statutory.msmed import StatutoryPosition


@dataclass
class Bucket:
    label: str
    count: int
    amount: float


@dataclass
class TrendPoint:
    month: str                      # YYYY-MM of invoice date
    invoices: int
    billed: float
    avg_days_to_pay: float | None   # settled invoices only


@dataclass
class BuyerMetrics:
    buyer: str
    slug: str
    invoices: int
    settled: int
    open: int
    billed: float
    collected: float
    outstanding: float
    overdue: float                     # open and past contractual due
    overdue_beyond_45: float           # open and past the MSMED deadline
    concentration_share: float
    typical_terms_days: int | None     # most common agreed terms
    dso_weighted: float | None
    dso_median: float | None
    avg_delay_vs_terms: float | None   # mean of max(0, settle - contractual due) over settled
    avg_delay_vs_45: float | None
    late_share: float                  # settled invoices paid after contractual due
    breach_share: float                # invoices past the MSMED deadline (settled late or open late)
    partial_share: float               # invoices with more than one payment
    distribution: list[Bucket]
    trend: list[TrendPoint]
    trend_direction: str               # improving | stable | deteriorating | insufficient
    cost_of_delay: float               # at the supplier's borrowing rate, vs contractual due
    cost_of_terms: float               # vs the 45-day cap
    interest_claim: float              # s.16 interest accrued (0 when not applicable)
    persona: str
    persona_note: str
    terms_exceed_cap: bool


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "buyer"


def _days_to_pay(inv: Invoice, as_of: date) -> int | None:
    s = inv.settled_on(as_of)
    return (s - inv.invoice_date).days if s else None


def bucket_label(lo: int, hi: int | None) -> str:
    return f"{lo}-{hi}" if hi is not None else f"{lo}+"


def bucketise(pairs: list[tuple[int, float]]) -> list[Bucket]:
    out = []
    for lo, hi in config.DSO_BUCKETS:
        hits = [(d, a) for d, a in pairs if d >= lo and (hi is None or d <= hi)]
        out.append(Bucket(bucket_label(lo, hi), len(hits), round2(sum(a for _, a in hits))))
    return out


def _trend(invoices: list[Invoice], as_of: date) -> tuple[list[TrendPoint], str]:
    by_month: dict[str, list[Invoice]] = defaultdict(list)
    for inv in invoices:
        by_month[inv.invoice_date.strftime("%Y-%m")].append(inv)
    points: list[TrendPoint] = []
    for month in sorted(by_month):
        rows = by_month[month]
        days = [d for d in (_days_to_pay(i, as_of) for i in rows) if d is not None]
        points.append(TrendPoint(month, len(rows), round2(sum(i.amount for i in rows)),
                                 round(statistics.fmean(days), 1) if days else None))
    settled_points = [p for p in points if p.avg_days_to_pay is not None]
    w = config.TREND_WINDOW_MONTHS
    if len(settled_points) < 4:
        return points, "insufficient"
    recent = settled_points[-w:]
    earlier = settled_points[-2 * w:-w] if len(settled_points) > w else []
    if len(earlier) < 2:
        return points, "insufficient"
    delta = statistics.fmean(p.avg_days_to_pay for p in recent) - statistics.fmean(p.avg_days_to_pay for p in earlier)  # type: ignore[arg-type]
    if delta <= -config.TREND_THRESHOLD_DAYS:
        return points, "improving"
    if delta >= config.TREND_THRESHOLD_DAYS:
        return points, "deteriorating"
    return points, "stable"


def _persona(settled: int, open_: int, partial_share: float, direction: str, avg_delay: float | None,
             share: float) -> tuple[str, str]:
    t = config.PERSONA_THRESHOLDS
    if settled == 0 and open_ > 0:
        return "unproven", "No settled invoices yet, so there is no payment history to judge."
    if partial_share >= t["partial_min_share"]:
        return "partial payer", "Often pays in instalments; the tail of each invoice runs late."
    if direction == "deteriorating":
        return "deteriorating", "Was paying faster; the last six months are markedly slower."
    if direction == "improving":
        return "improving", "Paying faster than it used to."
    delay = avg_delay or 0
    if delay >= t["chronic_min_delay"]:
        return "chronic late payer", "Consistently pays well past the agreed date."
    if delay <= t["prompt_max_delay"]:
        if share <= t["small_volume_max_share"]:
            return "prompt, small", "Pays on time; a small share of your billing."
        return "prompt", "Pays close to the agreed date."
    return "slips", "Usually a little late, not dramatically."


def buyer_metrics(buyer: str, invoices: list[Invoice], positions: dict[str, StatutoryPosition],
                  as_of: date, borrowing_rate: float, total_billed: float) -> BuyerMetrics:
    settled = [i for i in invoices if i.settled_on(as_of)]
    open_ = [i for i in invoices if not i.settled_on(as_of)]
    billed = sum(i.amount for i in invoices)
    collected = sum(i.paid_until(as_of) for i in invoices)
    outstanding = sum(i.outstanding(as_of) for i in open_)

    overdue = overdue_45 = 0.0
    cost_delay = cost_terms = interest = 0.0
    breaches = late = 0
    delays_terms: list[float] = []
    delays_45: list[float] = []
    for inv in invoices:
        pos = positions[inv.id]
        settled_on = inv.settled_on(as_of)
        due = pos.contractual_due or pos.deadline
        if settled_on:
            d_terms = max(0, (settled_on - due).days)
            delays_terms.append(d_terms)
            delays_45.append(max(0, (settled_on - pos.deadline).days))
            if d_terms > 0:
                late += 1
        else:
            if as_of > due:
                overdue += inv.outstanding(as_of)
            if as_of > pos.deadline:
                overdue_45 += inv.outstanding(as_of)
        if pos.late_days > 0:
            breaches += 1
        interest += pos.interest_accrued
        # carrying cost of each tranche past the agreed date and past the 45-day cap
        balance = inv.amount
        for p in inv.payments:
            if p.date > as_of:
                break
            tranche = min(p.amount, balance)
            balance -= tranche
            cost_delay += tranche * borrowing_rate * max(0, (p.date - due).days) / 365
            cost_terms += tranche * borrowing_rate * max(0, (p.date - pos.deadline).days) / 365
        if balance > 0.5:
            cost_delay += balance * borrowing_rate * max(0, (as_of - due).days) / 365
            cost_terms += balance * borrowing_rate * max(0, (as_of - pos.deadline).days) / 365

    pairs = [(d, i.amount) for i in settled if (d := _days_to_pay(i, as_of)) is not None]
    dso_w = sum(d * a for d, a in pairs) / sum(a for _, a in pairs) if pairs else None
    dso_med = statistics.median(d for d, _ in pairs) if pairs else None
    trend, direction = _trend(invoices, as_of)
    terms_values = [i.agreed_days for i in invoices if i.agreed_days is not None]
    typical_terms = statistics.mode(terms_values) if terms_values else None
    share = billed / total_billed if total_billed else 0.0
    n = len(invoices)
    partial_share = sum(1 for i in invoices if len(i.payments) > 1) / n if n else 0.0
    avg_delay = statistics.fmean(delays_terms) if delays_terms else None
    persona, note = _persona(len(settled), len(open_), partial_share, direction, avg_delay, share)

    return BuyerMetrics(
        buyer=buyer, slug=slugify(buyer), invoices=n, settled=len(settled), open=len(open_),
        billed=round2(billed), collected=round2(collected), outstanding=round2(outstanding),
        overdue=round2(overdue), overdue_beyond_45=round2(overdue_45),
        concentration_share=round(share, 4), typical_terms_days=typical_terms,
        dso_weighted=round(dso_w, 1) if dso_w is not None else None,
        dso_median=round(float(dso_med), 1) if dso_med is not None else None,
        avg_delay_vs_terms=round(avg_delay, 1) if avg_delay is not None else None,
        avg_delay_vs_45=round(statistics.fmean(delays_45), 1) if delays_45 else None,
        late_share=round(late / len(settled), 4) if settled else 0.0,
        breach_share=round(breaches / n, 4) if n else 0.0,
        partial_share=round(partial_share, 4),
        distribution=bucketise(pairs), trend=trend, trend_direction=direction,
        cost_of_delay=round2(cost_delay), cost_of_terms=round2(cost_terms), interest_claim=round2(interest),
        persona=persona, persona_note=note,
        terms_exceed_cap=any(positions[i.id].terms_exceed_cap for i in invoices),
    )


def group_by_buyer(invoices: list[Invoice]) -> dict[str, list[Invoice]]:
    groups: dict[str, list[Invoice]] = defaultdict(list)
    for inv in invoices:
        groups[inv.buyer].append(inv)
    return dict(groups)

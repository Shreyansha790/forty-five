"""Request and response models. The frontend's types.ts mirrors these one to one."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from . import config

# ---------------------------------------------------------------- ledger as the client stores it


class PaymentIn(BaseModel):
    date: date
    amount: float = Field(gt=0)


class InvoiceIn(BaseModel):
    id: str = ""
    buyer: str = Field(min_length=1, max_length=200)
    invoice_no: str = Field(min_length=1, max_length=80)
    invoice_date: date
    amount: float = Field(gt=0)
    buyer_gstin: str | None = None
    delivery_date: date | None = None
    acceptance_date: date | None = None
    terms_days: int | None = Field(default=None, ge=0, le=365)
    due_date: date | None = None
    taxable_value: float | None = Field(default=None, ge=0)
    payments: list[PaymentIn] = Field(default_factory=list)
    po_no: str | None = None
    source: str = "manual"


class SupplierIn(BaseModel):
    name: str = ""
    gstin: str | None = None
    udyam_category: Literal["micro", "small", "medium", "none"] = "micro"
    udyam_from: date | None = None
    is_trader: bool = False


class SettingsIn(BaseModel):
    as_of: date | None = None
    bank_rate_pct: float = Field(default=config.RBI_BANK_RATE_PCT, ge=0, le=50)
    borrowing_rate_pct: float = Field(default=config.DEFAULT_BORROWING_RATE_PCT, ge=0, le=100)
    treds_rate_pct: float = Field(default=config.DEFAULT_TREDS_RATE_PCT, ge=0, le=100)
    payables_days: int = Field(default=config.DEFAULT_PAYABLES_DAYS, ge=0, le=365)
    cost_ratio: float = Field(default=config.DEFAULT_COST_RATIO, ge=0, le=1)
    supplier: SupplierIn = Field(default_factory=SupplierIn)


class LedgerRequest(BaseModel):
    invoices: list[InvoiceIn]
    settings: SettingsIn = Field(default_factory=SettingsIn)

    @field_validator("invoices")
    @classmethod
    def _cap(cls, v: list[InvoiceIn]) -> list[InvoiceIn]:
        if len(v) > config.MAX_LEDGER_ROWS:
            raise ValueError(f"at most {config.MAX_LEDGER_ROWS} invoices per request")
        return v


# ---------------------------------------------------------------- analyse


class SegmentOut(BaseModel):
    start: date
    end: date
    principal: float
    months: int
    stub_days: int
    interest: float


class StatutoryOut(BaseModel):
    applicable: bool
    reason: str | None
    acceptance_day: date
    agreed_days: int | None
    contractual_due: date | None
    deadline: date
    appointed_day: date
    terms_exceed_cap: bool
    breached: bool
    late_days: int
    settled_on: date | None
    interest_rate_pa_pct: float
    interest_accrued: float
    segments: list[SegmentOut]


class TaxOut(BaseModel):
    status: str
    incurred_fy: int
    incurred_fy_label: str
    deductible_fy: int | None
    deductible_fy_label: str | None
    basis: float
    basis_includes_gst: bool
    within_limit_amount: float
    late_same_fy_amount: float
    deferred_amount: float
    at_risk_amount: float
    lost_amount: float
    cure_by: date | None
    note: str


class InvoiceOut(BaseModel):
    id: str
    buyer: str
    buyer_slug: str
    invoice_no: str
    invoice_date: date
    amount: float
    paid: float
    outstanding: float
    status: Literal["open", "overdue", "breach", "settled", "settled_late"]
    days_to_pay: int | None
    days_outstanding: int
    statutory: StatutoryOut
    tax: TaxOut


class BucketOut(BaseModel):
    label: str
    count: int
    amount: float


class TrendPointOut(BaseModel):
    month: str
    invoices: int
    billed: float
    avg_days_to_pay: float | None


class BuyerOut(BaseModel):
    buyer: str
    slug: str
    invoices: int
    settled: int
    open: int
    billed: float
    collected: float
    outstanding: float
    overdue: float
    overdue_beyond_45: float
    concentration_share: float
    typical_terms_days: int | None
    dso_weighted: float | None
    dso_median: float | None
    avg_delay_vs_terms: float | None
    avg_delay_vs_45: float | None
    late_share: float
    breach_share: float
    partial_share: float
    distribution: list[BucketOut]
    trend: list[TrendPointOut]
    trend_direction: str
    cost_of_delay: float
    cost_of_terms: float
    interest_claim: float
    persona: str
    persona_note: str
    terms_exceed_cap: bool
    tax_by_fy: list[dict[str, Any]]


class OverviewOut(BaseModel):
    as_of: date
    invoices: int
    buyers: int
    billed: float
    collected: float
    outstanding: float
    overdue: float
    overdue_beyond_45: float
    open_within_terms: float
    interest_accrued: float
    interest_per_day: float
    tax_deferred: float
    tax_at_risk: float
    tax_illustrative_effect: float
    cost_of_delay: float
    cost_of_terms: float
    dso_weighted: float | None
    aging: list[BucketOut]
    hhi: float
    top_buyer_share: float
    statutory_applicable: bool
    statutory_reason: str | None
    worst_buyers: list[str]


class AnalyseResponse(BaseModel):
    overview: OverviewOut
    buyers: list[BuyerOut]
    invoices: list[InvoiceOut]
    rules: dict[str, Any]
    warnings: list[str]
    meta: dict[str, Any]


# ---------------------------------------------------------------- simulate


class ScenarioIn(BaseModel):
    kind: Literal["baseline", "terms", "early_pay", "treds", "loan"]
    label: str = ""
    terms_days: int | None = None
    discount_pct: float | None = None
    early_days: int | None = None
    uptake: float = 1.0
    rate_pct: float | None = None


class SimulateRequest(LedgerRequest):
    scenarios: list[ScenarioIn] = Field(default_factory=list, max_length=8)
    horizon_days: int = Field(default=90, ge=0, le=365)
    buyer: str | None = None


class SeriesPointOut(BaseModel):
    day: date
    gap: float


class ScenarioOut(BaseModel):
    kind: str
    label: str
    peak_gap: float
    avg_gap: float
    days_in_deficit: int
    financing_cost: float
    explicit_cost: float
    total_cost: float
    annualised_pct: float
    saving_vs_baseline: float
    series: list[SeriesPointOut]


class BreakevenOut(BaseModel):
    buyer: str
    typical_days: float
    accelerated_days: int
    max_discount_pct: float
    offered_discount_pct: float


class SimulateResponse(BaseModel):
    results: list[ScenarioOut]
    breakeven: list[BreakevenOut]
    formulas: dict[str, str]
    typical_days: float


# ---------------------------------------------------------------- negotiation pack


class ProposalIn(BaseModel):
    terms_days: int = Field(default=45, ge=1, le=config.MSMED_MAX_DAYS)
    early_pay_days: int = Field(default=10, ge=1, le=44)
    discount_pct: float | None = Field(default=None, ge=0, le=20)
    offer_treds: bool = True


class PackRequest(LedgerRequest):
    buyer: str
    proposal: ProposalIn = Field(default_factory=ProposalIn)


class SectionOut(BaseModel):
    heading: str
    body: str
    kind: Literal["text", "table", "bullets"] = "text"
    rows: list[list[str]] = Field(default_factory=list)


class PackResponse(BaseModel):
    title: str
    buyer: str
    supplier: str
    as_of: date
    sections: list[SectionOut]
    cover_note: str
    disclaimer: str
    markdown: str
    writer: str


# ---------------------------------------------------------------- import / parse


class ImportResponse(BaseModel):
    invoices: list[InvoiceIn]
    warnings: list[str]
    columns_detected: dict[str, str]
    rows_read: int
    rows_skipped: int
    source: str


class FieldOut(BaseModel):
    value: Any
    confidence: float
    evidence: str


class ParseResponse(BaseModel):
    invoice: InvoiceIn | None
    fields: dict[str, FieldOut]
    supplier_gstin: str | None
    needs_review: bool
    raw_text: str
    kind: str


class DemoResponse(BaseModel):
    invoices: list[InvoiceIn]
    settings: SettingsIn
    personas: list[dict[str, Any]]
    as_of: date

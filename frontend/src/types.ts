// Mirrors backend/app/schemas.py one to one.

export interface Payment { date: string; amount: number }

export interface Invoice {
  id: string
  buyer: string
  invoice_no: string
  invoice_date: string
  amount: number
  buyer_gstin?: string | null
  delivery_date?: string | null
  acceptance_date?: string | null
  terms_days?: number | null
  due_date?: string | null
  taxable_value?: number | null
  payments: Payment[]
  po_no?: string | null
  source: string
}

export type UdyamCategory = 'micro' | 'small' | 'medium' | 'none'

export interface Supplier {
  name: string
  gstin: string | null
  udyam_category: UdyamCategory
  udyam_from: string | null
  is_trader: boolean
}

export interface Settings {
  as_of: string | null
  bank_rate_pct: number
  borrowing_rate_pct: number
  treds_rate_pct: number
  payables_days: number
  cost_ratio: number
  supplier: Supplier
}

export interface Segment { start: string; end: string; principal: number; months: number; stub_days: number; interest: number }

export interface Statutory {
  applicable: boolean
  reason: string | null
  acceptance_day: string
  agreed_days: number | null
  contractual_due: string | null
  deadline: string
  appointed_day: string
  terms_exceed_cap: boolean
  breached: boolean
  late_days: number
  settled_on: string | null
  interest_rate_pa_pct: number
  interest_accrued: number
  segments: Segment[]
}

export type TaxStatus = 'not_applicable' | 'within_limit' | 'paid_late_same_fy' | 'at_risk_open' | 'deferred' | 'lost_for_fy_open'

export interface Tax {
  status: TaxStatus
  incurred_fy: number
  incurred_fy_label: string
  deductible_fy: number | null
  deductible_fy_label: string | null
  basis: number
  basis_includes_gst: boolean
  within_limit_amount: number
  late_same_fy_amount: number
  deferred_amount: number
  at_risk_amount: number
  lost_amount: number
  cure_by: string | null
  note: string
}

export type InvoiceStatus = 'open' | 'overdue' | 'breach' | 'settled' | 'settled_late'

export interface InvoiceRow {
  id: string
  buyer: string
  buyer_slug: string
  invoice_no: string
  invoice_date: string
  amount: number
  paid: number
  outstanding: number
  status: InvoiceStatus
  days_to_pay: number | null
  days_outstanding: number
  statutory: Statutory
  tax: Tax
}

export interface Bucket { label: string; count: number; amount: number }
export interface TrendPoint { month: string; invoices: number; billed: number; avg_days_to_pay: number | null }
export interface TaxByFy { fy: string; billed: number; within_limit: number; late_same_fy: number; deferred: number; at_risk: number }

export interface Buyer {
  buyer: string
  slug: string
  invoices: number
  settled: number
  open: number
  billed: number
  collected: number
  outstanding: number
  overdue: number
  overdue_beyond_45: number
  concentration_share: number
  typical_terms_days: number | null
  dso_weighted: number | null
  dso_median: number | null
  avg_delay_vs_terms: number | null
  avg_delay_vs_45: number | null
  late_share: number
  breach_share: number
  partial_share: number
  distribution: Bucket[]
  trend: TrendPoint[]
  trend_direction: 'improving' | 'stable' | 'deteriorating' | 'insufficient'
  cost_of_delay: number
  cost_of_terms: number
  interest_claim: number
  persona: string
  persona_note: string
  terms_exceed_cap: boolean
  tax_by_fy: TaxByFy[]
}

export interface Overview {
  as_of: string
  invoices: number
  buyers: number
  billed: number
  collected: number
  outstanding: number
  overdue: number
  overdue_beyond_45: number
  open_within_terms: number
  interest_accrued: number
  interest_per_day: number
  tax_deferred: number
  tax_at_risk: number
  tax_illustrative_effect: number
  cost_of_delay: number
  cost_of_terms: number
  dso_weighted: number | null
  aging: Bucket[]
  hhi: number
  top_buyer_share: number
  statutory_applicable: boolean
  statutory_reason: string | null
  worst_buyers: string[]
}

export interface Citation { title: string; text: string; source: string }

export interface Rules {
  msmed_max_days: number
  msmed_default_days: number
  interest_multiplier: number
  bank_rate_pct: number
  bank_rate_as_of: string
  interest_rate_pa_pct: number
  compounding: string
  covered_categories: string[]
  it_43bh_first_fy: string
  illustrative_tax_rate_pct: number
  treds_settlement_days: number
  discount_share_offered: number
  buckets: string[]
  citations: Record<string, Citation>
  disclaimer: string
}

export interface Analysis {
  overview: Overview
  buyers: Buyer[]
  invoices: InvoiceRow[]
  rules: Rules
  warnings: string[]
  meta: { as_of: string; invoices: number; buyers: number }
}

export type ScenarioKind = 'baseline' | 'terms' | 'early_pay' | 'treds' | 'loan'

export interface Scenario {
  kind: ScenarioKind
  label: string
  terms_days?: number | null
  discount_pct?: number | null
  early_days?: number | null
  uptake?: number
  rate_pct?: number | null
}

export interface ScenarioResult {
  kind: ScenarioKind
  label: string
  peak_gap: number
  avg_gap: number
  days_in_deficit: number
  financing_cost: number
  explicit_cost: number
  total_cost: number
  annualised_pct: number
  saving_vs_baseline: number
  series: { day: string; gap: number }[]
}

export interface Breakeven { buyer: string; typical_days: number; accelerated_days: number; max_discount_pct: number; offered_discount_pct: number }

export interface SimulateResponse { results: ScenarioResult[]; breakeven: Breakeven[]; formulas: Record<string, string>; typical_days: number }

export interface Proposal { terms_days: number; early_pay_days: number; discount_pct: number | null; offer_treds: boolean }

export interface PackSection { heading: string; body: string; kind: 'text' | 'table' | 'bullets'; rows: string[][] }

export interface Pack {
  title: string
  buyer: string
  supplier: string
  as_of: string
  sections: PackSection[]
  cover_note: string
  disclaimer: string
  markdown: string
  writer: string
}

export interface ImportResponse {
  invoices: Invoice[]
  warnings: string[]
  columns_detected: Record<string, string>
  rows_read: number
  rows_skipped: number
  source: string
}

export interface ParsedField { value: unknown; confidence: number; evidence: string }

export interface ParseResponse {
  invoice: Invoice | null
  fields: Record<string, ParsedField>
  supplier_gstin: string | null
  needs_review: boolean
  raw_text: string
  kind: string
}

export interface DemoResponse {
  invoices: Invoice[]
  settings: Settings
  personas: { buyer: string; terms_days: number | null; note: string }[]
  as_of: string
}

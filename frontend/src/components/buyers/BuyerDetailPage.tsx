import { FileText, SlidersHorizontal } from 'lucide-react'
import { href } from '../../lib/route'
import { days, inr, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Bars, TrendLine } from '../charts'
import { Badge, Callout, Kpi, PageHeader, Ruler, Section, Spinner, Table } from '../ui'

const TREND_TEXT: Record<string, string> = {
  improving: 'Paying faster: the last six months are at least a week quicker than the six before.',
  deteriorating: 'Paying slower: the last six months are at least a week later than the six before.',
  stable: 'No meaningful change over the last year.',
  insufficient: 'Not enough settled months to call a trend.',
}
const TREND_TONE: Record<string, 'good' | 'pen' | undefined> = { improving: 'good', deteriorating: 'pen' }

export function BuyerDetailPage({ analytics, slug }: { analytics: AnalyticsState; slug: string }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  const b = data.buyers.find((x) => x.slug === slug)
  if (!b) return <Callout tone="pen">No buyer matches this address. <a className="link" href={href.buyers}>Back to buyers</a>.</Callout>
  const r = data.rules
  const rows = data.invoices.filter((i) => i.buyer_slug === slug)
  const breached = rows.filter((i) => i.statutory.breached)
  const statutory = data.overview.statutory_applicable
  const late = b.dso_weighted !== null && b.dso_weighted > 45

  return (
    <div className="grid gap-5">
      <PageHeader
        eyebrow={<a href={href.buyers} className="link">Buyers</a>}
        title={b.buyer}
        lead={<>Pays in <strong className={late ? 'pen' : ''}>{days(b.dso_weighted)}</strong> against {b.typical_terms_days !== null ? `agreed ${b.typical_terms_days} days` : 'no written terms'}. {b.persona_note}</>}
        actions={<>
          <a href={href.invoices({ buyer: slug })} className="btn"><FileText aria-hidden="true" />Invoices</a>
          <a href={href.simulate(b.buyer)} className="btn"><SlidersHorizontal aria-hidden="true" />Simulate</a>
          <a href={href.pack(slug)} className="btn btn-primary">Open negotiation pack</a>
        </>}
      />

      <div className="card px-5 pt-4 pb-2">
        <div className="mb-1 flex items-center justify-between text-xs text-muted"><span>Days to pay, 0 to 120</span><Badge tone={TREND_TONE[b.trend_direction]}>{b.trend_direction}</Badge></div>
        <Ruler actual={b.dso_weighted} agreed={b.typical_terms_days} />
        {b.terms_exceed_cap && <p className="pb-2 text-sm text-muted">Agreed terms exceed 45 days. Under s.15 the period cannot exceed 45 days from acceptance, so the statutory deadline falls earlier than the contractual one.</p>}
      </div>

      <div className="card kpi-group grid sm:grid-cols-2 xl:grid-cols-4">
        <Kpi value={lakh(b.billed)} label="Billed" hint={`${b.invoices} invoices · ${pct(b.concentration_share)} of all billing`} />
        <Kpi value={lakh(b.outstanding)} label="Open now" tone={b.overdue_beyond_45 ? 'pen' : undefined} hint={`${lakh(b.overdue_beyond_45)} past 45 days`} />
        <Kpi value={lakh(b.cost_of_delay)} label="Cost of the delay to you" hint="at your borrowing rate" />
        {statutory ? <Kpi value={lakh(b.interest_claim)} label="Interest under s.16" tone="pen" hint={`on ${breached.length} late invoices`} /> : <div className="kpi"><div className="kpi-label">Interest under s.16</div><div className="mt-1"><Badge tone="warn">Not applicable</Badge></div></div>}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Average days to pay, by invoice month" aside={TREND_TEXT[b.trend_direction]}>
          <TrendLine points={b.trend} agreed={b.typical_terms_days} title={`${b.buyer} monthly average days to pay`} />
        </Section>
        <Section title="How long each invoice took" aside={`median ${days(b.dso_median)}`}>
          <Bars buckets={b.distribution} capIndex={3} title={`${b.buyer} days-to-pay distribution`} />
          <p className="mt-3 text-xs text-muted">
            {pct(b.late_share)} of settled invoices paid after the agreed date; {pct(b.breach_share)} of all invoices went past 45 days
            {b.partial_share > 0 ? `; ${pct(b.partial_share)} were paid in instalments` : ''}.
          </p>
        </Section>
      </div>

      {statutory && b.tax_by_fy.length > 0 && (
        <Section title="Where this buyer's deduction stands under s.43B(h), by financial year" aside="amounts on the taxable basis where known">
          <Table head={['Financial year', 'Billed', 'Within limit', 'Late, same FY', 'Deferred', 'At risk']}
            rows={b.tax_by_fy.map((t) => [t.fy, inr(t.billed), inr(t.within_limit), inr(t.late_same_fy),
              <span key="d" className={t.deferred ? 'pen font-semibold' : ''}>{inr(t.deferred)}</span>, <span key="r" className={t.at_risk ? 'warn font-semibold' : ''}>{inr(t.at_risk)}</span>])} />
          <p className="mt-3 text-xs text-muted">Deferred amounts can be deducted by the buyer only in the year it pays. At-risk amounts are unpaid past the limit with 31 March still ahead. {r.citations.it_43bh?.text}</p>
        </Section>
      )}
    </div>
  )
}

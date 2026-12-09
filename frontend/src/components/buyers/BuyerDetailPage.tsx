import { href } from '../../lib/route'
import { days, inr, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Bars, TrendLine } from '../charts'
import { Callout, Kpi, Ruler, Section, Spinner, Stamp, Table } from '../ui'

const TREND_TEXT: Record<string, string> = {
  improving: 'Paying faster: the last six months are at least a week quicker than the six before.',
  deteriorating: 'Paying slower: the last six months are at least a week later than the six before.',
  stable: 'No meaningful change over the last year.',
  insufficient: 'Not enough settled months to call a trend.',
}

export function BuyerDetailPage({ analytics, slug }: { analytics: AnalyticsState; slug: string }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  const b = data.buyers.find((x) => x.slug === slug)
  if (!b) return <Callout tone="pen">No buyer matches this address. <a className="underline" href={href.buyers}>Back to buyers</a>.</Callout>
  const r = data.rules
  const rows = data.invoices.filter((i) => i.buyer_slug === slug)
  const breached = rows.filter((i) => i.statutory.breached)
  const statutory = data.overview.statutory_applicable

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <a href={href.buyers} className="text-sm text-muted underline">Buyers</a>
          <h1 className="text-[1.9rem] leading-tight font-extrabold tracking-tight sm:text-[2.3rem]">{b.buyer}</h1>
          <p className="mt-1 text-lg text-muted">
            Pays in <strong className={b.dso_weighted !== null && b.dso_weighted > 45 ? 'pen' : ''}>{days(b.dso_weighted)}</strong> against {b.typical_terms_days !== null ? `agreed ${b.typical_terms_days} days` : 'no written terms'}. {b.persona_note}
          </p>
        </div>
        <div className="flex gap-3">
          <a href={href.invoices({ buyer: slug })} className="btn">Invoices</a>
          <a href={href.simulate(b.buyer)} className="btn">Simulate</a>
          <a href={href.pack(slug)} className="btn btn-primary">Open negotiation pack</a>
        </div>
      </div>

      <div className="sheet p-5">
        <Ruler actual={b.dso_weighted} agreed={b.typical_terms_days} />
        {b.terms_exceed_cap && <p className="mt-1 text-sm text-muted">Agreed terms exceed 45 days. Under s.15 the period cannot exceed 45 days from acceptance, so the statutory deadline falls earlier than the contractual one.</p>}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi value={lakh(b.billed)} label={`billed over ${b.invoices} invoices · ${pct(b.concentration_share)} of all billing`} />
        <Kpi value={lakh(b.outstanding)} label={`open now · ${lakh(b.overdue_beyond_45)} past 45 days`} tone={b.overdue_beyond_45 ? 'pen' : undefined} />
        <Kpi value={lakh(b.cost_of_delay)} label="what the delay cost you at your borrowing rate" />
        {statutory ? <Kpi value={lakh(b.interest_claim)} label={`interest under s.16 on ${breached.length} late invoices`} tone="pen" /> : <div className="sheet kpi flex items-center justify-center"><Stamp small>STATUTORY N/A</Stamp></div>}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Average days to pay, by invoice month" aside={b.trend_direction}>
          <TrendLine points={b.trend} agreed={b.typical_terms_days} title={`${b.buyer} monthly average days to pay`} />
          <p className="mt-2 text-sm text-muted">{TREND_TEXT[b.trend_direction]}</p>
        </Section>
        <Section title="How long each invoice took" aside={`median ${days(b.dso_median)}`}>
          <Bars buckets={b.distribution} capIndex={3} title={`${b.buyer} days-to-pay distribution`} />
          <p className="mt-2 text-sm text-muted">
            {pct(b.late_share)} of settled invoices paid after the agreed date; {pct(b.breach_share)} of all invoices went past 45 days
            {b.partial_share > 0 ? `; ${pct(b.partial_share)} were paid in instalments` : ''}.
          </p>
        </Section>
      </div>

      {statutory && b.tax_by_fy.length > 0 && (
        <Section title="Where this buyer's deduction stands under s.43B(h), by financial year" aside="amounts on the taxable basis where known">
          <Table head={['Financial year', 'Billed', 'Within limit', 'Late, same FY', 'Deferred', 'At risk']}
            rows={b.tax_by_fy.map((t) => [t.fy, inr(t.billed), inr(t.within_limit), inr(t.late_same_fy),
              <span key="d" className={t.deferred ? 'pen font-bold' : ''}>{inr(t.deferred)}</span>, <span key="r" className={t.at_risk ? 'warn font-bold' : ''}>{inr(t.at_risk)}</span>])} />
          <p className="mt-2 text-sm text-muted">Deferred amounts can be deducted by the buyer only in the year it pays. At-risk amounts are unpaid past the limit with 31 March still ahead. {r.citations.it_43bh?.text}</p>
        </Section>
      )}
    </div>
  )
}

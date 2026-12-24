import { ArrowRight } from 'lucide-react'
import { href } from '../../lib/route'
import { days, inr, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Bars, Sparkline } from '../charts'
import { Badge, Callout, Kpi, PageHeader, Section, Spinner } from '../ui'

export function OverviewPage({ analytics }: { analytics: AnalyticsState }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  const o = data.overview
  const r = data.rules
  const top = data.buyers.slice(0, 6)
  const worst = top[0]

  return (
    <div className="grid gap-5">
      <PageHeader
        title={<>{lakh(o.outstanding)} is out with your buyers. {o.overdue_beyond_45 > 0 ? <>{lakh(o.overdue_beyond_45)} of it is past the <span className="pen">45 days</span> the Act allows.</> : <>None of it is past the 45 days the Act allows.</>}</>}
        lead={worst && worst.cost_of_delay > 0 ? (
          <>
            {worst.buyer} pays you in {Math.round(worst.dso_weighted ?? 0)} days against {worst.typical_terms_days !== null ? `agreed ${worst.typical_terms_days}` : 'no written terms'}.
            Carrying that cost you {lakh(worst.cost_of_delay)} over the period, {Math.round(100 * (worst.cost_of_delay / Math.max(1, o.cost_of_delay)))}% of everything late payment cost you.
          </>
        ) : undefined}
        actions={worst && <a href={href.pack(worst.slug)} className="btn btn-primary">Draft proposal for {worst.buyer.split(' ')[0]}<ArrowRight aria-hidden="true" /></a>}
      />

      <div className="card kpi-group grid sm:grid-cols-2 xl:grid-cols-3">
        <Kpi value={lakh(o.outstanding)} label="Cash tied up with buyers" hint={`across ${o.invoices} invoices · DSO ${days(o.dso_weighted)}`} />
        <Kpi value={lakh(o.overdue)} label="Past the agreed date" tone={o.overdue ? 'warn' : undefined} hint="contractual terms, as agreed with each buyer" />
        <Kpi value={lakh(o.overdue_beyond_45)} label="Past 45 days from acceptance" tone={o.overdue_beyond_45 ? 'pen' : undefined} hint="the limit under s.15 of the MSMED Act" />
        {o.statutory_applicable ? (
          <Kpi value={lakh(o.interest_accrued)} label={`Interest the Act provides for (s.16, ${r.interest_rate_pa_pct}%)`} tone="pen" hint={`growing ${inr(o.interest_per_day)} a day · compound, monthly rests, 3 × bank rate ${r.bank_rate_pct}%`} />
        ) : (
          <div className="kpi"><div className="kpi-label">Interest under s.16</div><div className="mt-1"><Badge tone="warn">Not applicable</Badge></div><div className="kpi-hint">{o.statutory_reason}</div></div>
        )}
        <Kpi value={lakh(o.tax_deferred + o.tax_at_risk)} label="Buyers' expense deferred or at risk under s.43B(h)" hint={`${lakh(o.tax_deferred)} already deferred · illustrative tax effect ${inr(o.tax_illustrative_effect)} at ${r.illustrative_tax_rate_pct}%`} />
        <Kpi value={lakh(o.cost_of_delay)} label="What late payment cost you" hint={`at your borrowing rate · ${lakh(o.cost_of_terms)} measured against 45 days`} />
      </div>

      {!o.statutory_applicable && o.statutory_reason && <Callout>{o.statutory_reason} Buyer behaviour and costs are still computed.</Callout>}
      {data.warnings.map((w) => <Callout key={w}>{w}</Callout>)}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Section title="Open balances by age" aside={`${pct(o.top_buyer_share)} of billing is one buyer`}>
          <Bars buckets={o.aging} capIndex={3} title="Open balances by days outstanding" />
          <p className="mt-3 text-xs text-muted">Red bars are past 45 days. Concentration index {o.hhi.toFixed(2)}.</p>
        </Section>

        <Section title="Buyers, ranked by what their delay costs you" aside={<a href={href.buyers} className="link">All buyers</a>} flush>
          <table className="table">
            <thead>
              <tr>
                <th>Buyer</th>
                <th className="r">Pays in</th>
                <th className="r hidden sm:table-cell">Agreed</th>
                <th className="r hidden md:table-cell">Trend</th>
                <th className="r">Cost of delay</th>
              </tr>
            </thead>
            <tbody>
              {top.map((b) => (
                <tr key={b.slug}>
                  <td><a href={href.buyer(b.slug)} className="font-medium hover:underline">{b.buyer}</a><div className="text-xs text-muted">{b.persona}</div></td>
                  <td className={`num r ${b.dso_weighted !== null && b.dso_weighted > 45 ? 'pen font-semibold' : ''}`}>{days(b.dso_weighted)}</td>
                  <td className="num r hidden sm:table-cell">{b.typical_terms_days !== null ? `${b.typical_terms_days} d` : 'none'}</td>
                  <td className="r hidden md:table-cell"><Sparkline points={b.trend} /></td>
                  <td className="num r">{lakh(b.cost_of_delay)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      </div>

      <Section title="The rules this is computed under" aside="Arithmetic under stated rules, not legal advice">
        <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {(['msmed_s15', 'msmed_s16', 'it_43bh'] as const).map((k) => {
            const c = r.citations[k]
            return c && (
              <div key={k} className="panel px-4 py-3">
                <p className="font-semibold">{c.title}</p>
                <p className="mt-1 text-[var(--color-ink-2)]">{c.text}</p>
                <a className="link mt-2 inline-block text-xs" href={c.source} target="_blank" rel="noreferrer">Source</a>
              </div>
            )
          })}
        </div>
        <p className="mt-3 text-xs text-muted">{r.disclaimer} Bank rate {r.bank_rate_pct}% ({r.bank_rate_as_of}); change it in Settings.
          {' '}Recourse: <a className="link" href={r.citations.samadhaan?.source} target="_blank" rel="noreferrer">MSME Samadhaan</a>.</p>
      </Section>
    </div>
  )
}

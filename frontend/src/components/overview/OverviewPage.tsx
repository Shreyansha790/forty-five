import { href } from '../../lib/route'
import { days, inr, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Bars, Sparkline } from '../charts'
import { Callout, Kpi, Section, Spinner, Stamp } from '../ui'

export function OverviewPage({ analytics }: { analytics: AnalyticsState }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  const o = data.overview
  const r = data.rules
  const top = data.buyers.slice(0, 6)
  const worst = top[0]

  return (
    <div className="grid gap-6">
      <section>
        <h1 className="text-[1.9rem] leading-tight font-extrabold tracking-tight sm:text-[2.3rem]">
          {lakh(o.outstanding)} is out with your buyers.{' '}
          {o.overdue_beyond_45 > 0
            ? <>{lakh(o.overdue_beyond_45)} of it is past the <span className="pen">45 days</span> the Act allows.</>
            : <>None of it is past the 45 days the Act allows.</>}
        </h1>
        {worst && worst.cost_of_delay > 0 && (
          <p className="mt-3 max-w-[46rem] text-lg text-muted">
            {worst.buyer} pays you in {Math.round(worst.dso_weighted ?? 0)} days against {worst.typical_terms_days !== null ? `agreed ${worst.typical_terms_days}` : 'no written terms'}.
            Carrying that cost you {lakh(worst.cost_of_delay)} over the period, {Math.round(100 * (worst.cost_of_delay / Math.max(1, o.cost_of_delay)))}% of everything late payment cost you.
            {' '}<a href={href.pack(worst.slug)} className="underline">Draft the proposal</a>.
          </p>
        )}
      </section>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Kpi value={lakh(o.outstanding)} label={`cash tied up across ${o.invoices} invoices`} />
        <Kpi value={lakh(o.overdue)} label="past the agreed date" tone={o.overdue ? 'warn' : undefined} />
        <Kpi value={lakh(o.overdue_beyond_45)} label="past 45 days from acceptance" tone={o.overdue_beyond_45 ? 'pen' : undefined} />
        {o.statutory_applicable ? (
          <Kpi value={lakh(o.interest_accrued)} label={`interest the Act provides for (s.16, ${r.interest_rate_pa_pct}%); growing ${inr(o.interest_per_day)} a day`} tone="pen"
            hint={`Compound, monthly rests, 3 × bank rate ${r.bank_rate_pct}%. ${r.compounding}.`} />
        ) : (
          <div className="sheet kpi flex items-center justify-center"><Stamp>STATUTORY N/A</Stamp></div>
        )}
        <Kpi value={lakh(o.tax_deferred + o.tax_at_risk)} label={`of your buyers' expense is deferred or at risk under s.43B(h) (${lakh(o.tax_deferred)} already deferred)`}
          hint={`Illustrative tax effect at ${r.illustrative_tax_rate_pct}%: ${inr(o.tax_illustrative_effect)}`} />
        <Kpi value={lakh(o.cost_of_delay)} label={`what late payment cost you at your borrowing rate; ${lakh(o.cost_of_terms)} measured against 45 days`} />
      </div>

      {!o.statutory_applicable && o.statutory_reason && <Callout>{o.statutory_reason} Buyer behaviour and costs are still computed.</Callout>}
      {data.warnings.map((w) => <Callout key={w}>{w}</Callout>)}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Section title="Open balances by age" aside={`DSO ${days(o.dso_weighted)}`}>
          <Bars buckets={o.aging} capIndex={3} title="Open balances by days outstanding" />
          <p className="mt-2 text-xs text-muted">Red buckets are past 45 days. {pct(o.top_buyer_share)} of billing is one buyer; concentration index {o.hhi.toFixed(2)}.</p>
        </Section>

        <Section title="Buyers, ranked by what their delay costs you" aside={<a href={href.buyers} className="underline">All buyers</a>}>
          <table className="w-full text-sm">
            <thead>
              <tr className="ruled-head">
                <th className="py-1.5 text-left font-semibold">Buyer</th>
                <th className="py-1.5 text-right font-semibold">Pays in</th>
                <th className="hidden py-1.5 text-right font-semibold sm:table-cell">Agreed</th>
                <th className="hidden py-1.5 text-right font-semibold md:table-cell">Trend</th>
                <th className="py-1.5 text-right font-semibold">Cost of delay</th>
              </tr>
            </thead>
            <tbody className="ruled">
              {top.map((b) => (
                <tr key={b.slug}>
                  <td className="py-2"><a href={href.buyer(b.slug)} className="font-semibold underline-offset-2 hover:underline">{b.buyer}</a><div className="text-xs text-muted">{b.persona}</div></td>
                  <td className={`num py-2 text-right ${b.dso_weighted !== null && b.dso_weighted > 45 ? 'pen font-bold' : ''}`}>{days(b.dso_weighted)}</td>
                  <td className="num hidden py-2 text-right sm:table-cell">{b.typical_terms_days !== null ? `${b.typical_terms_days} d` : 'none'}</td>
                  <td className="hidden py-2 text-right md:table-cell"><Sparkline points={b.trend} /></td>
                  <td className="num py-2 text-right">{lakh(b.cost_of_delay)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      </div>

      <Section title="The rules this is computed under" aside={<span>Not legal advice</span>}>
        <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {(['msmed_s15', 'msmed_s16', 'it_43bh'] as const).map((k) => {
            const c = r.citations[k]
            return c && (
              <div key={k} className="carbon px-4 py-3">
                <p className="font-bold">{c.title}</p>
                <p className="mt-1">{c.text}</p>
                <a className="mt-1 inline-block underline" href={c.source} target="_blank" rel="noreferrer">Source</a>
              </div>
            )
          })}
        </div>
        <p className="mt-3 text-xs text-muted">{r.disclaimer} Bank rate {r.bank_rate_pct}% ({r.bank_rate_as_of}); change it in Settings.
          {' '}Recourse: <a className="underline" href={r.citations.samadhaan?.source} target="_blank" rel="noreferrer">MSME Samadhaan</a>.</p>
      </Section>
    </div>
  )
}

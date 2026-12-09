import { href } from '../../lib/route'
import { days, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Ruler, Section, Spinner } from '../ui'

export function BuyersPage({ analytics }: { analytics: AnalyticsState }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  return (
    <div className="grid gap-6">
      <h1 className="text-[1.9rem] font-extrabold tracking-tight">{data.buyers.length} buyers, by what their delay costs you</h1>
      <Section title="Days to pay against agreed terms and the 45-day limit">
        <div className="ruled">
          {data.buyers.map((b) => (
            <div key={b.slug} className="grid gap-x-6 gap-y-2 py-4 md:grid-cols-[14rem_minmax(0,1fr)_9rem]">
              <div>
                <a href={href.buyer(b.slug)} className="text-base font-bold underline-offset-2 hover:underline">{b.buyer}</a>
                <div className="text-sm text-muted">{b.persona}</div>
                <div className="num mt-1 text-xs text-muted">{b.invoices} invoices · {lakh(b.billed)} · {pct(b.concentration_share)} of billing</div>
              </div>
              <div className="pt-1">
                <Ruler actual={b.dso_weighted} agreed={b.typical_terms_days} label={`${b.buyer}: pays in ${days(b.dso_weighted)} against ${b.typical_terms_days ?? 'no'} agreed days`} />
              </div>
              <div className="num text-sm md:text-right">
                <div><span className={b.dso_weighted !== null && b.dso_weighted > 45 ? 'pen font-bold' : 'font-bold'}>{days(b.dso_weighted)}</span> to pay</div>
                <div className="text-muted">{lakh(b.cost_of_delay)} delay cost</div>
                {b.outstanding > 0 && <div className="text-muted">{lakh(b.outstanding)} open</div>}
              </div>
            </div>
          ))}
        </div>
      </Section>
    </div>
  )
}

import { ChevronRight } from 'lucide-react'
import { href } from '../../lib/route'
import { days, lakh, pct } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import { Badge, PageHeader, Ruler, Spinner } from '../ui'

const PERSONA_TONE: Record<string, 'good' | 'warn' | 'pen' | undefined> = {
  prompt: 'good', 'prompt, small': 'good', improving: 'good', deteriorating: 'pen', 'chronic late payer': 'pen', 'partial payer': 'warn',
}

export function BuyersPage({ analytics }: { analytics: AnalyticsState }) {
  const { data, busy } = analytics
  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  return (
    <div className="grid gap-5">
      <PageHeader title={`${data.buyers.length} buyers, ranked by what their delay costs you`} lead="The pin is how long each buyer actually takes to pay, amount-weighted. The blue tick is the agreed term; the red line is the 45 days the Act allows." />
      <div className="card">
        <div className="hidden gap-x-6 px-5 py-2.5 text-xs text-muted md:grid md:grid-cols-[16rem_minmax(0,1fr)_11rem_2rem]">
          <span>Buyer</span><span>Days to pay, 0 to 120</span><span className="text-right">Outcome</span><span />
        </div>
        <div className="ruled">
          {data.buyers.map((b) => {
            const late = b.dso_weighted !== null && b.dso_weighted > 45
            return (
              <a key={b.slug} href={href.buyer(b.slug)} className="grid items-center gap-x-6 gap-y-2 px-5 py-4 transition-colors hover:bg-[var(--color-surface-2)] md:grid-cols-[16rem_minmax(0,1fr)_11rem_2rem]">
                <div className="min-w-0">
                  <div className="truncate font-semibold">{b.buyer}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <Badge tone={PERSONA_TONE[b.persona]}>{b.persona}</Badge>
                    <span className="num text-xs text-muted">{b.invoices} inv · {lakh(b.billed)} · {pct(b.concentration_share)}</span>
                  </div>
                </div>
                <div className="pt-1">
                  <Ruler compact actual={b.dso_weighted} agreed={b.typical_terms_days} label={`${b.buyer}: pays in ${days(b.dso_weighted)} against ${b.typical_terms_days ?? 'no'} agreed days`} />
                </div>
                <div className="num text-sm md:text-right">
                  <div><span className={`font-semibold ${late ? 'pen' : ''}`}>{days(b.dso_weighted)}</span> <span className="text-muted">vs {b.typical_terms_days !== null ? `${b.typical_terms_days} d` : 'none'}</span></div>
                  <div className="text-muted">{lakh(b.cost_of_delay)} delay cost</div>
                  {b.outstanding > 0 && <div className="text-muted">{lakh(b.outstanding)} open</div>}
                </div>
                <ChevronRight className="hidden h-4 w-4 text-[var(--color-faint)] md:block" aria-hidden="true" />
              </a>
            )
          })}
        </div>
      </div>
    </div>
  )
}

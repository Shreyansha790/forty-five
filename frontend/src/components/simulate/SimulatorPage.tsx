import { useEffect, useRef, useState } from 'react'
import { ApiFailure, api } from '../../api'
import { days, inr, lakh } from '../../lib/format'
import { useLedger } from '../../store/ledger'
import type { AnalyticsState } from '../../store/useAnalytics'
import type { Scenario, SimulateResponse } from '../../types'
import { GapArea } from '../charts'
import { Callout, Field, Section, Spinner, Table } from '../ui'

const COLORS = ['var(--color-ink)', 'var(--color-good)', 'var(--color-carbon)', 'var(--color-warn)', 'var(--color-pen)', '#8a4fff', '#0b8a8a', '#c2185b']

interface Knobs { terms: number; discount: number; early: number; uptake: number; treds: number; loan: number }

export function SimulatorPage({ analytics, buyer }: { analytics: AnalyticsState; buyer?: string }) {
  const { invoices, settings } = useLedger()
  const [selBuyer, setSelBuyer] = useState(buyer ?? '')
  const [on, setOn] = useState<Record<string, boolean>>({ terms: true, early_pay: true, treds: true, loan: false })
  const [k, setK] = useState<Knobs>({ terms: 45, discount: 2, early: 10, uptake: 0.8, treds: settings.treds_rate_pct, loan: settings.borrowing_rate_pct })
  const [horizon, setHorizon] = useState(90)
  const [res, setRes] = useState<SimulateResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const seq = useRef(0)

  useEffect(() => {
    if (!invoices.length) return
    const scenarios: Scenario[] = []
    if (on.terms) scenarios.push({ kind: 'terms', label: `${k.terms}-day terms honoured`, terms_days: k.terms })
    if (on.early_pay) scenarios.push({ kind: 'early_pay', label: `${k.discount}% off if paid in ${k.early} days (${Math.round(k.uptake * 100)}% take it)`, discount_pct: k.discount, early_days: k.early, uptake: k.uptake })
    if (on.treds) scenarios.push({ kind: 'treds', label: `Discount every invoice on TReDS at ${k.treds}%`, rate_pct: k.treds })
    if (on.loan) scenarios.push({ kind: 'loan', label: `Fund the gap with a loan at ${k.loan}%`, rate_pct: k.loan })
    const mine = ++seq.current
    setBusy(true)
    const t = setTimeout(async () => {
      try {
        const r = await api.simulate(invoices, settings, scenarios, horizon, selBuyer || null)
        if (mine === seq.current) { setRes(r); setError(null) }
      } catch (e) {
        if (mine === seq.current) setError(e instanceof ApiFailure ? e.message : 'The simulation failed.')
      } finally {
        if (mine === seq.current) setBusy(false)
      }
    }, 350)
    return () => clearTimeout(t)
  }, [invoices, settings, on, k, horizon, selBuyer])

  const data = analytics.data
  if (!data) return <Spinner label="Waiting for the ledger" />
  const annualised = (k.discount / 100 / (1 - k.discount / 100)) * 365 / Math.max(1, (res?.typical_days ?? 60) - k.early)
  const set = (key: keyof Knobs) => (e: { target: { value: string } }) => setK((x) => ({ ...x, [key]: Number(e.target.value) }))

  return (
    <div className="grid gap-6">
      <div>
        <h1 className="text-[1.9rem] leading-tight font-extrabold tracking-tight sm:text-[2.3rem]">What better terms are worth to you</h1>
        <p className="mt-2 max-w-[46rem] text-lg text-muted">
          Each invoice creates a bill of {Math.round(settings.cost_ratio * 100)}% of its value that you pay {settings.payables_days} days later. The gap between that and when the buyer pays is money you must find.
          The simulator prices that gap at {settings.borrowing_rate_pct}% and compares it with the alternatives.
        </p>
      </div>

      <Section title="Scenarios" aside={<label className="flex items-center gap-2">Buyer <select className="input w-auto" value={selBuyer} onChange={(e) => setSelBuyer(e.target.value)}><option value="">All buyers</option>{data.buyers.map((b) => <option key={b.slug} value={b.buyer}>{b.buyer}</option>)}</select></label>}>
        <div className="flex flex-wrap gap-2">
          {([['terms', 'New payment terms'], ['early_pay', 'Early-payment discount'], ['treds', 'TReDS discounting'], ['loan', 'Working-capital loan']] as const).map(([id, label]) => (
            <button key={id} type="button" className="chip" aria-pressed={on[id]} onClick={() => setOn((o) => ({ ...o, [id]: !o[id] }))}>{label}</button>
          ))}
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Terms, days from acceptance (45 is the legal cap)"><input className="input num" type="number" min={1} max={120} value={k.terms} onChange={set('terms')} /></Field>
          <Field label={`Discount % for paying in N days (costs ${(100 * annualised).toFixed(1)}% a year against typical ${days(res?.typical_days ?? null)})`}>
            <div className="flex gap-2"><input className="input num" type="number" step={0.25} min={0} max={20} value={k.discount} onChange={set('discount')} /><input className="input num" type="number" min={1} max={60} value={k.early} onChange={set('early')} /></div>
          </Field>
          <Field label="Share of billing that takes the discount (0 to 1)"><input className="input num" type="number" step={0.1} min={0} max={1} value={k.uptake} onChange={set('uptake')} /></Field>
          <Field label="TReDS rate % / loan rate %"><div className="flex gap-2"><input className="input num" type="number" step={0.5} value={k.treds} onChange={set('treds')} /><input className="input num" type="number" step={0.5} value={k.loan} onChange={set('loan')} /></div></Field>
        </div>
        <div className="mt-3 flex items-center gap-3 text-sm text-muted">
          <label className="flex items-center gap-2">Project forward <input className="input num w-20" type="number" min={0} max={365} step={30} value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} /> days</label>
          {busy && <span role="status">recomputing…</span>}
        </div>
      </Section>

      {error && <Callout tone="pen">{error}</Callout>}

      {res && (
        <>
          <Section title="Money you had to find, week by week" aside="solid = today; dashed = scenarios">
            <GapArea title="Funding gap over time by scenario" series={res.results.map((r, i) => ({ label: r.label, points: r.series, color: COLORS[i % COLORS.length] }))} />
            <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs">
              {res.results.map((r, i) => <li key={r.label} className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: COLORS[i % COLORS.length] }} />{r.label}</li>)}
            </ul>
          </Section>

          <Section title="What each scenario costs over the period">
            <Table head={['Scenario', 'Peak gap', 'Days in deficit', 'Financing', 'Discount / fees', 'Total', 'Annualised', 'Saving']}
              rows={res.results.map((r) => [r.label, lakh(r.peak_gap), r.days_in_deficit, inr(r.financing_cost), inr(r.explicit_cost), <strong key="t">{inr(r.total_cost)}</strong>, `${r.annualised_pct}%`,
                r.kind === 'baseline' ? '—' : <span key="s" className={r.saving_vs_baseline >= 0 ? 'good font-bold' : 'pen font-bold'}>{r.saving_vs_baseline >= 0 ? '' : '−'}{inr(Math.abs(r.saving_vs_baseline))}</span>])} />
            <p className="mt-2 text-xs text-muted">Annualised = total cost ÷ amount billed in the window, scaled to a year. Open invoices are assumed to settle at each buyer's typical days to pay.</p>
          </Section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Section title="Largest discount worth offering each buyer" aside="to be paid by day 10">
              <Table head={['Buyer', 'Pays in', 'Days gained', 'Break-even', 'Offer']}
                rows={res.breakeven.map((b) => [b.buyer, days(b.typical_days), b.accelerated_days, `${b.max_discount_pct}%`, <strong key="o">{b.offered_discount_pct}%</strong>])} />
              <p className="mt-2 text-xs text-muted">Break-even d* = x ÷ (1 + x), x = borrowing rate × days gained ÷ 365. The offer keeps {Math.round((1 - data.rules.discount_share_offered) * 100)}% of that as margin.</p>
            </Section>
            <Section title="Formulas">
              <dl className="carbon grid gap-2 px-4 py-3 text-xs">
                {Object.entries(res.formulas).map(([k2, v]) => <div key={k2}><dt className="font-bold">{k2.replace(/_/g, ' ')}</dt><dd>{v}</dd></div>)}
                <div><dt className="font-bold">worked example</dt><dd>2/10 net 60: (0.02 ÷ 0.98) × 365 ÷ 50 = 14.90% a year. Cheaper than 20% borrowing, dearer than 9% TReDS.</dd></div>
              </dl>
            </Section>
          </div>
        </>
      )}
    </div>
  )
}

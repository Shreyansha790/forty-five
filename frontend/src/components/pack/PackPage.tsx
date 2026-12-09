import { useEffect, useRef, useState } from 'react'
import { ApiFailure, api } from '../../api'
import { downloadText } from '../../exportPack'
import { href } from '../../lib/route'
import { fmtDate, slugify } from '../../lib/format'
import { useLedger } from '../../store/ledger'
import type { AnalyticsState } from '../../store/useAnalytics'
import type { Pack, Proposal } from '../../types'
import { Callout, Field, Spinner } from '../ui'

export function PackPage({ analytics, slug }: { analytics: AnalyticsState; slug: string }) {
  const { invoices, settings } = useLedger()
  const [proposal, setProposal] = useState<Proposal>({ terms_days: 45, early_pay_days: 10, discount_pct: null, offer_treds: true })
  const [pack, setPack] = useState<Pack | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const seq = useRef(0)
  const buyer = analytics.data?.buyers.find((b) => b.slug === slug)

  useEffect(() => {
    if (!buyer) return
    const mine = ++seq.current
    setBusy(true)
    const t = setTimeout(async () => {
      try {
        const p = await api.pack(invoices, settings, buyer.buyer, proposal)
        if (mine === seq.current) { setPack(p); setError(null) }
      } catch (e) {
        if (mine === seq.current) setError(e instanceof ApiFailure ? e.message : 'Could not build the pack.')
      } finally {
        if (mine === seq.current) setBusy(false)
      }
    }, 300)
    return () => clearTimeout(t)
  }, [invoices, settings, proposal, buyer])

  if (!analytics.data) return <Spinner label="Waiting for the ledger" />
  if (!buyer) return <Callout tone="pen">No buyer matches this address. <a className="underline" href={href.buyers}>Back to buyers</a>.</Callout>

  return (
    <div className="grid gap-6">
      <div className="no-print flex flex-wrap items-end justify-between gap-4">
        <div>
          <a href={href.buyer(slug)} className="text-sm text-muted underline">{buyer.buyer}</a>
          <h1 className="text-[1.9rem] leading-tight font-extrabold tracking-tight">Negotiation pack</h1>
          <p className="mt-1 text-muted">One page of facts and a cover note. Adjust the proposal; the text follows.</p>
        </div>
        <div className="flex gap-3">
          <button type="button" className="btn" disabled={!pack} onClick={() => pack && downloadText(`terms-proposal-${slugify(pack.buyer)}.md`, pack.markdown)}>Download .md</button>
          <button type="button" className="btn btn-primary" disabled={!pack} onClick={() => window.print()}>Print</button>
        </div>
      </div>

      <section className="no-print sheet grid gap-3 p-5 sm:grid-cols-4">
        <Field label="Proposed terms, days (max 45)"><input className="input num" type="number" min={1} max={45} value={proposal.terms_days} onChange={(e) => setProposal({ ...proposal, terms_days: Number(e.target.value) })} /></Field>
        <Field label="Early-payment within, days"><input className="input num" type="number" min={1} max={44} value={proposal.early_pay_days} onChange={(e) => setProposal({ ...proposal, early_pay_days: Number(e.target.value) })} /></Field>
        <Field label="Discount % (blank = 80% of break-even)"><input className="input num" type="number" step={0.25} min={0} max={20} value={proposal.discount_pct ?? ''} placeholder="auto" onChange={(e) => setProposal({ ...proposal, discount_pct: e.target.value === '' ? null : Number(e.target.value) })} /></Field>
        <label className="flex items-center gap-2 self-end text-sm"><input type="checkbox" className="check" checked={proposal.offer_treds} onChange={(e) => setProposal({ ...proposal, offer_treds: e.target.checked })} /> Mention TReDS</label>
      </section>

      {error && <Callout tone="pen">{error}</Callout>}
      {busy && !pack && <Spinner label="Writing" />}

      {pack && (
        <article className={`sheet sheet-stack a4 ${busy ? 'opacity-70' : ''}`} aria-busy={busy}>
          <header className="mb-6 border-b-2 border-[var(--color-ink)] pb-3">
            <p className="text-sm text-muted">{pack.supplier} · {fmtDate(pack.as_of)}</p>
            <h2 className="text-2xl font-extrabold tracking-tight">{pack.title}</h2>
          </header>
          {pack.sections.map((s) => (
            <section key={s.heading} className="mb-5">
              <h3 className="mb-1.5 text-base font-bold">{s.heading}</h3>
              {s.kind === 'table' ? (
                <table className="w-full text-sm">
                  <tbody className="ruled">{s.rows.map((r, i) => <tr key={i}><td className="w-[42%] py-1 pr-3 text-muted">{r[0]}</td><td className="py-1 font-medium">{r[1]}</td></tr>)}</tbody>
                </table>
              ) : (
                s.body.split('\n\n').map((p, i) => <p key={i} className="mb-2 text-[0.95rem] leading-relaxed">{p}</p>)
              )}
            </section>
          ))}
          <section className="mb-5 border-t border-[var(--color-line)] pt-4">
            <h3 className="mb-1.5 text-base font-bold">Cover note</h3>
            {pack.cover_note.split('\n\n').map((p, i) => <p key={i} className="mb-2 text-[0.95rem] leading-relaxed whitespace-pre-line">{p}</p>)}
          </section>
          <footer className="text-xs text-muted">
            <p>{pack.disclaimer}</p>
            <p className="mt-1">Written by the {pack.writer} writer. Sources: {['msmed_s15', 'msmed_s16', 'it_43bh', 'samadhaan'].map((k) => analytics.data!.rules.citations[k]?.title).filter(Boolean).join('; ')}.</p>
          </footer>
        </article>
      )}
    </div>
  )
}

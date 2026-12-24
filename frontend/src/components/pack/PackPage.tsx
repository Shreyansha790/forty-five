import { useEffect, useRef, useState } from 'react'
import { Download, Printer } from 'lucide-react'
import { ApiFailure, api } from '../../api'
import { downloadText } from '../../exportPack'
import { href } from '../../lib/route'
import { fmtDate, slugify } from '../../lib/format'
import { useLedger } from '../../store/ledger'
import type { AnalyticsState } from '../../store/useAnalytics'
import type { Pack, Proposal } from '../../types'
import { Callout, Field, PageHeader, Spinner } from '../ui'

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
  if (!buyer) return <Callout tone="pen">No buyer matches this address. <a className="link" href={href.buyers}>Back to buyers</a>.</Callout>

  return (
    <div className="grid gap-5">
      <div className="no-print">
        <PageHeader eyebrow={<a href={href.buyer(slug)} className="link">{buyer.buyer}</a>} title="Negotiation pack" lead="One page of facts and a cover note. Adjust the proposal; the text follows."
          actions={<>
            <button type="button" className="btn" disabled={!pack} onClick={() => pack && downloadText(`terms-proposal-${slugify(pack.buyer)}.md`, pack.markdown)}><Download aria-hidden="true" />Download .md</button>
            <button type="button" className="btn btn-primary" disabled={!pack} onClick={() => window.print()}><Printer aria-hidden="true" />Print</button>
          </>} />
      </div>

      <div className="grid gap-5 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <aside className="no-print card self-start">
          <div className="card-head"><h2 className="card-title">Proposal</h2>{busy && <span className="card-aside" role="status">updating…</span>}</div>
          <div className="card-body grid gap-4">
            <Field label="Proposed terms, days (max 45)"><input className="input num" type="number" min={1} max={45} value={proposal.terms_days} onChange={(e) => setProposal({ ...proposal, terms_days: Number(e.target.value) })} /></Field>
            <Field label="Early-payment within, days"><input className="input num" type="number" min={1} max={44} value={proposal.early_pay_days} onChange={(e) => setProposal({ ...proposal, early_pay_days: Number(e.target.value) })} /></Field>
            <Field label="Discount % (blank = 80% of break-even)"><input className="input num" type="number" step={0.25} min={0} max={20} value={proposal.discount_pct ?? ''} placeholder="auto" onChange={(e) => setProposal({ ...proposal, discount_pct: e.target.value === '' ? null : Number(e.target.value) })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="check" checked={proposal.offer_treds} onChange={(e) => setProposal({ ...proposal, offer_treds: e.target.checked })} /> Mention TReDS as an option</label>
            <p className="text-xs text-muted">The pack never says “you owe”. It states what the Act provides and what you propose.</p>
          </div>
        </aside>

        <div className="min-w-0">
          {error && <Callout tone="pen">{error}</Callout>}
          {busy && !pack && <Spinner label="Writing" />}
          {pack && (
            <article className={`card a4 transition-opacity ${busy ? 'opacity-60' : ''}`} aria-busy={busy}>
              <header className="mb-6 border-b border-[var(--color-ink)] pb-3">
                <p className="text-sm text-muted">{pack.supplier} · {fmtDate(pack.as_of)}</p>
                <h2 className="mt-1 text-xl font-semibold tracking-tight">{pack.title}</h2>
              </header>
              {pack.sections.map((s) => (
                <section key={s.heading} className="mb-5">
                  <h3 className="mb-1.5 text-[0.95rem] font-semibold">{s.heading}</h3>
                  {s.kind === 'table' ? (
                    <table className="w-full text-sm">
                      <tbody className="ruled">{s.rows.map((r, i) => <tr key={i}><td className="w-[42%] py-1.5 pr-3 text-muted">{r[0]}</td><td className="num py-1.5 font-medium">{r[1]}</td></tr>)}</tbody>
                    </table>
                  ) : (
                    s.body.split('\n\n').map((p, i) => <p key={i} className="mb-2 text-[0.925rem] leading-relaxed text-[var(--color-ink-2)]">{p}</p>)
                  )}
                </section>
              ))}
              <section className="mb-5 border-t border-[var(--color-line)] pt-4">
                <h3 className="mb-1.5 text-[0.95rem] font-semibold">Cover note</h3>
                {pack.cover_note.split('\n\n').map((p, i) => <p key={i} className="mb-2 text-[0.925rem] leading-relaxed whitespace-pre-line text-[var(--color-ink-2)]">{p}</p>)}
              </section>
              <footer className="text-xs text-muted">
                <p>{pack.disclaimer}</p>
                <p className="mt-1">Written by the {pack.writer} writer. Sources: {['msmed_s15', 'msmed_s16', 'it_43bh', 'samadhaan'].map((k) => analytics.data!.rules.citations[k]?.title).filter(Boolean).join('; ')}.</p>
              </footer>
            </article>
          )}
        </div>
      </div>
    </div>
  )
}

import { useState } from 'react'
import { api, ApiFailure } from '../../api'
import { href } from '../../lib/route'
import { ledger } from '../../store/ledger'
import { Callout } from '../ui'

const COPY: Record<string, { title: string; blurb: string }> = {
  buyers: { title: 'Buyers', blurb: 'Each buyer on a 0 to 120 day ruler: how long they actually take to pay against the agreed terms and the 45-day line, with the trend and what the delay costs you.' },
  buyer: { title: 'Buyer detail', blurb: 'Monthly trend, days-to-pay distribution and the s.43B(h) position by financial year for one buyer.' },
  invoices: { title: 'Invoices', blurb: 'Every invoice with its statutory position: days late, s.16 interest with the working shown, and s.43B(h) status.' },
  simulate: { title: 'Simulator', blurb: 'What the funding gap costs today and under 45-day terms, an early-payment discount, TReDS or a loan, with the break-even discount per buyer.' },
  pack: { title: 'Negotiation pack', blurb: 'A one-page payment-terms proposal for a named buyer that cites the Act and the buyer\u2019s own exposure.' },
}

export function EmptyPage({ page }: { page: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const c = COPY[page] ?? COPY.buyers

  async function loadDemo() {
    setBusy(true)
    setError(null)
    try {
      const d = await api.demo()
      ledger.loadDemo(d.invoices, d.settings)
    } catch (e) {
      setError(e instanceof ApiFailure ? e.message : 'Could not load the demo ledger.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="sheet p-6 sm:p-8">
      <h1 className="text-2xl font-extrabold tracking-tight">{c.title}</h1>
      <p className="mt-2 max-w-[40rem] text-muted">{c.blurb}</p>
      <p className="mt-5 font-semibold">Nothing is loaded yet. This page fills in as soon as there is a ledger.</p>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <button type="button" className="btn btn-primary" onClick={loadDemo} disabled={busy}>{busy ? 'Loading…' : 'Load the demo ledger'}</button>
        <a href={href.data} className="underline">Import your own CSV, XLSX, PDF or DOCX</a>
      </div>
      {error && <div className="mt-4"><Callout tone="pen">{error}</Callout></div>}
    </section>
  )
}

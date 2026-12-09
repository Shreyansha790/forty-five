import { useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { ApiFailure, api, validateFile } from '../../api'
import { href } from '../../lib/route'
import { fmtDate, inr } from '../../lib/format'
import { ledger, useLedger } from '../../store/ledger'
import type { ImportResponse, Invoice, ParseResponse } from '../../types'
import { HeroStrip } from '../charts'
import { Callout, Section, Spinner } from '../ui'
import { InvoiceReview } from './InvoiceReview'

type Job =
  | { id: number; name: string; state: 'busy' }
  | { id: number; name: string; state: 'error'; message: string }
  | { id: number; name: string; state: 'imported'; result: ImportResponse; added: number; replaced: number }
  | { id: number; name: string; state: 'parsed'; result: ParseResponse }

const KINDS = ['csv', 'xlsx', 'pdf', 'docx']

export function DataPage({ hero = false }: { hero?: boolean }) {
  const { invoices, settings, demo } = useLedger()
  const [jobs, setJobs] = useState<Job[]>([])
  const [over, setOver] = useState(false)
  const [demoBusy, setDemoBusy] = useState(false)
  const [demoError, setDemoError] = useState<string | null>(null)
  const seq = useRef(0)
  const fileInput = useRef<HTMLInputElement>(null)

  function patch(id: number, next: Partial<Job>) {
    setJobs((js) => js.map((j) => (j.id === id ? ({ ...j, ...next } as Job) : j)))
  }

  async function handleFiles(files: FileList | File[]) {
    for (const file of Array.from(files)) {
      const id = ++seq.current
      const bad = validateFile(file, KINDS)
      if (bad) {
        setJobs((js) => [{ id, name: file.name, state: 'error', message: bad }, ...js])
        continue
      }
      setJobs((js) => [{ id, name: file.name, state: 'busy' }, ...js])
      const ext = file.name.split('.').pop()!.toLowerCase()
      try {
        if (ext === 'csv' || ext === 'xlsx') {
          const result = await api.importLedger(file)
          const { added, replaced } = ledger.addInvoices(result.invoices, `${ext}:${file.name}`)
          patch(id, { state: 'imported', result, added, replaced })
        } else {
          const result = await api.parseInvoice(file, settings.supplier.gstin)
          patch(id, { state: 'parsed', result })
        }
      } catch (e) {
        patch(id, { state: 'error', message: e instanceof ApiFailure ? e.message : 'Something went wrong reading this file.' })
      }
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setOver(false)
    if (e.dataTransfer.files.length) void handleFiles(e.dataTransfer.files)
  }

  async function loadDemo() {
    setDemoBusy(true)
    setDemoError(null)
    try {
      const d = await api.demo()
      ledger.loadDemo(d.invoices, d.settings)
      window.location.hash = href.overview
    } catch (e) {
      setDemoError(e instanceof ApiFailure ? e.message : 'Could not load the demo ledger.')
    } finally {
      setDemoBusy(false)
    }
  }

  function addReviewed(jobId: number, inv: Invoice) {
    ledger.addInvoices([inv], inv.source)
    setJobs((js) => js.filter((j) => j.id !== jobId))
  }

  const sources = [...new Set(invoices.map((i) => i.source))]

  return (
    <div className="grid gap-6">
      {hero && (
        <section className="grid items-center gap-x-12 gap-y-8 pt-4 pb-6 lg:grid-cols-[minmax(0,6fr)_minmax(0,6fr)] lg:pt-8">
          <div>
            <h1 className="text-[2.4rem] leading-[1.02] font-extrabold tracking-tight sm:text-[3.1rem]">
              Your buyers owe you<br />within <span className="pen">45 days</span>.<br />Show them the arithmetic.
            </h1>
            <p className="mt-5 max-w-[34rem] text-lg text-muted">
              Drop in your sales ledger. Forty-Five works out how each buyer really pays, what the delay costs you, what the MSMED Act and
              s.43B(h) say about every late invoice, and writes the terms proposal. Runs on your machine; nothing is uploaded.
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-4">
              <button type="button" className="btn btn-primary" onClick={loadDemo} disabled={demoBusy}>
                {demoBusy ? 'Loading…' : 'Load the demo ledger'}
              </button>
              <span className="text-sm text-muted">6 buyers, 18 months, one micro supplier</span>
            </div>
            {demoError && <div className="mt-4"><Callout tone="pen">{demoError}</Callout></div>}
          </div>
          <div className="sheet sheet-stack p-5">
            <p className="mb-3 text-sm text-muted">Days to pay, actual (bar) against agreed (blue tick)</p>
            <HeroStrip />
          </div>
        </section>
      )}

      <Section title={hero ? 'Or start with your own ledger' : 'Add data'} aside="CSV or XLSX for the ledger; PDF or DOCX for single invoices">
        <div
          className={`drop p-8 text-center ${over ? 'over' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setOver(true) }}
          onDragLeave={() => setOver(false)}
          onDrop={onDrop}
        >
          <p className="text-base">Drop files here, or <button type="button" className="underline" onClick={() => fileInput.current?.click()}>choose files</button>.</p>
          <p className="mt-2 text-sm text-muted">
            A ledger needs a buyer name, invoice number, invoice date and amount per row. Payment date and amount, credit days, taxable value,
            PO and GSTIN are read when present. Rows that share an invoice number become one invoice with several payments, as Tally exports them.
          </p>
          <input ref={fileInput} type="file" multiple accept=".csv,.xlsx,.pdf,.docx" className="hidden"
            onChange={(e) => { if (e.target.files) void handleFiles(e.target.files); e.target.value = '' }} />
        </div>
        {!hero && (
          <p className="mt-3 text-sm text-muted">
            Try the samples in the project's <code>samples/</code> folder: <code>sample_ledger.csv</code>, <code>sample_ledger.xlsx</code>, and the invoice PDFs.
            {' '}{invoices.length === 0 && <button type="button" className="underline" onClick={loadDemo}>Or load the demo ledger.</button>}
          </p>
        )}
      </Section>

      {jobs.map((j) => (
        <section key={j.id} className="sheet p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="font-bold">{j.name}</h3>
            {j.state === 'busy' && <Spinner label="Reading" />}
          </div>
          {j.state === 'error' && <div className="mt-3"><Callout tone="pen">{j.message}</Callout></div>}
          {j.state === 'imported' && (
            <div className="mt-3 grid gap-3 text-sm">
              <p>
                <strong>{j.added}</strong> invoices added{j.replaced ? `, ${j.replaced} already present and refreshed` : ''}, from {j.result.rows_read} rows
                {j.result.rows_skipped ? `, ${j.result.rows_skipped} skipped` : ''}.
              </p>
              <p className="text-muted">
                Columns read: {Object.entries(j.result.columns_detected).map(([k, v]) => `${v} → ${k.replace('_', ' ')}`).join(' · ')}
              </p>
              {j.result.warnings.length > 0 && (
                <details className="carbon px-4 py-3">
                  <summary className="cursor-pointer">{j.result.warnings.length} warnings</summary>
                  <ul className="mt-2 grid gap-1">{j.result.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
                </details>
              )}
            </div>
          )}
          {j.state === 'parsed' && (
            <InvoiceReview result={j.result} source={`${j.name.split('.').pop()!.toLowerCase()}:${j.name}`}
              onAdd={(inv) => addReviewed(j.id, inv)} onDiscard={() => setJobs((js) => js.filter((x) => x.id !== j.id))} />
          )}
        </section>
      ))}

      {invoices.length > 0 && (
        <Section title="What is loaded" aside={demo ? 'Demo data. Importing your own file replaces the demo flag but keeps the demo rows until you clear them.' : undefined}>
          <table className="w-full text-sm">
            <thead><tr className="ruled-head"><th className="py-1.5 text-left font-semibold">Source</th><th className="py-1.5 text-right font-semibold">Invoices</th><th className="py-1.5 text-right font-semibold">Billed</th><th className="py-1.5 text-right font-semibold">Dates</th><th className="py-1.5" /></tr></thead>
            <tbody className="ruled">
              {sources.map((s) => {
                const rows = invoices.filter((i) => i.source === s)
                const dates = rows.map((i) => i.invoice_date).sort()
                return (
                  <tr key={s}>
                    <td className="py-1.5">{s.replace(/^[a-z]+:/, '')}</td>
                    <td className="num py-1.5 text-right">{rows.length}</td>
                    <td className="num py-1.5 text-right">{inr(rows.reduce((a, i) => a + i.amount, 0))}</td>
                    <td className="num py-1.5 text-right">{fmtDate(dates[0])} to {fmtDate(dates[dates.length - 1])}</td>
                    <td className="py-1.5 text-right"><button type="button" className="underline pen" onClick={() => ledger.removeSource(s)}>Remove</button></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Section>
      )}
    </div>
  )
}

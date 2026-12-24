import { useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { CheckCircle2, FileSpreadsheet, FileText, Lock, Scale, Trash2, UploadCloud } from 'lucide-react'
import { ApiFailure, api, validateFile } from '../../api'
import { href } from '../../lib/route'
import { fmtDate, inr } from '../../lib/format'
import { ledger, useLedger } from '../../store/ledger'
import type { ImportResponse, Invoice, ParseResponse } from '../../types'
import { HeroStrip } from '../charts'
import { Callout, PageHeader, Section } from '../ui'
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

  const dropzone = (
    <div className={`drop p-8 text-center ${over ? 'over' : ''}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true) }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}>
      <div className="icon-tile mx-auto"><UploadCloud aria-hidden="true" /></div>
      <p className="mt-3 text-base font-medium">Drop files here, or <button type="button" className="link" onClick={() => fileInput.current?.click()}>choose files</button></p>
      <p className="mx-auto mt-1 max-w-xl text-sm text-muted">
        CSV or XLSX for the ledger (Tally, Zoho or Excel exports); PDF or DOCX for single invoices. A ledger needs a buyer name, invoice number, invoice date and amount per row. Payment date and amount, credit days, taxable value, PO and GSTIN are read when present.
      </p>
      <input ref={fileInput} type="file" multiple accept=".csv,.xlsx,.pdf,.docx" className="hidden"
        onChange={(e) => { if (e.target.files) void handleFiles(e.target.files); e.target.value = '' }} />
    </div>
  )

  return (
    <div className="grid gap-5">
      {hero ? (
        <>
          <section className="grid items-center gap-x-12 gap-y-8 py-4 lg:grid-cols-[minmax(0,6fr)_minmax(0,6fr)] lg:py-8">
            <div>
              <span className="badge badge-info badge-plain">For Udyam-registered micro and small suppliers</span>
              <h1 className="mt-4 text-[2rem] leading-[1.1] font-semibold tracking-tight sm:text-[2.6rem]">
                Your buyers owe you within <span className="pen">45 days</span>. Show them the arithmetic.
              </h1>
              <p className="mt-4 max-w-[34rem] text-[1.05rem] text-muted">
                Drop in your sales ledger. Forty-Five works out how each buyer really pays, what the delay costs you, what the MSMED Act and s.43B(h) say about every late invoice, and writes the terms proposal.
              </p>
              <div className="mt-6 flex flex-wrap items-center gap-3">
                <button type="button" className="btn btn-primary btn-lg" onClick={loadDemo} disabled={demoBusy}>{demoBusy ? 'Loading…' : 'Load the demo ledger'}</button>
                <button type="button" className="btn btn-lg" onClick={() => fileInput.current?.click()}><UploadCloud aria-hidden="true" />Import my ledger</button>
              </div>
              <p className="mt-3 text-sm text-muted">Demo: 6 buyers, 18 months, one micro supplier.</p>
              {demoError && <div className="mt-4"><Callout tone="pen">{demoError}</Callout></div>}
            </div>
            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between text-sm"><span className="font-medium">Days to pay, three buyers</span><span className="text-xs text-muted">bar = actual · tick = agreed</span></div>
              <HeroStrip />
            </div>
          </section>

          <div className="grid gap-3 sm:grid-cols-3">
            {[
              { Icon: Scale, title: 'Every invoice against the Act', body: 's.15 deadline, s.16 compound interest with the working shown, s.43B(h) status by financial year.' },
              { Icon: FileText, title: 'A proposal you can send', body: 'One neutral page per buyer that cites the sections and the buyer’s own exposure. Print or download.' },
              { Icon: Lock, title: 'Nothing leaves your device', body: 'The ledger stays in this browser. The service computes and returns; it stores nothing and needs no login.' },
            ].map(({ Icon, title, body }) => (
              <div key={title} className="card flex gap-3 p-4">
                <div className="icon-tile"><Icon aria-hidden="true" /></div>
                <div><div className="font-semibold">{title}</div><p className="mt-0.5 text-sm text-muted">{body}</p></div>
              </div>
            ))}
          </div>

          <Section title="Or start with your own ledger">{dropzone}</Section>
        </>
      ) : (
        <>
          <PageHeader title="Data" lead="Import ledgers and invoices. Everything stays in this browser." />
          <Section title="Add data">
            {dropzone}
            <p className="mt-3 text-sm text-muted">
              Try the samples in the project's <code className="mono">samples/</code> folder: <code className="mono">sample_ledger.csv</code>, <code className="mono">sample_ledger.xlsx</code>, and the invoice PDFs.
              {' '}{invoices.length === 0 && <button type="button" className="link" onClick={loadDemo}>Or load the demo ledger.</button>}
            </p>
          </Section>
        </>
      )}

      {jobs.map((j) => (
        <section key={j.id} className="card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 font-semibold">{/\.(csv|xlsx)$/i.test(j.name) ? <FileSpreadsheet className="h-4 w-4 text-[var(--color-muted)]" aria-hidden="true" /> : <FileText className="h-4 w-4 text-[var(--color-muted)]" aria-hidden="true" />}{j.name}</h3>
            {j.state === 'busy' && <span className="text-sm text-muted" role="status">Reading…</span>}
            {j.state === 'imported' && <span className="badge badge-good">Imported</span>}
          </div>
          {j.state === 'error' && <div className="mt-3"><Callout tone="pen">{j.message}</Callout></div>}
          {j.state === 'imported' && (
            <div className="mt-3 grid gap-2 text-sm">
              <p className="flex items-start gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 flex-none text-[var(--color-good)]" aria-hidden="true" /><span>
                <strong>{j.added}</strong> invoices added{j.replaced ? `, ${j.replaced} already present and refreshed` : ''}, from {j.result.rows_read} rows
                {j.result.rows_skipped ? `, ${j.result.rows_skipped} skipped` : ''}.</span>
              </p>
              <p className="text-xs text-muted">
                Columns read: {Object.entries(j.result.columns_detected).map(([k, v]) => `${v} → ${k.replace('_', ' ')}`).join(' · ')}
              </p>
              {j.result.warnings.length > 0 && (
                <details className="panel px-4 py-3 text-sm">
                  <summary className="cursor-pointer font-medium">{j.result.warnings.length} warnings</summary>
                  <ul className="mt-2 grid gap-1 text-[var(--color-ink-2)]">{j.result.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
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
        <Section title="What is loaded" aside={demo ? 'Demo data. Importing your own file keeps the demo rows until you remove them.' : undefined} flush>
          <table className="table">
            <thead><tr><th>Source</th><th className="r">Invoices</th><th className="r">Billed</th><th className="r">Dates</th><th /></tr></thead>
            <tbody>
              {sources.map((s) => {
                const rows = invoices.filter((i) => i.source === s)
                const dates = rows.map((i) => i.invoice_date).sort()
                return (
                  <tr key={s}>
                    <td className="font-medium">{s.replace(/^[a-z]+:/, '')}</td>
                    <td className="num r">{rows.length}</td>
                    <td className="num r">{inr(rows.reduce((a, i) => a + i.amount, 0))}</td>
                    <td className="num r whitespace-nowrap">{fmtDate(dates[0])} to {fmtDate(dates[dates.length - 1])}</td>
                    <td className="r"><button type="button" className="btn btn-sm btn-ghost btn-danger" onClick={() => ledger.removeSource(s)}><Trash2 aria-hidden="true" />Remove</button></td>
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

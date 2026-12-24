import { useState } from 'react'
import { makeId } from '../../store/ledger'
import type { Invoice, ParseResponse } from '../../types'
import { confidenceClass } from '../../lib/format'
import { Field } from '../ui'

const LABELS: Record<string, string> = {
  buyer: 'Buyer', buyer_gstin: 'Buyer GSTIN', invoice_no: 'Invoice number', invoice_date: 'Invoice date', due_date: 'Due date',
  terms_days: 'Credit days', amount: 'Amount (incl. GST)', taxable_value: 'Taxable value', po_no: 'PO number',
}

export function InvoiceReview({ result, source, onAdd, onDiscard }: { result: ParseResponse; source: string; onAdd: (inv: Invoice) => void; onDiscard: () => void }) {
  const base = result.invoice ?? { id: '', buyer: '', invoice_no: '', invoice_date: '', amount: 0, payments: [], source }
  const [form, setForm] = useState<Invoice>({ ...base, source, payments: [] })
  const [paidDate, setPaidDate] = useState('')
  const [paidAmount, setPaidAmount] = useState('')
  const [err, setErr] = useState<string | null>(null)

  const conf = (k: string) => result.fields[k]?.confidence ?? 0
  const cls = (_k: string) => 'input input-review'
  const borderColor = (k: string) => {
    if (!result.fields[k]) return 'var(--color-hl-miss)'
    const c = conf(k)
    return c >= 0.8 ? 'var(--color-hl-exact)' : c >= 0.5 ? 'var(--color-hl-near)' : 'var(--color-hl-miss)'
  }
  const set = (k: keyof Invoice, v: unknown) => setForm((f) => ({ ...f, [k]: v }))

  function submit() {
    if (!form.buyer.trim() || !form.invoice_no.trim() || !form.invoice_date || !(form.amount > 0)) {
      setErr('Buyer, invoice number, invoice date and a positive amount are needed.')
      return
    }
    const payments = paidDate && Number(paidAmount) > 0 ? [{ date: paidDate, amount: Number(paidAmount) }] : paidDate ? [{ date: paidDate, amount: form.amount }] : []
    if (payments.some((p) => p.date < form.invoice_date)) {
      setErr('The payment date is before the invoice date.')
      return
    }
    onAdd({ ...form, id: makeId(form), payments, terms_days: form.terms_days === null || form.terms_days === undefined || (form.terms_days as unknown) === '' ? null : Number(form.terms_days) })
  }

  return (
    <div className="mt-3 grid gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div>
        <p className="mb-3 text-sm">
          {result.needs_review
            ? <>Some fields were read with low confidence. Check the ones with a <span className="hl hl-near">amber</span> or <span className="hl hl-miss">red</span> edge, then add the invoice.</>
            : <>Every core field was read with good confidence. Check once, then add the invoice.</>}
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={LABELS.buyer}><input className={cls('buyer')} style={{ borderLeftColor: borderColor('buyer') }} value={form.buyer} onChange={(e) => set('buyer', e.target.value)} /></Field>
          <Field label={LABELS.buyer_gstin}><input className="input input-review font-mono" style={{ borderLeftColor: borderColor('buyer_gstin') }} value={form.buyer_gstin ?? ''} onChange={(e) => set('buyer_gstin', e.target.value.toUpperCase() || null)} /></Field>
          <Field label={LABELS.invoice_no}><input className="input input-review" style={{ borderLeftColor: borderColor('invoice_no') }} value={form.invoice_no} onChange={(e) => set('invoice_no', e.target.value)} /></Field>
          <Field label={LABELS.invoice_date}><input className="input input-review" style={{ borderLeftColor: borderColor('invoice_date') }} type="date" value={form.invoice_date} onChange={(e) => set('invoice_date', e.target.value)} /></Field>
          <Field label={LABELS.amount}><input className="input input-review num" style={{ borderLeftColor: borderColor('amount') }} type="number" step="0.01" value={form.amount || ''} onChange={(e) => set('amount', Number(e.target.value))} /></Field>
          <Field label={LABELS.taxable_value}><input className="input input-review num" style={{ borderLeftColor: borderColor('taxable_value') }} type="number" step="0.01" value={form.taxable_value ?? ''} onChange={(e) => set('taxable_value', e.target.value ? Number(e.target.value) : null)} /></Field>
          <Field label={LABELS.terms_days}><input className="input input-review num" style={{ borderLeftColor: borderColor('terms_days') }} type="number" value={form.terms_days ?? ''} onChange={(e) => set('terms_days', e.target.value === '' ? null : Number(e.target.value))} placeholder="blank = no written terms" /></Field>
          <Field label={LABELS.due_date}><input className="input input-review" style={{ borderLeftColor: borderColor('due_date') }} type="date" value={form.due_date ?? ''} onChange={(e) => set('due_date', e.target.value || null)} /></Field>
          <Field label={LABELS.po_no}><input className="input input-review" style={{ borderLeftColor: borderColor('po_no') }} value={form.po_no ?? ''} onChange={(e) => set('po_no', e.target.value || null)} /></Field>
          <Field label="Delivery or acceptance date (optional; the 45 days count from here)"><input className="input" type="date" value={form.delivery_date ?? ''} onChange={(e) => set('delivery_date', e.target.value || null)} /></Field>
          <Field label="Paid on (optional)"><input className="input" type="date" value={paidDate} onChange={(e) => setPaidDate(e.target.value)} /></Field>
          <Field label="Amount paid (blank = in full)"><input className="input num" type="number" step="0.01" value={paidAmount} onChange={(e) => setPaidAmount(e.target.value)} /></Field>
        </div>
        {err && <p className="pen mt-3 text-sm" role="alert">{err}</p>}
        <div className="mt-4 flex gap-3">
          <button type="button" className="btn btn-primary" onClick={submit}>Add to ledger</button>
          <button type="button" className="btn" onClick={onDiscard}>Discard</button>
        </div>
      </div>
      <div className="panel max-h-[28rem] overflow-auto px-4 py-3 text-xs leading-relaxed">
        <p className="mb-2 font-semibold text-[var(--color-ink)]">What the parser read, and where</p>
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
          {Object.entries(result.fields).map(([k, f]) => (
            <div key={k} className="contents">
              <dt className="font-medium text-[var(--color-ink)]">{LABELS[k] ?? k}</dt>
              <dd><span className={`hl ${confidenceClass(f.confidence)}`}>{String(f.value)}</span> <span className="text-muted">{Math.round(f.confidence * 100)}% · “{f.evidence.slice(0, 90)}”</span></dd>
            </div>
          ))}
        </dl>
        {result.supplier_gstin && <p className="mt-3 opacity-80">Issuer GSTIN taken as {result.supplier_gstin}. Set yours in Settings if this is wrong.</p>}
        <details className="mt-3">
          <summary className="cursor-pointer">Raw text</summary>
          <pre className="mono mt-2 whitespace-pre-wrap text-[11px]">{result.raw_text.slice(0, 6000)}</pre>
        </details>
      </div>
    </div>
  )
}

import { useMemo, useState } from 'react'
import { downloadText, toCsv } from '../../exportPack'
import { href } from '../../lib/route'
import { STATUS_LABEL, TAX_LABEL, fmtDate, inr } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import type { InvoiceRow } from '../../types'
import { Section, Spinner } from '../ui'

type SortKey = 'invoice_date' | 'amount' | 'outstanding' | 'days' | 'interest'

export function InvoicesPage({ analytics, buyer, status }: { analytics: AnalyticsState; buyer?: string; status?: string }) {
  const { data, busy } = analytics
  const [fBuyer, setFBuyer] = useState(buyer ?? '')
  const [fStatus, setFStatus] = useState(status ?? '')
  const [fFy, setFFy] = useState('')
  const [sort, setSort] = useState<SortKey>('invoice_date')
  const [desc, setDesc] = useState(true)
  const [open, setOpen] = useState<string | null>(null)

  const rows = useMemo(() => {
    if (!data) return []
    let r = data.invoices
    if (fBuyer) r = r.filter((i) => i.buyer_slug === fBuyer)
    if (fStatus === 'breach_all') r = r.filter((i) => i.statutory.breached)
    else if (fStatus) r = r.filter((i) => i.status === fStatus)
    if (fFy) r = r.filter((i) => i.tax.incurred_fy_label === fFy)
    const key = (i: InvoiceRow) => sort === 'days' ? (i.days_to_pay ?? i.days_outstanding) : sort === 'interest' ? i.statutory.interest_accrued : i[sort]
    return [...r].sort((a, b) => {
      const x = key(a), y = key(b)
      const c = typeof x === 'string' ? x.localeCompare(y as string) : (x as number) - (y as number)
      return desc ? -c : c
    })
  }, [data, fBuyer, fStatus, fFy, sort, desc])

  if (!data) return <Spinner label={busy ? 'Analysing the ledger' : 'Waiting for data'} />
  const fys = [...new Set(data.invoices.map((i) => i.tax.incurred_fy_label))].sort()
  const totals = rows.reduce((a, i) => ({ amount: a.amount + i.amount, out: a.out + i.outstanding, int: a.int + i.statutory.interest_accrued }), { amount: 0, out: 0, int: 0 })

  function header(label: string, k: SortKey, right = true) {
    const active = sort === k
    return (
      <th className={`py-1.5 pr-3 font-semibold ${right ? 'text-right' : 'text-left'}`}>
        <button type="button" className={active ? 'underline' : ''} onClick={() => { if (active) setDesc(!desc); else { setSort(k); setDesc(true) } }}>
          {label}{active ? (desc ? ' ↓' : ' ↑') : ''}
        </button>
      </th>
    )
  }

  function exportCsv() {
    const out = [['Buyer', 'Invoice no', 'Invoice date', 'Amount', 'Paid', 'Outstanding', 'Status', 'Acceptance', 'Deadline (Act)', 'Contractual due', 'Settled on', 'Late days', 'Interest s.16', '43B(h) status', 'FY'],
      ...rows.map((i) => [i.buyer, i.invoice_no, i.invoice_date, i.amount, i.paid, i.outstanding, STATUS_LABEL[i.status], i.statutory.acceptance_day, i.statutory.deadline,
        i.statutory.contractual_due ?? '', i.statutory.settled_on ?? '', i.statutory.late_days, i.statutory.interest_accrued, TAX_LABEL[i.tax.status], i.tax.incurred_fy_label])]
    downloadText('fortyfive-invoices.csv', toCsv(out), 'text/csv')
  }

  return (
    <div className="grid gap-6">
      <h1 className="text-[1.9rem] font-extrabold tracking-tight">{rows.length} invoices · {inr(totals.amount)} billed · {inr(totals.out)} open{totals.int > 0 ? ` · ${inr(totals.int)} interest under the Act` : ''}</h1>
      <Section title="Every invoice, with its statutory position" aside={<button type="button" className="underline" onClick={exportCsv}>Download CSV</button>}>
        <div className="mb-4 flex flex-wrap gap-3 text-sm">
          <select className="input w-auto" value={fBuyer} onChange={(e) => setFBuyer(e.target.value)} aria-label="Buyer">
            <option value="">All buyers</option>
            {data.buyers.map((b) => <option key={b.slug} value={b.slug}>{b.buyer}</option>)}
          </select>
          <select className="input w-auto" value={fStatus} onChange={(e) => setFStatus(e.target.value)} aria-label="Status">
            <option value="">All statuses</option>
            <option value="breach_all">Past 45 days (paid or open)</option>
            {Object.entries(STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select className="input w-auto" value={fFy} onChange={(e) => setFFy(e.target.value)} aria-label="Financial year">
            <option value="">All years</option>
            {fys.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[56rem] text-sm">
            <thead>
              <tr className="ruled-head">
                <th className="py-1.5 pr-3 text-left font-semibold">Buyer / invoice</th>
                {header('Date', 'invoice_date')}
                {header('Amount', 'amount')}
                {header('Open', 'outstanding')}
                {header('Days', 'days')}
                <th className="py-1.5 pr-3 text-left font-semibold">Status</th>
                {header('Interest', 'interest')}
                <th className="py-1.5 text-left font-semibold">43B(h)</th>
              </tr>
            </thead>
            <tbody className="ruled">
              {rows.map((i) => {
                const s = i.statutory
                const isOpen = open === i.id
                const late = s.breached
                return (
                  <InvoiceRows key={i.id} i={i} isOpen={isOpen} late={late} toggle={() => setOpen(isOpen ? null : i.id)} />
                )
              })}
            </tbody>
          </table>
        </div>
        {rows.length === 0 && <p className="mt-3 text-sm text-muted">No invoices match these filters.</p>}
      </Section>
    </div>
  )
}

function InvoiceRows({ i, isOpen, late, toggle }: { i: InvoiceRow; isOpen: boolean; late: boolean; toggle: () => void }) {
  const s = i.statutory
  const t = i.tax
  return (
    <>
      <tr className={isOpen ? 'bg-[var(--color-carbon-paper)]' : ''}>
        <td className="py-2 pr-3">
          <button type="button" className="text-left" onClick={toggle} aria-expanded={isOpen}>
            <span className="font-semibold">{i.invoice_no}</span>
            <div className="text-xs text-muted"><a href={href.buyer(i.buyer_slug)} className="hover:underline">{i.buyer}</a></div>
          </button>
        </td>
        <td className="num py-2 pr-3 text-right">{fmtDate(i.invoice_date)}</td>
        <td className="num py-2 pr-3 text-right">{inr(i.amount)}</td>
        <td className="num py-2 pr-3 text-right">{i.outstanding ? inr(i.outstanding) : '—'}</td>
        <td className={`num py-2 pr-3 text-right ${late ? 'pen font-bold' : ''}`}>{i.days_to_pay ?? `${i.days_outstanding}+`}</td>
        <td className="py-2 pr-3">
          {i.status === 'breach' ? <span className="stamp stamp-sm pen">PAST 45</span> : <span className={i.status === 'settled_late' || i.status === 'overdue' ? 'warn' : i.status === 'settled' ? 'good' : ''}>{STATUS_LABEL[i.status]}</span>}
        </td>
        <td className={`num py-2 pr-3 text-right ${s.interest_accrued ? 'pen' : ''}`}>{s.applicable ? (s.interest_accrued ? inr(s.interest_accrued) : '—') : 'n/a'}</td>
        <td className={`py-2 text-xs ${t.status === 'deferred' || t.status === 'lost_for_fy_open' ? 'pen' : t.status === 'at_risk_open' ? 'warn' : ''}`}>{TAX_LABEL[t.status]}</td>
      </tr>
      {isOpen && (
        <tr>
          <td colSpan={8} className="pb-4">
            <div className="carbon grid gap-3 px-4 py-3 text-xs leading-relaxed md:grid-cols-2">
              <div>
                <p className="font-bold">How the deadline was set</p>
                <p>Acceptance day {fmtDate(s.acceptance_day)} → {s.agreed_days !== null ? `agreed ${s.agreed_days} days` : 'no written terms, so 15 days'}{s.terms_exceed_cap ? ', capped at 45 by s.15' : ''} → deadline {fmtDate(s.deadline)}, appointed day {fmtDate(s.appointed_day)}.</p>
                {s.contractual_due && s.contractual_due !== s.deadline && <p>Contractual due date {fmtDate(s.contractual_due)}.</p>}
                <p>{s.settled_on ? `Settled ${fmtDate(s.settled_on)}` : 'Still open'}{s.late_days ? `, ${s.late_days} days past the deadline` : ', within the deadline'}.</p>
                {!s.applicable && <p className="mt-1">{s.reason}</p>}
              </div>
              <div>
                {s.applicable && s.segments.length > 0 && (
                  <>
                    <p className="font-bold">Interest under s.16 at {s.interest_rate_pa_pct}% ({(s.interest_rate_pa_pct / 12).toFixed(3)}% a month)</p>
                    <table className="mt-1 w-full">
                      <tbody>
                        {s.segments.map((g, k) => (
                          <tr key={k}>
                            <td className="pr-2">{fmtDate(g.start, false)} to {fmtDate(g.end)}</td>
                            <td className="num pr-2 text-right">{inr(g.principal)}</td>
                            <td className="pr-2">{g.months} m + {g.stub_days} d</td>
                            <td className="num text-right">{inr(g.interest, 2)}</td>
                          </tr>
                        ))}
                        <tr className="font-bold"><td colSpan={3}>Total</td><td className="num text-right">{inr(s.interest_accrued, 2)}</td></tr>
                      </tbody>
                    </table>
                    <p className="mt-1 opacity-80">principal × ((1 + m)^months × (1 + rate × stub/365) − 1); each part payment starts a new segment on the reduced balance.</p>
                  </>
                )}
                <p className="mt-2 font-bold">s.43B(h), {t.incurred_fy_label}</p>
                <p>{t.note}{t.basis_includes_gst && t.status !== 'not_applicable' ? ' Basis includes GST because no taxable value was given.' : ''}</p>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

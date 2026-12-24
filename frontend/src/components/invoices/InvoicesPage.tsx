import { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, ChevronUp, Download } from 'lucide-react'
import { downloadText, toCsv } from '../../exportPack'
import { href } from '../../lib/route'
import { STATUS_LABEL, TAX_LABEL, fmtDate, inr } from '../../lib/format'
import type { AnalyticsState } from '../../store/useAnalytics'
import type { InvoiceRow } from '../../types'
import { Badge, PageHeader, Spinner, type Tone } from '../ui'

type SortKey = 'invoice_date' | 'amount' | 'outstanding' | 'days' | 'interest'

const STATUS_TONE: Record<string, Tone> = { open: 'info', overdue: 'warn', breach: 'pen', settled: 'good', settled_late: 'warn' }
const TAX_TONE: Record<string, Tone> = { within_limit: 'good', paid_late_same_fy: undefined, at_risk_open: 'warn', deferred: 'pen', lost_for_fy_open: 'pen', not_applicable: undefined }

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
      <th className={right ? 'r' : ''}>
        <button type="button" className="sort-btn" data-active={active} onClick={() => { if (active) setDesc(!desc); else { setSort(k); setDesc(true) } }}>
          {label}{active ? (desc ? <ChevronDown className="h-3.5 w-3.5" aria-label="descending" /> : <ChevronUp className="h-3.5 w-3.5" aria-label="ascending" />) : null}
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
    <div className="grid gap-5">
      <PageHeader title="Invoices" lead="Every invoice with its statutory position. Open a row to see how the deadline and the interest were computed."
        actions={<button type="button" className="btn" onClick={exportCsv}><Download aria-hidden="true" />Download CSV</button>} />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="card kpi"><div className="kpi-label">Showing</div><div className="kpi-value">{rows.length}</div><div className="kpi-hint">of {data.invoices.length} invoices</div></div>
        <div className="card kpi"><div className="kpi-label">Billed · open</div><div className="kpi-value">{inr(totals.amount)}</div><div className="kpi-hint">{inr(totals.out)} still open</div></div>
        <div className="card kpi kpi-pen"><div className="kpi-label">Interest under the Act</div><div className="kpi-value">{totals.int > 0 ? inr(totals.int) : '—'}</div><div className="kpi-hint">s.16, on the rows shown</div></div>
      </div>

      <section className="card">
        <div className="flex flex-wrap gap-2 px-4 py-3">
          <select className="input input-auto" value={fBuyer} onChange={(e) => setFBuyer(e.target.value)} aria-label="Buyer">
            <option value="">All buyers</option>
            {data.buyers.map((b) => <option key={b.slug} value={b.slug}>{b.buyer}</option>)}
          </select>
          <select className="input input-auto" value={fStatus} onChange={(e) => setFStatus(e.target.value)} aria-label="Status">
            <option value="">All statuses</option>
            <option value="breach_all">Past 45 days (paid or open)</option>
            {Object.entries(STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select className="input input-auto" value={fFy} onChange={(e) => setFFy(e.target.value)} aria-label="Financial year">
            <option value="">All years</option>
            {fys.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
          {(fBuyer || fStatus || fFy) && <button type="button" className="btn btn-ghost" onClick={() => { setFBuyer(''); setFStatus(''); setFFy('') }}>Clear filters</button>}
        </div>
        <div className="overflow-x-auto border-t border-[var(--color-line)]">
          <table className="table min-w-[58rem]">
            <thead>
              <tr>
                <th>Invoice</th>
                {header('Date', 'invoice_date')}
                {header('Amount', 'amount')}
                {header('Open', 'outstanding')}
                {header('Days', 'days')}
                <th>Status</th>
                {header('Interest', 'interest')}
                <th>43B(h)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((i) => <InvoiceRows key={i.id} i={i} isOpen={open === i.id} toggle={() => setOpen(open === i.id ? null : i.id)} />)}
            </tbody>
          </table>
        </div>
        {rows.length === 0 && <p className="px-4 py-6 text-center text-sm text-muted">No invoices match these filters.</p>}
      </section>
    </div>
  )
}

function InvoiceRows({ i, isOpen, toggle }: { i: InvoiceRow; isOpen: boolean; toggle: () => void }) {
  const s = i.statutory
  const t = i.tax
  const late = s.breached
  return (
    <>
      <tr className={isOpen ? 'bg-[var(--color-surface-2)]' : ''}>
        <td>
          <button type="button" className="flex items-start gap-1.5 text-left" onClick={toggle} aria-expanded={isOpen}>
            {isOpen ? <ChevronDown className="mt-0.5 h-4 w-4 flex-none text-[var(--color-faint)]" aria-hidden="true" /> : <ChevronRight className="mt-0.5 h-4 w-4 flex-none text-[var(--color-faint)]" aria-hidden="true" />}
            <span>
              <span className="mono font-medium">{i.invoice_no}</span>
              <span className="block text-xs text-muted"><a href={href.buyer(i.buyer_slug)} className="hover:underline">{i.buyer}</a></span>
            </span>
          </button>
        </td>
        <td className="num r whitespace-nowrap">{fmtDate(i.invoice_date)}</td>
        <td className="num r">{inr(i.amount)}</td>
        <td className="num r">{i.outstanding ? inr(i.outstanding) : '—'}</td>
        <td className={`num r ${late ? 'pen font-semibold' : ''}`}>{i.days_to_pay ?? `${i.days_outstanding}+`}</td>
        <td><Badge tone={STATUS_TONE[i.status]}>{STATUS_LABEL[i.status]}</Badge></td>
        <td className={`num r ${s.interest_accrued ? 'pen' : ''}`}>{s.applicable ? (s.interest_accrued ? inr(s.interest_accrued) : '—') : 'n/a'}</td>
        <td><Badge tone={TAX_TONE[t.status]} plain>{TAX_LABEL[t.status]}</Badge></td>
      </tr>
      {isOpen && (
        <tr>
          <td colSpan={8} className="!bg-[var(--color-surface-2)] !pt-0">
            <div className="grid gap-4 rounded-lg border border-[var(--color-line)] bg-white px-4 py-3 text-xs leading-relaxed text-[var(--color-ink-2)] md:grid-cols-2">
              <div>
                <p className="font-semibold text-[var(--color-ink)]">How the deadline was set</p>
                <p className="mt-1">Acceptance day {fmtDate(s.acceptance_day)} → {s.agreed_days !== null ? `agreed ${s.agreed_days} days` : 'no written terms, so 15 days'}{s.terms_exceed_cap ? ', capped at 45 by s.15' : ''} → deadline {fmtDate(s.deadline)}, appointed day {fmtDate(s.appointed_day)}.</p>
                {s.contractual_due && s.contractual_due !== s.deadline && <p>Contractual due date {fmtDate(s.contractual_due)}.</p>}
                <p>{s.settled_on ? `Settled ${fmtDate(s.settled_on)}` : 'Still open'}{s.late_days ? `, ${s.late_days} days past the deadline` : ', within the deadline'}.</p>
                {!s.applicable && <p className="mt-1">{s.reason}</p>}
                <p className="mt-3 font-semibold text-[var(--color-ink)]">s.43B(h), {t.incurred_fy_label}</p>
                <p className="mt-1">{t.note}{t.basis_includes_gst && t.status !== 'not_applicable' ? ' Basis includes GST because no taxable value was given.' : ''}</p>
              </div>
              <div>
                {s.applicable && s.segments.length > 0 && (
                  <>
                    <p className="font-semibold text-[var(--color-ink)]">Interest under s.16 at {s.interest_rate_pa_pct}% ({(s.interest_rate_pa_pct / 12).toFixed(3)}% a month)</p>
                    <table className="mt-1 w-full">
                      <tbody>
                        {s.segments.map((g, k) => (
                          <tr key={k} className="border-b border-[var(--color-line)] last:border-0">
                            <td className="py-1 pr-2 whitespace-nowrap">{fmtDate(g.start, false)} to {fmtDate(g.end)}</td>
                            <td className="num py-1 pr-2 text-right">{inr(g.principal)}</td>
                            <td className="num py-1 pr-2 whitespace-nowrap">{g.months} m + {g.stub_days} d</td>
                            <td className="num py-1 text-right">{inr(g.interest, 2)}</td>
                          </tr>
                        ))}
                        <tr className="font-semibold text-[var(--color-ink)]"><td colSpan={3} className="pt-1.5">Total</td><td className="num pt-1.5 text-right">{inr(s.interest_accrued, 2)}</td></tr>
                      </tbody>
                    </table>
                    <p className="mono mt-2 text-[11px] text-muted">principal × ((1 + m)^months × (1 + rate × stub/365) − 1); each part payment starts a new segment on the reduced balance.</p>
                  </>
                )}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

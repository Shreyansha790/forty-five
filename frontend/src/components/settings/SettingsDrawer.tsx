import { useEffect } from 'react'
import { ledger, useLedger } from '../../store/ledger'
import type { UdyamCategory } from '../../types'
import { X } from 'lucide-react'
import { Field } from '../ui'

export function SettingsDrawer({ onClose }: { onClose: () => void }) {
  const { settings, invoices } = useLedger()
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const s = settings
  const num = (key: 'bank_rate_pct' | 'borrowing_rate_pct' | 'treds_rate_pct' | 'payables_days' | 'cost_ratio', step = 0.1, min = 0, max = 100) => (
    <input className="input num" type="number" step={step} min={min} max={max} value={s[key]}
      onChange={(e) => { const v = Number(e.target.value); if (!Number.isNaN(v)) ledger.setSettings({ [key]: v }) }} />
  )
  const interest = (3 * s.bank_rate_pct).toFixed(2)

  return (
    <>
      <div className="scrim no-print" onClick={onClose} />
      <aside className="drawer card no-print p-6" role="dialog" aria-label="Settings">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Settings</h2>
          <button type="button" className="btn btn-sm" onClick={onClose}><X aria-hidden="true" />Done</button>
        </div>

        <h3 className="mb-2 text-xs font-semibold text-muted">Who you are</h3>
        <div className="grid gap-3">
          <Field label="Business name">
            <input className="input" value={s.supplier.name} onChange={(e) => ledger.setSettings({ supplier: { ...s.supplier, name: e.target.value } })} />
          </Field>
          <Field label="Your GSTIN (helps the invoice parser tell your GSTIN from the buyer's)">
            <input className="input font-mono" value={s.supplier.gstin ?? ''} maxLength={15}
              onChange={(e) => ledger.setSettings({ supplier: { ...s.supplier, gstin: e.target.value.toUpperCase() || null } })} />
          </Field>
          <Field label="Udyam category">
            <select className="input" value={s.supplier.udyam_category}
              onChange={(e) => ledger.setSettings({ supplier: { ...s.supplier, udyam_category: e.target.value as UdyamCategory } })}>
              <option value="micro">Micro</option>
              <option value="small">Small</option>
              <option value="medium">Medium (no delayed-payment protection)</option>
              <option value="none">Not registered</option>
            </select>
          </Field>
          <Field label="Registered on Udyam since (invoices before this are not covered)">
            <input className="input" type="date" value={s.supplier.udyam_from ?? ''}
              onChange={(e) => ledger.setSettings({ supplier: { ...s.supplier, udyam_from: e.target.value || null } })} />
          </Field>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="check" checked={s.supplier.is_trader}
              onChange={(e) => ledger.setSettings({ supplier: { ...s.supplier, is_trader: e.target.checked } })} />
            <span>We are a trader (registered on Udyam for priority-sector lending only; the Act's delayed-payment protection does not extend to traders)</span>
          </label>
        </div>

        <h3 className="mt-6 mb-2 text-xs font-semibold text-muted">Rates and dates</h3>
        <div className="grid gap-3">
          <Field label="As-of date (leave empty for today)">
            <input className="input" type="date" value={s.as_of ?? ''} onChange={(e) => ledger.setSettings({ as_of: e.target.value || null })} />
          </Field>
          <Field label={`RBI bank rate, % per year (statutory interest = 3 × this = ${interest}%)`}>{num('bank_rate_pct', 0.05, 0, 50)}</Field>
          <Field label="What you pay to borrow working capital, % per year">{num('borrowing_rate_pct', 0.5)}</Field>
          <Field label="TReDS discount rate you are offered, % per year">{num('treds_rate_pct', 0.5)}</Field>
          <Field label="Days after an invoice by which you must pay your own suppliers">{num('payables_days', 1, 0, 365)}</Field>
          <Field label="Share of an invoice that is your own input cost (0 to 1)">{num('cost_ratio', 0.05, 0, 1)}</Field>
        </div>

        <h3 className="mt-6 mb-2 text-xs font-semibold text-muted">Data</h3>
        <p className="mb-2 text-sm text-muted">{invoices.length} invoices are stored in this browser only. Nothing is sent anywhere except to the local analysis service.</p>
        <button type="button" className="btn btn-danger" onClick={() => { if (confirm('Remove every invoice from this browser?')) { ledger.clear(); onClose() } }}>
          Clear all invoices
        </button>
      </aside>
    </>
  )
}

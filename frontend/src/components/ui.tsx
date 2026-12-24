import type { ReactNode } from 'react'
import { AlertCircle, Info } from 'lucide-react'

export type Tone = 'pen' | 'good' | 'warn' | 'info' | undefined

export function Kpi({ value, label, tone, hint }: { value: ReactNode; label: string; tone?: Tone; hint?: string }) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {hint && <div className="kpi-hint">{hint}</div>}
    </div>
  )
}

export function Badge({ children, tone, plain }: { children: ReactNode; tone?: Tone; plain?: boolean }) {
  return <span className={`badge ${tone ? `badge-${tone}` : ''} ${plain ? 'badge-plain' : ''}`}>{children}</span>
}

/** Kept for older call sites; renders as a neutral badge. */
export function Stamp({ children }: { children: ReactNode; small?: boolean; tone?: string }) {
  return <span className="stamp">{children}</span>
}

export function Callout({ children, tone = 'carbon' }: { children: ReactNode; tone?: 'carbon' | 'pen' }) {
  const danger = tone === 'pen'
  return (
    <div className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm ${danger ? 'border-[var(--color-pen)]/30 bg-[var(--color-pen-soft)] text-[var(--color-pen)]' : 'border-[var(--color-line)] bg-[var(--color-surface-2)] text-[var(--color-ink-2)]'}`}
      role={danger ? 'alert' : undefined}>
      {danger ? <AlertCircle className="mt-0.5 h-4 w-4 flex-none" /> : <Info className="mt-0.5 h-4 w-4 flex-none text-[var(--color-muted)]" />}
      <div>{children}</div>
    </div>
  )
}

export function Spinner({ label = 'Working' }: { label?: string }) {
  return (
    <div className="grid gap-3" role="status" aria-label={label}>
      <div className="card kpi-group grid sm:grid-cols-3">
        <div className="skeleton h-24" /><div className="skeleton h-24" /><div className="skeleton h-24" />
      </div>
      <div className="skeleton h-64" />
      <span className="text-sm text-muted">{label}…</span>
    </div>
  )
}

/** A 0..120 day ruler with the agreed terms, the 45-day cap and the actual position marked. */
export function Ruler({ actual, agreed, cap = 45, max = 120, label, compact = false }: { actual: number | null; agreed: number | null; cap?: number; max?: number; label?: string; compact?: boolean }) {
  const p = (d: number) => `${Math.min(100, Math.max(0, (d / max) * 100))}%`
  const t1 = (cap / max) * 100
  const t2 = agreed && agreed > cap ? (agreed / max) * 100 : Math.min(100, ((cap + 15) / max) * 100)
  const late = actual !== null && actual > cap
  return (
    <div className={compact ? 'pt-1 pb-5' : 'pt-2 pb-7'} style={{ ['--t1' as string]: `${t1}%`, ['--t2' as string]: `${t2}%` }}>
      <div className="ruler" role="img" aria-label={label ?? `Pays in ${actual ?? '?'} days against ${agreed ?? 'no'} agreed days; the Act allows ${cap}.`}>
        <span className="ruler-mark cap" style={{ left: p(cap) }} />
        <span className="ruler-label pen" style={{ left: p(cap) }}>{cap} d</span>
        {agreed !== null && agreed !== cap && (
          <>
            <span className="ruler-mark agreed" style={{ left: p(agreed) }} />
            {!compact && <span className="ruler-label" style={{ left: p(agreed), marginTop: 22, color: 'var(--color-accent)' }}>{agreed} d agreed</span>}
          </>
        )}
        {!compact && <span className="ruler-label" style={{ left: 0, transform: 'none' }}>0</span>}
        {!compact && <span className="ruler-label" style={{ left: '100%', transform: 'translateX(-100%)' }}>{max} d</span>}
        {actual !== null && <span className={`ruler-pin ${late ? 'late' : ''}`} style={{ left: p(actual) }} title={`${Math.round(actual)} days`} />}
      </div>
    </div>
  )
}

export function Table({ head, rows, className = '' }: { head: ReactNode[]; rows: ReactNode[][]; className?: string }) {
  return (
    <div className="table-wrap">
      <table className={`table ${className}`}>
        <thead>
          <tr>{head.map((h, i) => <th key={i} className={i > 0 ? 'r' : ''}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{r.map((c, j) => <td key={j} className={j > 0 ? 'num r' : ''}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Section({ title, aside, children, flush = false }: { title: string; aside?: ReactNode; children: ReactNode; flush?: boolean }) {
  return (
    <section className="card">
      <div className="card-head">
        <h2 className="card-title">{title}</h2>
        {aside && <div className="card-aside">{aside}</div>}
      </div>
      <div className={flush ? 'px-0 pb-0 pt-2' : 'card-body'}>{children}</div>
    </section>
  )
}

export function PageHeader({ eyebrow, title, lead, actions }: { eyebrow?: ReactNode; title: ReactNode; lead?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        {eyebrow && <div className="mb-1 text-sm text-muted">{eyebrow}</div>}
        <h1 className="page-title">{title}</h1>
        {lead && <p className="page-lead">{lead}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function Field({ label, children, className = '' }: { label: string; children: ReactNode; className?: string }) {
  return (
    <label className={`field ${className}`}>
      <span>{label}</span>
      {children}
    </label>
  )
}

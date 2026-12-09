import type { ReactNode } from 'react'

export function Kpi({ value, label, tone, hint }: { value: ReactNode; label: string; tone?: 'pen' | 'good' | 'warn'; hint?: string }) {
  return (
    <div className="sheet kpi" title={hint}>
      <div className={`kpi-value num ${tone ?? ''}`}>{value}</div>
      <div className="kpi-label">{label}</div>
    </div>
  )
}

export function Stamp({ children, small, tone = 'pen' }: { children: ReactNode; small?: boolean; tone?: 'pen' | 'good' | 'ink' }) {
  const color = tone === 'pen' ? 'pen' : tone === 'good' ? 'good' : ''
  return <span className={`stamp ${small ? 'stamp-sm' : ''} ${color}`}>{children}</span>
}

export function Callout({ children, tone = 'carbon' }: { children: ReactNode; tone?: 'carbon' | 'pen' }) {
  return (
    <div className={`${tone === 'carbon' ? 'carbon' : 'sheet pen'} px-4 py-3 text-sm`} role={tone === 'pen' ? 'alert' : undefined}>
      {children}
    </div>
  )
}

export function Spinner({ label = 'Working' }: { label?: string }) {
  return <span className="text-sm text-muted" role="status">{label}…</span>
}

/** A 0..120 day ruler with the agreed terms, the 45-day cap and the actual position marked. */
export function Ruler({ actual, agreed, cap = 45, max = 120, label }: { actual: number | null; agreed: number | null; cap?: number; max?: number; label?: string }) {
  const p = (d: number) => `${Math.min(100, Math.max(0, (d / max) * 100))}%`
  const t1 = (cap / max) * 100
  const t2 = agreed && agreed > cap ? (agreed / max) * 100 : Math.min(100, ((cap + 15) / max) * 100)
  return (
    <div className="pb-5" style={{ ['--t1' as string]: `${t1}%`, ['--t2' as string]: `${t2}%` }}>
      <div className="ruler" role="img" aria-label={label ?? `Pays in ${actual ?? '?'} days against ${agreed ?? 'no'} agreed days; the Act allows ${cap}.`}>
        <span className="ruler-mark cap" style={{ left: p(cap) }} />
        <span className="ruler-label" style={{ left: p(cap) }}>{cap} d · Act</span>
        {agreed !== null && agreed !== cap && (
          <>
            <span className="ruler-mark agreed" style={{ left: p(agreed) }} />
            <span className="ruler-label" style={{ left: p(agreed), marginTop: 18 }}>{agreed} d agreed</span>
          </>
        )}
        {actual !== null && <span className="ruler-pin" style={{ left: p(actual) }} title={`${Math.round(actual)} days`} />}
      </div>
    </div>
  )
}

export function Table({ head, rows, className = '' }: { head: ReactNode[]; rows: ReactNode[][]; className?: string }) {
  return (
    <table className={`w-full text-sm ${className}`}>
      <thead>
        <tr className="ruled-head">
          {head.map((h, i) => <th key={i} className={`py-1.5 pr-3 text-left font-semibold ${i > 0 ? 'text-right' : ''}`}>{h}</th>)}
        </tr>
      </thead>
      <tbody className="ruled">
        {rows.map((r, i) => (
          <tr key={i}>
            {r.map((c, j) => <td key={j} className={`py-1.5 pr-3 align-top ${j > 0 ? 'num text-right' : ''}`}>{c}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function Section({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="sheet p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-bold tracking-tight">{title}</h2>
        {aside && <div className="text-sm text-muted">{aside}</div>}
      </div>
      {children}
    </section>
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


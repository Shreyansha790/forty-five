/* Hand-rolled SVG charts. Each one carries role="img" and a hidden data table for screen readers. */
import type { Bucket, TrendPoint } from '../types'
import { fmtMonth, inr, lakh } from '../lib/format'

const INK = 'var(--color-primary)'
const MUTED = 'var(--color-muted)'
const LINE = 'var(--color-line)'
const PEN = 'var(--color-pen)'
const CARBON = 'var(--color-accent)'
const MONO = 'var(--font-mono)'

function HiddenTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="sr-only">
      <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
    </table>
  )
}

/** Horizontal bars, one per bucket; buckets past the cap index are drawn in pen red. */
export function Bars({ buckets, capIndex = 3, by = 'amount', title }: { buckets: Bucket[]; capIndex?: number; by?: 'amount' | 'count'; title: string }) {
  const values = buckets.map((b) => (by === 'amount' ? b.amount : b.count))
  const max = Math.max(1, ...values)
  const rowH = 24
  const w = 420
  const labelW = 64
  const h = buckets.length * rowH
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label={title} style={{ maxHeight: h }}>
        {buckets.map((b, i) => {
          const v = values[i]
          const bw = ((w - labelW - 90) * v) / max
          const late = i >= capIndex
          return (
            <g key={b.label} transform={`translate(0 ${i * rowH})`}>
              <text x={labelW - 8} y={rowH / 2 + 4} textAnchor="end" fontSize="11" fill={MUTED} fontFamily={MONO}>{b.label} d</text>
              <rect x={labelW} y={5} width={Math.max(bw, v > 0 ? 2 : 0)} height={rowH - 10} rx="3" fill={late ? PEN : INK} opacity={late ? 0.9 : 1} />
              <text x={labelW + bw + 6} y={rowH / 2 + 4} fontSize="11" fill="var(--color-ink)" fontFamily={MONO}>
                {by === 'amount' ? lakh(v) : v}{by === 'amount' && b.count ? ` · ${b.count}` : ''}
              </text>
            </g>
          )
        })}
      </svg>
      <HiddenTable head={['Bucket', 'Count', 'Amount']} rows={buckets.map((b) => [b.label, b.count, inr(b.amount)])} />
    </figure>
  )
}

/** Monthly average days-to-pay with the 45-day rule and the agreed terms drawn as lines. */
export function TrendLine({ points, agreed, cap = 45, title }: { points: TrendPoint[]; agreed: number | null; cap?: number; title: string }) {
  const w = 520
  const h = 180
  const padL = 36
  const padB = 24
  const padT = 10
  const pts = points.filter((p) => p.avg_days_to_pay !== null)
  const maxY = Math.max(cap + 15, agreed ?? 0, ...pts.map((p) => p.avg_days_to_pay ?? 0)) * 1.1
  const x = (i: number) => padL + (points.length > 1 ? (i * (w - padL - 10)) / (points.length - 1) : (w - padL) / 2)
  const y = (v: number) => padT + (h - padT - padB) * (1 - v / maxY)
  const path = points.map((p, i) => (p.avg_days_to_pay === null ? null : `${x(i)},${y(p.avg_days_to_pay)}`)).filter(Boolean)
  const d = path.length ? 'M' + path.join(' L') : ''
  const ticks = [0, 30, 60, 90, 120].filter((t) => t <= maxY)
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label={title}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={w - 10} y1={y(t)} y2={y(t)} stroke={LINE} strokeWidth="1" />
            <text x={padL - 6} y={y(t) + 4} textAnchor="end" fontSize="10" fill={MUTED}>{t}</text>
          </g>
        ))}
        <line x1={padL} x2={w - 10} y1={y(cap)} y2={y(cap)} stroke={PEN} strokeWidth="1.5" strokeDasharray="4 3" />
        <text x={w - 10} y={y(cap) - 4} textAnchor="end" fontSize="10" fill={PEN}>{cap} d · Act</text>
        {agreed !== null && agreed !== cap && (
          <>
            <line x1={padL} x2={w - 10} y1={y(agreed)} y2={y(agreed)} stroke={CARBON} strokeWidth="1" strokeDasharray="2 3" />
            <text x={padL + 4} y={y(agreed) - 4} fontSize="10" fill={CARBON}>{agreed} d agreed</text>
          </>
        )}
        {d && <path d={d} fill="none" stroke={INK} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />}
        {points.map((p, i) => p.avg_days_to_pay !== null && (
          <circle key={p.month} cx={x(i)} cy={y(p.avg_days_to_pay)} r="3.2" fill={p.avg_days_to_pay > cap ? PEN : INK} />
        ))}
        {points.map((p, i) => (i % Math.ceil(points.length / 9) === 0 || i === points.length - 1) && (
          <text key={p.month} x={x(i)} y={h - 6} textAnchor="middle" fontSize="10" fill={MUTED}>{fmtMonth(p.month)}</text>
        ))}
      </svg>
      <HiddenTable head={['Month', 'Invoices', 'Billed', 'Avg days to pay']}
        rows={points.map((p) => [fmtMonth(p.month), p.invoices, inr(p.billed), p.avg_days_to_pay ?? 'open'])} />
    </figure>
  )
}

/** Tiny line of average days to pay, with the 45 line. */
export function Sparkline({ points, cap = 45 }: { points: TrendPoint[]; cap?: number }) {
  const pts = points.filter((p) => p.avg_days_to_pay !== null)
  if (pts.length < 2) return <span className="text-xs text-muted">—</span>
  const w = 110
  const h = 28
  const maxY = Math.max(cap, ...pts.map((p) => p.avg_days_to_pay ?? 0)) * 1.15
  const x = (i: number) => (i * (w - 4)) / (pts.length - 1) + 2
  const y = (v: number) => h - 2 - (h - 4) * (v / maxY)
  const d = 'M' + pts.map((p, i) => `${x(i)},${y(p.avg_days_to_pay!)}`).join(' L')
  const last = pts[pts.length - 1].avg_days_to_pay!
  return (
    <svg viewBox={`0 0 ${w} ${h}`} width={w} height={h} role="img" aria-label={`Trend of days to pay, latest ${Math.round(last)} days`}>
      <line x1="0" x2={w} y1={y(cap)} y2={y(cap)} stroke={PEN} strokeDasharray="2 2" strokeWidth="1" />
      <path d={d} fill="none" stroke={INK} strokeWidth="1.6" />
      <circle cx={x(pts.length - 1)} cy={y(last)} r="2.5" fill={last > cap ? PEN : INK} />
    </svg>
  )
}

/** Funding-gap area over time for several scenarios drawn on one axis. */
export function GapArea({ series, title }: { series: { label: string; points: { day: string; gap: number }[]; color: string }[]; title: string }) {
  const w = 640
  const h = 220
  const padL = 56
  const padB = 24
  const padT = 10
  const all = series.flatMap((s) => s.points)
  if (!all.length) return null
  const days = [...new Set(all.map((p) => p.day))].sort()
  const maxY = Math.max(1, ...all.map((p) => p.gap)) * 1.08
  const x = (day: string) => padL + ((days.indexOf(day)) * (w - padL - 12)) / Math.max(1, days.length - 1)
  const y = (v: number) => padT + (h - padT - padB) * (1 - v / maxY)
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((f) => maxY * f)
  const xLabels = days.filter((_, i) => i % Math.ceil(days.length / 8) === 0 || i === days.length - 1)
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label={title}>
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={w - 12} y1={y(t)} y2={y(t)} stroke={LINE} />
            <text x={padL - 6} y={y(t) + 4} textAnchor="end" fontSize="10" fill={MUTED}>{lakh(t)}</text>
          </g>
        ))}
        {series.map((s, si) => {
          const pts = s.points.map((p) => `${x(p.day)},${y(p.gap)}`)
          if (!pts.length) return null
          const area = `M${x(s.points[0].day)},${y(0)} L${pts.join(' L')} L${x(s.points[s.points.length - 1].day)},${y(0)} Z`
          return (
            <g key={s.label}>
              <path d={area} fill={s.color} opacity={si === 0 ? 0.18 : 0.1} />
              <path d={'M' + pts.join(' L')} fill="none" stroke={s.color} strokeWidth={si === 0 ? 2.4 : 1.8} strokeDasharray={si === 0 ? undefined : '5 3'} />
            </g>
          )
        })}
        {xLabels.map((d) => (
          <text key={d} x={x(d)} y={h - 6} textAnchor="middle" fontSize="10" fill={MUTED}>{fmtMonth(d.slice(0, 7))}</text>
        ))}
      </svg>
      <HiddenTable head={['Scenario', 'Peak gap']} rows={series.map((s) => [s.label, inr(Math.max(0, ...s.points.map((p) => p.gap)))])} />
    </figure>
  )
}

/** Three-buyer "days to pay" strip for the empty-state hero. Animates once. */
export function HeroStrip() {
  const rows = [
    { name: 'Ashoka Steelworks', agreed: 30, actual: 28 },
    { name: 'Kaveri Infra', agreed: 45, actual: 85 },
    { name: 'Meridian Auto', agreed: 60, actual: 78 },
  ]
  const w = 560
  const rowH = 44
  const labelW = 150
  const max = 120
  const x = (d: number) => labelW + ((w - labelW - 12) * d) / max
  return (
    <svg viewBox={`0 0 ${w} ${rows.length * rowH + 28}`} className="w-full" role="img" aria-label="Three buyers' actual days to pay against agreed terms and the 45-day limit">
      <defs>
        <style>{`.grow-bar{transform-origin:left;animation:hero-grow 1.1s .2s cubic-bezier(.2,.8,.2,1) both}@keyframes hero-grow{from{transform:scaleX(0)}}@media(prefers-reduced-motion:reduce){.grow-bar{animation:none}}`}</style>
      </defs>
      {[0, 30, 60, 90, 120].map((t) => (
        <g key={t}>
          <line x1={x(t)} x2={x(t)} y1={0} y2={rows.length * rowH} stroke={LINE} />
          {t !== 60 && <text x={x(t)} y={rows.length * rowH + 16} textAnchor="middle" fontSize="11" fill={MUTED} fontFamily={MONO}>{t} d</text>}
        </g>
      ))}
      <line x1={x(45)} x2={x(45)} y1={0} y2={rows.length * rowH} stroke={PEN} strokeWidth="2" strokeDasharray="5 3" />
      <text x={x(45) + 4} y={rows.length * rowH + 16} fontSize="11" fill={PEN} fontWeight="700">45 · the Act</text>
      {rows.map((r, i) => (
        <g key={r.name} transform={`translate(0 ${i * rowH})`}>
          <text x={labelW - 12} y={rowH / 2 + 5} textAnchor="end" fontSize="13" fontWeight="500" fill="var(--color-ink)">{r.name}</text>
          <rect className="grow-bar" x={labelW} y={rowH / 2 - 8} width={x(r.actual) - labelW} height={16} fill={r.actual > 45 ? PEN : INK} rx="4" />
          <line x1={x(r.agreed)} x2={x(r.agreed)} y1={rowH / 2 - 13} y2={rowH / 2 + 13} stroke={CARBON} strokeWidth="2.5" strokeLinecap="round" />
          <text x={x(r.actual) + 8} y={rowH / 2 + 4} fontSize="12" fontWeight="600" fill="var(--color-ink)" fontFamily={MONO}>{r.actual} d</text>
        </g>
      ))}
    </svg>
  )
}

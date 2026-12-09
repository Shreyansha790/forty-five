/** Rupees with Indian digit grouping: 1234567.5 -> "12,34,567.50" */
export function inr(x: number, decimals = 0): string {
  const sign = x < 0 ? '-' : ''
  const [whole, frac] = Math.abs(x).toFixed(decimals).split('.')
  let w = whole
  if (w.length > 3) {
    const tail = w.slice(-3)
    let head = w.slice(0, -3)
    const groups: string[] = []
    while (head.length > 2) {
      groups.unshift(head.slice(-2))
      head = head.slice(0, -2)
    }
    if (head) groups.unshift(head)
    w = [...groups, tail].join(',')
  }
  return `${sign}₹${w}${frac ? '.' + frac : ''}`
}

/** Short money for KPI tiles: ₹1.92 L, ₹2.4 Cr, ₹38,940 */
export function lakh(x: number): string {
  const a = Math.abs(x)
  const sign = x < 0 ? '-' : ''
  if (a >= 1e7) return `${sign}₹${(a / 1e7).toFixed(a >= 1e8 ? 1 : 2)} Cr`
  if (a >= 1e5) return `${sign}₹${(a / 1e5).toFixed(a >= 1e6 ? 1 : 2)} L`
  return inr(x)
}

export function pct(x: number, decimals = 0): string {
  return `${(100 * x).toFixed(decimals)}%`
}

export function days(x: number | null | undefined, fallback = '—'): string {
  if (x === null || x === undefined || Number.isNaN(x)) return fallback
  return `${Math.round(x)} d`
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function fmtDate(iso: string | null | undefined, withYear = true): string {
  if (!iso) return '—'
  const [y, m, d] = iso.split('-').map(Number)
  return `${d} ${MONTHS[m - 1]}${withYear ? ' ' + y : ''}`
}

export function fmtMonth(ym: string): string {
  const [y, m] = ym.split('-').map(Number)
  return `${MONTHS[m - 1]} ${String(y).slice(2)}`
}

export function todayIso(): string {
  return new Date().toISOString().slice(0, 10)
}

export function slugify(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'buyer'
}

export const STATUS_LABEL: Record<string, string> = {
  open: 'Open, within terms',
  overdue: 'Past agreed date',
  breach: 'Past 45 days',
  settled: 'Paid on time',
  settled_late: 'Paid late',
}

export const TAX_LABEL: Record<string, string> = {
  not_applicable: 'Not applicable',
  within_limit: 'Within limit',
  paid_late_same_fy: 'Late, same FY',
  at_risk_open: 'At risk',
  deferred: 'Deferred',
  lost_for_fy_open: 'Lost for FY',
}

export function confidenceClass(c: number): string {
  return c >= 0.8 ? 'hl-exact' : c >= 0.5 ? 'hl-near' : 'hl-miss'
}

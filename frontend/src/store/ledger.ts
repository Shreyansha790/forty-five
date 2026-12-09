import { useSyncExternalStore } from 'react'
import type { Invoice, Settings } from '../types'

const KEY = 'fortyfive.ledger.v1'
const MAX_BYTES = 3.5 * 1024 * 1024

export interface LedgerState {
  invoices: Invoice[]
  settings: Settings
  demo: boolean
  storageWarning: string | null
}

export const DEFAULT_SETTINGS: Settings = {
  as_of: null,
  bank_rate_pct: 5.5,
  borrowing_rate_pct: 20,
  treds_rate_pct: 9,
  payables_days: 30,
  cost_ratio: 0.7,
  supplier: { name: '', gstin: null, udyam_category: 'micro', udyam_from: null, is_trader: false },
}

function load(): LedgerState {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<LedgerState>
      return {
        invoices: Array.isArray(parsed.invoices) ? parsed.invoices : [],
        settings: { ...DEFAULT_SETTINGS, ...(parsed.settings ?? {}), supplier: { ...DEFAULT_SETTINGS.supplier, ...(parsed.settings?.supplier ?? {}) } },
        demo: Boolean(parsed.demo),
        storageWarning: null,
      }
    }
  } catch { /* corrupt storage: start fresh */ }
  return { invoices: [], settings: DEFAULT_SETTINGS, demo: false, storageWarning: null }
}

let state: LedgerState = load()
const listeners = new Set<() => void>()

function emit() {
  for (const l of listeners) l()
}

function persist(next: LedgerState) {
  const json = JSON.stringify({ invoices: next.invoices, settings: next.settings, demo: next.demo })
  let warning: string | null = null
  if (json.length > MAX_BYTES) {
    warning = 'This ledger is too large to keep in the browser between visits. It stays loaded for this session only.'
  } else {
    try {
      localStorage.setItem(KEY, json)
    } catch {
      warning = 'The browser refused to store the ledger. It stays loaded for this session only.'
    }
  }
  state = { ...next, storageWarning: warning }
  emit()
}

export function makeId(inv: Pick<Invoice, 'buyer' | 'invoice_no' | 'invoice_date'>): string {
  return `${inv.buyer}|${inv.invoice_no}|${inv.invoice_date}`.toLowerCase().replace(/\s+/g, ' ').trim()
}

export const ledger = {
  get: () => state,
  subscribe(l: () => void) {
    listeners.add(l)
    return () => { listeners.delete(l) }
  },
  addInvoices(list: Invoice[], source: string): { added: number; replaced: number } {
    const byId = new Map(state.invoices.map((i) => [i.id, i]))
    let added = 0
    let replaced = 0
    for (const raw of list) {
      const inv = { ...raw, source, id: raw.id || makeId(raw) }
      if (byId.has(inv.id)) replaced++
      else added++
      byId.set(inv.id, inv)
    }
    persist({ ...state, invoices: [...byId.values()], demo: false })
    return { added, replaced }
  },
  updateInvoice(inv: Invoice) {
    persist({ ...state, invoices: state.invoices.map((i) => (i.id === inv.id ? inv : i)) })
  },
  removeInvoice(id: string) {
    persist({ ...state, invoices: state.invoices.filter((i) => i.id !== id) })
  },
  removeSource(source: string) {
    persist({ ...state, invoices: state.invoices.filter((i) => i.source !== source) })
  },
  setSettings(patch: Partial<Settings>) {
    persist({ ...state, settings: { ...state.settings, ...patch, supplier: { ...state.settings.supplier, ...(patch.supplier ?? {}) } } })
  },
  loadDemo(invoices: Invoice[], settings: Settings) {
    persist({ invoices, settings, demo: true, storageWarning: null })
  },
  clear() {
    localStorage.removeItem(KEY)
    state = { invoices: [], settings: state.settings, demo: false, storageWarning: null }
    emit()
  },
}

export function useLedger(): LedgerState {
  return useSyncExternalStore(ledger.subscribe, ledger.get, ledger.get)
}

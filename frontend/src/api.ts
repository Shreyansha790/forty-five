import type {
  Analysis, DemoResponse, ImportResponse, Invoice, Pack, ParseResponse, Proposal, Rules, Scenario, Settings, SimulateResponse,
} from './types'

export const MAX_FILE_BYTES = 4 * 1024 * 1024
const BASE = '/api/v1'

export class ApiFailure extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

async function handle<T>(promise: Promise<Response>): Promise<T> {
  let res: Response
  try {
    res = await promise
  } catch {
    throw new ApiFailure('NETWORK', 'The service is not reachable. Start the backend on port 8000 and try again.')
  }
  if (res.ok) return res.json() as Promise<T>
  if (res.status >= 502 && res.status <= 504) {
    throw new ApiFailure('NETWORK', 'The service is not responding. Wait a moment and try again.')
  }
  let code = 'SERVER'
  let message = `The request failed (HTTP ${res.status}).`
  try {
    const data = await res.json()
    if (typeof data.code === 'string' && typeof data.message === 'string') {
      code = data.code
      message = data.message
    }
  } catch { /* keep the generic message */ }
  throw new ApiFailure(code, message)
}

export function getJson<T>(path: string): Promise<T> {
  return handle<T>(fetch(BASE + path))
}

export function postJson<T>(path: string, body: unknown): Promise<T> {
  return handle<T>(fetch(BASE + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }))
}

export function postFile<T>(path: string, file: File, extra: Record<string, string> = {}): Promise<T> {
  const body = new FormData()
  body.append('file', file)
  for (const [k, v] of Object.entries(extra)) body.append(k, v)
  return handle<T>(fetch(BASE + path, { method: 'POST', body }))
}

export function validateFile(file: File, kinds: string[]): string | null {
  const ext = file.name.split('.').pop()?.toLowerCase() ?? ''
  if (!kinds.includes(ext)) return `${file.name}: upload ${kinds.map((k) => '.' + k).join(', ')} files only.`
  if (file.size > MAX_FILE_BYTES) return `${file.name} is larger than 4 MB. Split the ledger by year or buyer.`
  if (file.size === 0) return `${file.name} is empty.`
  return null
}

export const api = {
  rules: () => getJson<Rules>('/rules'),
  demo: () => getJson<DemoResponse>('/demo-ledger'),
  importLedger: (file: File) => postFile<ImportResponse>('/import-ledger', file),
  parseInvoice: (file: File, supplierGstin?: string | null) =>
    postFile<ParseResponse>('/parse-invoice', file, supplierGstin ? { supplier_gstin: supplierGstin } : {}),
  analyse: (invoices: Invoice[], settings: Settings) => postJson<Analysis>('/analyse', { invoices, settings }),
  simulate: (invoices: Invoice[], settings: Settings, scenarios: Scenario[], horizon_days: number, buyer?: string | null) =>
    postJson<SimulateResponse>('/simulate', { invoices, settings, scenarios, horizon_days, buyer: buyer ?? null }),
  pack: (invoices: Invoice[], settings: Settings, buyer: string, proposal: Proposal) =>
    postJson<Pack>('/negotiation-pack', { invoices, settings, buyer, proposal }),
}

import { useEffect, useRef, useState } from 'react'
import { ApiFailure, api } from '../api'
import type { Analysis } from '../types'
import { useLedger } from './ledger'

export interface AnalyticsState {
  data: Analysis | null
  busy: boolean
  error: string | null
  empty: boolean
}

/** Re-analyses the ledger whenever invoices or settings change, debounced; keeps the last good result while busy. */
export function useAnalytics(): AnalyticsState {
  const { invoices, settings } = useLedger()
  const [data, setData] = useState<Analysis | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const seq = useRef(0)

  useEffect(() => {
    if (invoices.length === 0) {
      setData(null)
      setError(null)
      setBusy(false)
      return
    }
    const mine = ++seq.current
    setBusy(true)
    const t = setTimeout(async () => {
      try {
        const res = await api.analyse(invoices, settings)
        if (mine !== seq.current) return
        setData(res)
        setError(null)
      } catch (e) {
        if (mine !== seq.current) return
        setError(e instanceof ApiFailure ? e.message : 'The analysis failed unexpectedly.')
      } finally {
        if (mine === seq.current) setBusy(false)
      }
    }, 300)
    return () => clearTimeout(t)
  }, [invoices, settings])

  return { data, busy, error, empty: invoices.length === 0 }
}

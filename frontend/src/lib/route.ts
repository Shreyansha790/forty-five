import { useEffect, useState } from 'react'

export type Route =
  | { page: 'overview' }
  | { page: 'data' }
  | { page: 'buyers' }
  | { page: 'buyer'; slug: string }
  | { page: 'invoices'; buyer?: string; status?: string }
  | { page: 'simulate'; buyer?: string }
  | { page: 'pack'; slug: string }

function parse(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#/, '').split('?')
  const parts = path.split('/').filter(Boolean)
  const q = new URLSearchParams(query)
  switch (parts[0]) {
    case 'data': return { page: 'data' }
    case 'buyers': return parts[1] ? { page: 'buyer', slug: parts[1] } : { page: 'buyers' }
    case 'invoices': return { page: 'invoices', buyer: q.get('buyer') ?? undefined, status: q.get('status') ?? undefined }
    case 'simulate': return { page: 'simulate', buyer: q.get('buyer') ?? undefined }
    case 'pack': return parts[1] ? { page: 'pack', slug: parts[1] } : { page: 'buyers' }
    default: return { page: 'overview' }
  }
}

export function useHashRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parse(window.location.hash))
  useEffect(() => {
    const onChange = () => {
      setRoute(parse(window.location.hash))
      window.scrollTo({ top: 0 })
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}

export function go(hash: string) {
  window.location.hash = hash
}

export const href = {
  overview: '#/',
  data: '#/data',
  buyers: '#/buyers',
  buyer: (slug: string) => `#/buyers/${slug}`,
  invoices: (opts: { buyer?: string; status?: string } = {}) => {
    const q = new URLSearchParams()
    if (opts.buyer) q.set('buyer', opts.buyer)
    if (opts.status) q.set('status', opts.status)
    const s = q.toString()
    return '#/invoices' + (s ? `?${s}` : '')
  },
  simulate: (buyer?: string) => '#/simulate' + (buyer ? `?buyer=${encodeURIComponent(buyer)}` : ''),
  pack: (slug: string) => `#/pack/${slug}`,
}

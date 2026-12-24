import { useState } from 'react'
import { href, useHashRoute } from './lib/route'
import { useLedger } from './store/ledger'
import { useAnalytics } from './store/useAnalytics'
import { Callout } from './components/ui'
import { SettingsDrawer } from './components/settings/SettingsDrawer'
import { DataPage } from './components/data/DataPage'
import { EmptyPage } from './components/data/EmptyPage'
import { OverviewPage } from './components/overview/OverviewPage'
import { BuyersPage } from './components/buyers/BuyersPage'
import { BuyerDetailPage } from './components/buyers/BuyerDetailPage'
import { InvoicesPage } from './components/invoices/InvoicesPage'
import { SimulatorPage } from './components/simulate/SimulatorPage'
import { PackPage } from './components/pack/PackPage'

const NAV: { label: string; to: string; match: string[] }[] = [
  { label: 'Overview', to: href.overview, match: ['overview'] },
  { label: 'Buyers', to: href.buyers, match: ['buyers', 'buyer', 'pack'] },
  { label: 'Invoices', to: href.invoices(), match: ['invoices'] },
  { label: 'Simulator', to: href.simulate(), match: ['simulate'] },
  { label: 'Data', to: href.data, match: ['data'] },
]

export default function App() {
  const route = useHashRoute()
  const { invoices, settings, demo, storageWarning } = useLedger()
  const analytics = useAnalytics()
  const [settingsOpen, setSettingsOpen] = useState(false)

  const supplier = settings.supplier.name || (demo ? 'Demo supplier' : 'Your business')
  const statutoryOff = analytics.data && !analytics.data.overview.statutory_applicable

  let page
  if (invoices.length === 0 && route.page !== 'data') {
    page = route.page === 'overview' || !(route.page in { buyers: 1, buyer: 1, invoices: 1, simulate: 1, pack: 1 }) ? <DataPage hero /> : <EmptyPage page={route.page} />
  } else {
    switch (route.page) {
      case 'data': page = <DataPage />; break
      case 'buyers': page = <BuyersPage analytics={analytics} />; break
      case 'buyer': page = <BuyerDetailPage analytics={analytics} slug={route.slug} />; break
      case 'invoices': page = <InvoicesPage analytics={analytics} buyer={route.buyer} status={route.status} />; break
      case 'simulate': page = <SimulatorPage analytics={analytics} buyer={route.buyer} />; break
      case 'pack': page = <PackPage analytics={analytics} slug={route.slug} />; break
      default: page = <OverviewPage analytics={analytics} />
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 pb-24 sm:px-8">
      <header className="no-print flex flex-wrap items-center justify-between gap-x-6 gap-y-2 pt-5 pb-2">
        <a href={href.overview} className="text-xl font-extrabold tracking-tight">
          Forty-Five<span className="pen">.</span>
        </a>
        <nav aria-label="Main" className="order-3 -mx-1 flex w-full gap-5 overflow-x-auto text-[0.95rem] sm:order-2 sm:w-auto">
          {NAV.map((n) => (
            <a key={n.label} href={n.to} className="nav-link" aria-current={n.match.includes(route.page) ? 'page' : undefined}>{n.label}</a>
          ))}
        </nav>
        <div className="order-2 flex items-center gap-3 text-sm sm:order-3">
          <span className="hidden text-muted md:inline">{supplier}{demo ? ' · demo' : ''}</span>
          <button type="button" className="btn" onClick={() => setSettingsOpen(true)}>Settings</button>
        </div>
      </header>

      {invoices.length > 0 && (
        <div className="no-print mb-4 flex flex-wrap items-center gap-3 text-sm text-muted">
          <span>{invoices.length} invoices · as of {settings.as_of ?? 'today'} · bank rate {settings.bank_rate_pct}% · borrowing {settings.borrowing_rate_pct}%</span>
          {analytics.busy && <span role="status">recomputing…</span>}
          {statutoryOff && <span className="stamp stamp-sm pen">STATUTORY N/A</span>}
        </div>
      )}
      {storageWarning && <div className="mb-4"><Callout tone="pen">{storageWarning}</Callout></div>}
      {analytics.error && <div className="mb-4"><Callout tone="pen">{analytics.error}</Callout></div>}

      <main>{page}</main>

      {settingsOpen && <SettingsDrawer onClose={() => setSettingsOpen(false)} />}
    </div>
  )
}

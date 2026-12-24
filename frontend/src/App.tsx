import { useState } from 'react'
import { BarChart3, FileText, LayoutDashboard, Settings, SlidersHorizontal, Upload, Users } from 'lucide-react'
import { href, useHashRoute } from './lib/route'
import { useLedger } from './store/ledger'
import { useAnalytics } from './store/useAnalytics'
import { Badge, Callout } from './components/ui'
import { SettingsDrawer } from './components/settings/SettingsDrawer'
import { DataPage } from './components/data/DataPage'
import { EmptyPage } from './components/data/EmptyPage'
import { OverviewPage } from './components/overview/OverviewPage'
import { BuyersPage } from './components/buyers/BuyersPage'
import { BuyerDetailPage } from './components/buyers/BuyerDetailPage'
import { InvoicesPage } from './components/invoices/InvoicesPage'
import { SimulatorPage } from './components/simulate/SimulatorPage'
import { PackPage } from './components/pack/PackPage'

const NAV = [
  { label: 'Overview', to: href.overview, match: ['overview'], Icon: LayoutDashboard },
  { label: 'Buyers', to: href.buyers, match: ['buyers', 'buyer', 'pack'], Icon: Users },
  { label: 'Invoices', to: href.invoices(), match: ['invoices'], Icon: FileText },
  { label: 'Simulator', to: href.simulate(), match: ['simulate'], Icon: SlidersHorizontal },
  { label: 'Data', to: href.data, match: ['data'], Icon: Upload },
]

const DATA_PAGES = new Set(['buyers', 'buyer', 'invoices', 'simulate', 'pack'])

export default function App() {
  const route = useHashRoute()
  const { invoices, settings, demo, storageWarning } = useLedger()
  const analytics = useAnalytics()
  const [settingsOpen, setSettingsOpen] = useState(false)

  const supplier = settings.supplier.name || (demo ? 'Demo supplier' : 'Your business')
  const statutoryOff = analytics.data && !analytics.data.overview.statutory_applicable
  const loaded = invoices.length > 0

  let page
  if (!loaded && route.page !== 'data') {
    page = DATA_PAGES.has(route.page) ? <EmptyPage page={route.page} /> : <DataPage hero />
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

  const navLinks = (cls: string) => NAV.map(({ label, to, match, Icon }) => (
    <a key={label} href={to} className={cls} aria-current={match.includes(route.page) ? 'page' : undefined}>
      <Icon aria-hidden="true" />{label}
    </a>
  ))

  return (
    <div className="shell">
      <aside className="sidebar no-print">
        <a href={href.overview} className="brand"><span className="brand-mark">45</span>Forty-Five</a>
        <nav aria-label="Main" className="grid">{navLinks('nav-item')}</nav>
        <div className="sidebar-foot">
          <div className="who">
            <div className="who-name truncate" title={supplier}>{supplier}</div>
            <div className="who-sub">{demo ? 'Demo ledger' : loaded ? `${invoices.length} invoices in this browser` : 'No ledger loaded'}</div>
          </div>
          <button type="button" className="btn justify-start" onClick={() => setSettingsOpen(true)}><Settings aria-hidden="true" />Settings</button>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="topbar no-print lg:hidden">
          <div className="flex items-center justify-between px-4 py-2.5">
            <a href={href.overview} className="brand !p-0"><span className="brand-mark">45</span>Forty-Five</a>
            <button type="button" className="btn btn-sm" onClick={() => setSettingsOpen(true)} aria-label="Settings"><Settings aria-hidden="true" /><span className="hidden sm:inline">Settings</span></button>
          </div>
          <nav aria-label="Main" className="tabbar">{navLinks('tab-item')}</nav>
        </header>

        <main className="main">
          <div key={`${route.page}:${(route as { slug?: string }).slug ?? ''}`} className="container enter grid gap-5">
            {loaded && (
              <div className="context-strip no-print">
                <span className="num">{invoices.length} invoices</span><span className="dot" />
                <span>as of {settings.as_of ?? 'today'}</span><span className="dot" />
                <span>bank rate {settings.bank_rate_pct}%</span><span className="dot" />
                <span>borrowing {settings.borrowing_rate_pct}%</span>
                {analytics.busy && <span role="status" className="ml-auto flex items-center gap-1.5"><BarChart3 className="h-3.5 w-3.5 animate-pulse" aria-hidden="true" />recomputing</span>}
                {statutoryOff && <Badge tone="warn">Statutory section not applicable</Badge>}
              </div>
            )}
            {storageWarning && <Callout tone="pen">{storageWarning}</Callout>}
            {analytics.error && <Callout tone="pen">{analytics.error}</Callout>}
            {page}
          </div>
        </main>
      </div>

      {settingsOpen && <SettingsDrawer onClose={() => setSettingsOpen(false)} />}
    </div>
  )
}

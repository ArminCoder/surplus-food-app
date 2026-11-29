import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { adminApi } from '../../api/admin'
import bs from '../../i18n/bs.json'
import DashboardPanel from './DashboardPanel'
import PartnersPanel from './PartnersPanel'
import StaffPanel from './StaffPanel'
import StatementsPanel from './StatementsPanel'
import StoresPanel from './StoresPanel'
import UsersPanel from './UsersPanel'

type Tab = 'dashboard' | 'partners' | 'stores' | 'staff' | 'users' | 'statements'

export default function AdminDashboard({ email }: { email: string }) {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<Tab>('dashboard')

  const logout = useMutation({
    mutationFn: adminApi.logout,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin-me'] }),
  })

  const tabs: { key: Tab; label: string }[] = [
    { key: 'dashboard', label: bs.admin.nav.dashboard },
    { key: 'partners', label: bs.admin.nav.partners },
    { key: 'stores', label: bs.admin.nav.stores },
    { key: 'staff', label: bs.admin.nav.staff },
    { key: 'users', label: bs.admin.nav.users },
    { key: 'statements', label: bs.admin.nav.statements },
  ]

  return (
    <div className="min-h-screen bg-neutral-100">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 bg-white px-6 py-3">
        <div className="flex items-center gap-4">
          <span className="font-semibold">{bs.admin.title}</span>
          <nav className="flex gap-1">
            {tabs.map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`rounded px-3 py-1.5 text-sm ${
                  tab === t.key ? 'bg-neutral-900 text-white' : 'text-neutral-600 hover:bg-neutral-100'
                }`}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-3 text-sm text-neutral-500">
          <span>
            {bs.admin.nav.loggedInAs} {email}
          </span>
          <button
            type="button"
            onClick={() => logout.mutate()}
            className="rounded border border-neutral-300 px-3 py-1.5 hover:bg-neutral-100"
          >
            {bs.admin.nav.logout}
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-6">
        {tab === 'dashboard' && <DashboardPanel />}
        {tab === 'partners' && <PartnersPanel />}
        {tab === 'stores' && <StoresPanel />}
        {tab === 'staff' && <StaffPanel />}
        {tab === 'users' && <UsersPanel />}
        {tab === 'statements' && <StatementsPanel />}
      </main>
    </div>
  )
}

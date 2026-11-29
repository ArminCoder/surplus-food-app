import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { partnerApi, type StaffMe } from '../../api/partner'
import bs from '../../i18n/bs.json'
import NumbersScreen from './NumbersScreen'
import TodayScreen from './TodayScreen'
import WeeklyPlanScreen from './WeeklyPlanScreen'

type Tab = 'today' | 'weekly' | 'numbers'

export default function PartnerApp({ staff }: { staff: StaffMe }) {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<Tab>('today')
  const [picked, setPicked] = useState<string>('')

  const stores = useQuery({ queryKey: ['partner-stores'], queryFn: partnerApi.listStores })

  // Default to the first store until the user picks another one.
  const storeId = picked || stores.data?.[0]?.id || ''
  const setStoreId = setPicked

  const logout = useMutation({
    mutationFn: partnerApi.logout,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['partner-me'] }),
  })

  const tabs: { key: Tab; label: string }[] = [
    { key: 'today', label: bs.partner.nav.today },
    { key: 'weekly', label: bs.partner.nav.weeklyPlan },
    { key: 'numbers', label: bs.partner.nav.numbers },
  ]

  return (
    <div className="min-h-screen bg-neutral-100">
      <header className="sticky top-0 z-10 space-y-3 border-b border-neutral-200 bg-white px-4 py-3">
        <div className="flex items-center justify-between gap-3">
          <span className="font-semibold">{staff.name}</span>
          <button
            type="button"
            onClick={() => logout.mutate()}
            className="rounded border border-neutral-300 px-3 py-1.5 text-sm hover:bg-neutral-100"
          >
            {bs.partner.nav.logout}
          </button>
        </div>

        {stores.data && stores.data.length > 1 && (
          <label className="block text-sm">
            <span className="text-neutral-600">{bs.partner.nav.store}</span>
            <select
              value={storeId}
              onChange={(e) => setStoreId(e.target.value)}
              className="mt-1 w-full rounded border border-neutral-300 bg-white px-3 py-2"
            >
              {stores.data.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
        )}

        <nav className="grid grid-cols-3 gap-1">
          {tabs.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => setTab(t.key)}
              className={`rounded px-3 py-2 text-sm ${
                tab === t.key ? 'bg-neutral-900 text-white' : 'text-neutral-600 hover:bg-neutral-100'
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-xl p-4">
        {stores.isPending ? (
          <p className="text-sm text-neutral-500">{bs.common.loading}</p>
        ) : !storeId ? (
          <p className="text-sm text-neutral-500">{bs.common.empty}</p>
        ) : tab === 'today' ? (
          <TodayScreen storeId={storeId} />
        ) : tab === 'weekly' ? (
          <WeeklyPlanScreen storeId={storeId} />
        ) : (
          <NumbersScreen />
        )}
      </main>
    </div>
  )
}

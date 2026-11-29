import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { partnerApi, type PartnerStats } from '../../api/partner'
import bs from '../../i18n/bs.json'
import { formatKm } from '../../lib/format'

function ym(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

function useMonths(): { thisMonth: string; lastMonth: string } {
  const [months] = useState(() => {
    const now = new Date()
    return {
      thisMonth: ym(now),
      lastMonth: ym(new Date(now.getFullYear(), now.getMonth() - 1, 1)),
    }
  })
  return months
}

function MonthCard({ title, month }: { title: string; month: string }) {
  const stats = useQuery({
    queryKey: ['partner-stats', month],
    queryFn: () => partnerApi.stats(month),
  })

  const rows: [string, (s: PartnerStats) => string][] = [
    [bs.partner.numbers.offered, (s) => String(s.bags_offered)],
    [bs.partner.numbers.sold, (s) => String(s.bags_sold)],
    [bs.partner.numbers.pickedUp, (s) => String(s.bags_picked_up)],
    [bs.partner.numbers.noShows, (s) => String(s.bags_no_show)],
    [bs.partner.numbers.earned, (s) => formatKm(s.money_earned)],
    [bs.partner.numbers.fee, (s) => formatKm(s.fee)],
  ]

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
      <h2 className="mb-1 font-semibold">{title}</h2>
      <p className="mb-3 text-xs text-neutral-400">{month}</p>
      {stats.isPending ? (
        <p className="text-sm text-neutral-500">{bs.common.loading}</p>
      ) : (
        <dl className="divide-y divide-neutral-100 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between py-2 first:pt-0 last:pb-0">
              <dt className="text-neutral-500">{label}</dt>
              <dd className="font-medium">{stats.data ? value(stats.data) : '—'}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}

export default function NumbersScreen() {
  const { thisMonth, lastMonth } = useMonths()

  return (
    <div className="space-y-4">
      <MonthCard title={bs.partner.numbers.thisMonth} month={thisMonth} />
      <MonthCard title={bs.partner.numbers.lastMonth} month={lastMonth} />
    </div>
  )
}

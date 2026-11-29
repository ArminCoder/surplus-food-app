import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../../api/admin'
import bs from '../../i18n/bs.json'

export default function DashboardPanel() {
  const dash = useQuery({ queryKey: ['admin-dashboard'], queryFn: adminApi.dashboard })

  if (dash.isPending) return <p className="text-sm text-neutral-500">{bs.common.loading}</p>
  if (!dash.data) return <p className="text-sm text-neutral-500">{bs.common.error}</p>

  const d = dash.data
  const tiles: [string, string][] = [
    [bs.admin.dashboard.activeOffers, String(d.active_offers)],
    [bs.admin.dashboard.offered, String(d.bags_offered)],
    [bs.admin.dashboard.reserved, String(d.bags_reserved)],
    [bs.admin.dashboard.pickedUp, String(d.bags_picked_up)],
    [bs.admin.dashboard.noShows, String(d.bags_no_show)],
    [bs.admin.dashboard.noShowRate, `${Math.round(d.no_show_rate * 100)}%`],
  ]

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
      <h2 className="mb-3 font-semibold">{bs.admin.dashboard.title}</h2>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {tiles.map(([label, value]) => (
          <div key={label} className="rounded-lg bg-neutral-50 p-3 text-center">
            <div className="text-2xl font-semibold">{value}</div>
            <div className="text-xs text-neutral-500">{label}</div>
          </div>
        ))}
      </div>
    </section>
  )
}

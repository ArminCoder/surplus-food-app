import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { type Reservation, userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { categoryColor } from '../../lib/category'
import { formatKm, timeOf } from '../../lib/format'

const ORDER: Record<string, number> = { reserved: 0, picked_up: 1 }

function statusPill(status: string) {
  if (status === 'reserved')
    return <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700">{bs.user.mine.reserved}</span>
  if (status === 'picked_up')
    return <span className="rounded-full bg-neutral-200 px-2 py-0.5 text-xs text-neutral-700">{bs.user.mine.picked}</span>
  if (status === 'no_show')
    return <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-700">{bs.user.mine.noShow}</span>
  return <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs text-neutral-500">{bs.user.mine.cancelled}</span>
}

function Card({ reservation }: { reservation: Reservation }) {
  const { offer, store } = reservation
  return (
    <Link
      to={`/rezervacija/${reservation.id}`}
      className="flex items-center gap-3 rounded-xl bg-white p-3 shadow-sm ring-1 ring-neutral-200"
    >
      <span
        className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg text-lg font-bold text-white"
        style={{ background: categoryColor(store.category) }}
        aria-hidden
      >
        {store.name.charAt(0)}
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate font-medium">{store.name}</div>
        <div className="text-xs text-neutral-500">
          {timeOf(offer.pickup_start)}–{timeOf(offer.pickup_end)}
        </div>
        <div className="mt-1 flex items-center gap-2">
          {statusPill(reservation.status)}
          {reservation.rating ? (
            <span className="text-xs text-amber-500">{'★'.repeat(reservation.rating.stars)}</span>
          ) : (
            reservation.can_rate && (
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700">
                {bs.user.mine.rateCta}
              </span>
            )
          )}
        </div>
      </div>
      <div className="font-semibold">
        {formatKm(reservation.price_snapshot * reservation.quantity)}
      </div>
    </Link>
  )
}

export default function MyReservations() {
  const list = useQuery({ queryKey: ['reservations'], queryFn: userApi.listReservations })

  if (list.isPending) return <p className="text-sm text-neutral-500">{bs.common.loading}</p>

  const items = [...(list.data ?? [])].sort(
    (a, b) => (ORDER[a.status] ?? 2) - (ORDER[b.status] ?? 2),
  )

  return (
    <div className="space-y-3">
      <h1 className="text-xl font-semibold">{bs.user.mine.title}</h1>
      {items.length === 0 ? (
        <p className="text-sm text-neutral-500">{bs.user.mine.empty}</p>
      ) : (
        items.map((r) => <Card key={r.id} reservation={r} />)
      )}
    </div>
  )
}

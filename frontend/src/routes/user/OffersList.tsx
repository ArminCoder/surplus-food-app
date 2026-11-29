import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { type OfferListItem, userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { bags, categoryColor, categoryLabel } from '../../lib/category'
import { formatKm, timeOf } from '../../lib/format'
import { useUser } from './UserContext'

function distanceText(km: number | null): string {
  return km == null ? '' : ` · ${km.toFixed(1)} km`
}

function Card({ item }: { item: OfferListItem }) {
  const { offer, store, bags_left } = item
  return (
    <Link
      to={`/ponuda/${offer.id}`}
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
        <div className="truncate text-xs text-neutral-500">
          {categoryLabel(store.category)}
          {distanceText(item.distance_km)}
        </div>
        <div className="text-xs text-neutral-500">
          {timeOf(offer.pickup_start)}–{timeOf(offer.pickup_end)}
        </div>
        <span className="mt-1 inline-block rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700">
          {bs.user.left} {bags(bags_left)}
        </span>
      </div>
      <div className="text-right">
        <div className="font-semibold">{formatKm(offer.price)}</div>
        <div className="text-xs text-neutral-400 line-through">{formatKm(offer.original_value)}</div>
      </div>
    </Link>
  )
}

export default function OffersList() {
  const { coords } = useUser()
  const offers = useQuery({
    queryKey: ['offers', coords],
    queryFn: () => userApi.listOffers(coords),
  })

  return (
    <div className="space-y-3">
      <header>
        <span className="text-xs font-semibold tracking-wide text-emerald-700 uppercase">
          {bs.user.brand}
        </span>
        <h1 className="text-xl font-semibold">{bs.user.list.title}</h1>
        <p className="text-sm text-neutral-500">{bs.user.list.sub}</p>
      </header>

      {offers.isPending ? (
        <p className="text-sm text-neutral-500">{bs.common.loading}</p>
      ) : offers.data && offers.data.length > 0 ? (
        offers.data.map((item) => <Card key={item.offer.id} item={item} />)
      ) : (
        <p className="text-sm text-neutral-500">{bs.user.list.empty}</p>
      )}
    </div>
  )
}

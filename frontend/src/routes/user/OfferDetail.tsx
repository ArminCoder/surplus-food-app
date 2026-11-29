import { useMutation, useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiRequestError } from '../../api/client'
import { userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { bags, categoryColor, categoryLabel } from '../../lib/category'
import { formatKm, timeOf } from '../../lib/format'
import { useUser } from './UserContext'

export default function OfferDetail() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { authed, openLogin } = useUser()
  const [qty, setQty] = useState(1)

  const offer = useQuery({ queryKey: ['offer', id], queryFn: () => userApi.getOffer(id) })

  const reserve = useMutation({
    mutationFn: () => userApi.reserve(id, qty),
    onSuccess: (reservation) => navigate(`/rezervacija/${reservation.id}`),
  })

  if (offer.isPending) return <p className="text-sm text-neutral-500">{bs.common.loading}</p>
  if (offer.isError || !offer.data)
    return <p className="text-sm text-neutral-500">{bs.common.error}</p>

  const { offer: o, store, bags_left } = offer.data
  const maxQty = Math.min(2, bags_left)
  const mapUrl = `https://www.openstreetmap.org/search?query=${encodeURIComponent(`${store.address}, Sarajevo`)}`

  function onReserve() {
    if (!authed) {
      openLogin()
      return
    }
    reserve.mutate()
  }

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-emerald-700">
        ‹ {bs.user.detail.back}
      </Link>

      <div
        className="flex h-28 items-center justify-center rounded-xl text-4xl font-bold text-white"
        style={{ background: categoryColor(store.category) }}
        aria-hidden
      >
        {store.name.charAt(0)}
      </div>

      <div>
        <h1 className="text-xl font-semibold">{store.name}</h1>
        <p className="text-sm text-neutral-500">
          {categoryLabel(store.category)} · {store.municipality}
        </p>
      </div>

      {store.description && (
        <div>
          <h2 className="font-semibold">{bs.user.detail.whatInBag}</h2>
          <p className="mt-1 text-sm text-neutral-600">{store.description}</p>
        </div>
      )}
      <p className="text-sm text-neutral-600">{o.bag_description}</p>

      <div className="divide-y divide-neutral-100 rounded-xl bg-white p-4 text-sm ring-1 ring-neutral-200">
        <Row label={bs.user.detail.price}>
          {formatKm(o.price)}{' '}
          <span className="text-neutral-400 line-through">{formatKm(o.original_value)}</span>
        </Row>
        <Row label={bs.user.detail.pickup}>
          {timeOf(o.pickup_start)}–{timeOf(o.pickup_end)}
        </Row>
        <Row label={bs.user.detail.address}>
          {store.address}
          <br />
          <a href={mapUrl} target="_blank" rel="noopener" className="text-emerald-700">
            {bs.user.detail.openInMaps}
          </a>
        </Row>
        <Row label={bs.user.detail.remaining}>{bags(bags_left)}</Row>
      </div>

      {bags_left > 0 ? (
        <>
          <div>
            <p className="mb-2 text-sm text-neutral-600">{bs.user.detail.howMany}</p>
            <div className="flex gap-2">
              {[1, 2].map((n) => (
                <button
                  key={n}
                  type="button"
                  disabled={n > maxQty}
                  onClick={() => setQty(n)}
                  className={`h-12 w-16 rounded-lg text-lg font-semibold ring-1 disabled:opacity-30 ${
                    qty === n
                      ? 'bg-neutral-900 text-white ring-neutral-900'
                      : 'bg-white text-neutral-700 ring-neutral-300'
                  }`}
                >
                  {n}
                </button>
              ))}
            </div>
          </div>
          <p className="rounded-lg bg-neutral-100 p-3 text-sm text-neutral-600">
            {bs.user.detail.payNote}
          </p>
          {reserve.isError && (
            <p className="text-sm text-red-600">
              {reserve.error instanceof ApiRequestError ? reserve.error.message : bs.common.error}
            </p>
          )}
          <button
            type="button"
            onClick={onReserve}
            disabled={reserve.isPending}
            className="w-full rounded-xl bg-emerald-700 py-3 font-medium text-white disabled:opacity-50"
          >
            {bs.user.detail.reserve} {formatKm(o.price * qty)}
          </button>
        </>
      ) : (
        <p className="rounded-lg bg-neutral-100 p-3 text-sm text-neutral-600">
          {bs.user.detail.soldOutToday}
        </p>
      )}
    </div>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-2 first:pt-0 last:pb-0">
      <span className="text-neutral-500">{label}</span>
      <span className="text-right">{children}</span>
    </div>
  )
}

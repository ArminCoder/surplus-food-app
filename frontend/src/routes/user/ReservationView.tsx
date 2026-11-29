import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { bags } from '../../lib/category'
import { formatKm, timeOf } from '../../lib/format'

export default function ReservationView() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()

  const list = useQuery({ queryKey: ['reservations'], queryFn: userApi.listReservations })
  const reservation = list.data?.find((r) => r.id === id)

  const cancel = useMutation({
    mutationFn: () => userApi.cancel(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['reservations'] }),
  })

  if (list.isPending) return <p className="text-sm text-neutral-500">{bs.common.loading}</p>
  if (!reservation)
    return (
      <div className="space-y-4">
        <p className="text-sm text-neutral-500">{bs.user.reservation.notFound}</p>
        <Link to="/" className="text-sm text-emerald-700">
          {bs.user.reservation.backToOffers}
        </Link>
      </div>
    )

  const { offer, store } = reservation
  const isCancelled = reservation.status.startsWith('cancelled')

  if (isCancelled) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-semibold">{bs.user.reservation.cancelledTitle}</h1>
        <p className="text-sm text-neutral-500">{bs.user.reservation.bagsBack}</p>
        <Link
          to="/"
          className="inline-block rounded-xl bg-emerald-700 px-4 py-2 text-sm font-medium text-white"
        >
          {bs.user.reservation.backToOffers}
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <span className="inline-block rounded-full bg-emerald-100 px-3 py-1 text-sm text-emerald-800">
        {bs.user.reservation.confirmed}
      </span>
      <div>
        <h2 className="font-semibold">{bs.user.reservation.yourCode}</h2>
        <p className="text-sm text-neutral-500">{bs.user.reservation.showStaff}</p>
      </div>
      <div className="rounded-xl bg-white py-6 text-center text-4xl font-bold tracking-[0.3em] ring-1 ring-neutral-200">
        {reservation.pickup_code}
      </div>

      <div className="divide-y divide-neutral-100 rounded-xl bg-white p-4 text-sm ring-1 ring-neutral-200">
        <Row label={bs.user.reservation.store}>{store.name}</Row>
        <Row label={bs.user.detail.pickup}>
          {timeOf(offer.pickup_start)}–{timeOf(offer.pickup_end)}
        </Row>
        <Row label={bs.user.detail.address}>{store.address}</Row>
        <Row label={bs.user.reservation.payInStore}>
          {formatKm(reservation.price_snapshot * reservation.quantity)} ({bags(reservation.quantity)})
        </Row>
      </div>

      {reservation.can_cancel && (
        <>
          {cancel.isError && <p className="text-sm text-red-600">{bs.common.error}</p>}
          <button
            type="button"
            onClick={() => cancel.mutate()}
            disabled={cancel.isPending}
            className="w-full rounded-xl border border-red-300 py-3 text-sm text-red-600 hover:bg-red-50 disabled:opacity-50"
          >
            {bs.user.reservation.cancel}
          </button>
          <p className="text-center text-xs text-neutral-400">{bs.user.reservation.cancelUntil}</p>
        </>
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

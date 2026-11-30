import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { type Reservation, userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { bags } from '../../lib/category'
import { errorText } from '../../lib/errors'
import { formatKm, timeOf } from '../../lib/format'

function Stars({ value, onSelect }: { value: number; onSelect?: (n: number) => void }) {
  return (
    <div className="flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => {
        const cls = n <= value ? 'text-amber-500' : 'text-neutral-300'
        return onSelect ? (
          <button
            key={n}
            type="button"
            onClick={() => onSelect(n)}
            aria-label={String(n)}
            className={`text-3xl leading-none ${cls}`}
          >
            ★
          </button>
        ) : (
          <span key={n} className={`text-2xl leading-none ${cls}`}>
            ★
          </span>
        )
      })}
    </div>
  )
}

function RatingSection({ reservation }: { reservation: Reservation }) {
  const queryClient = useQueryClient()
  const [stars, setStars] = useState(0)
  const [comment, setComment] = useState('')

  const submit = useMutation({
    mutationFn: () => userApi.rate(reservation.id, stars, comment.trim() || null),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['reservations'] }),
  })

  if (reservation.rating) {
    return (
      <div className="space-y-2 rounded-xl bg-white p-4 ring-1 ring-neutral-200">
        <h2 className="font-semibold">{bs.user.rating.yourRating}</h2>
        <Stars value={reservation.rating.stars} />
        {reservation.rating.comment && (
          <p className="text-sm text-neutral-600">{reservation.rating.comment}</p>
        )}
        <p className="text-sm text-emerald-700">{bs.user.rating.thanks}</p>
      </div>
    )
  }

  if (!reservation.can_rate) {
    return <p className="text-sm text-neutral-500">{bs.user.rating.tooLate}</p>
  }

  return (
    <div className="space-y-3 rounded-xl bg-white p-4 ring-1 ring-neutral-200">
      <h2 className="font-semibold">{bs.user.rating.title}</h2>
      <Stars value={stars} onSelect={setStars} />
      <textarea
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        placeholder={bs.user.rating.commentPlaceholder}
        rows={2}
        className="w-full rounded border border-neutral-300 px-3 py-2 text-sm"
      />
      {submit.isError && <p className="text-sm text-red-600">{errorText(submit.error)}</p>}
      <button
        type="button"
        onClick={() => submit.mutate()}
        disabled={stars === 0 || submit.isPending}
        className="w-full rounded-xl bg-emerald-700 py-3 text-sm font-medium text-white disabled:opacity-50"
      >
        {submit.isPending ? bs.user.rating.submitting : bs.user.rating.submit}
      </button>
    </div>
  )
}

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
  const status = reservation.status

  const info = (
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
  )

  if (status.startsWith('cancelled')) {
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

  if (status === 'picked_up') {
    return (
      <div className="space-y-4">
        <span className="inline-block rounded-full bg-neutral-200 px-3 py-1 text-sm text-neutral-700">
          {bs.user.reservation.pickedUpTitle}
        </span>
        <p className="text-sm text-neutral-500">{bs.user.reservation.pickedUpNote}</p>
        {info}
        <RatingSection reservation={reservation} />
      </div>
    )
  }

  if (status === 'no_show') {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-semibold">{bs.user.reservation.noShowTitle}</h1>
        <p className="text-sm text-neutral-500">{bs.user.reservation.noShowNote}</p>
        {info}
        <Link to="/" className="text-sm text-emerald-700">
          {bs.user.reservation.backToOffers}
        </Link>
      </div>
    )
  }

  // status === 'reserved'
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

      {info}

      {reservation.can_cancel && (
        <>
          {cancel.isError && <p className="text-sm text-red-600">{errorText(cancel.error)}</p>}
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

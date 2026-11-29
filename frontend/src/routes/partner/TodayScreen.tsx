import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { partnerApi } from '../../api/partner'
import { ApiRequestError } from '../../api/client'
import bs from '../../i18n/bs.json'
import { formatKm, timeOf } from '../../lib/format'

export default function TodayScreen({ storeId }: { storeId: string }) {
  const queryClient = useQueryClient()
  const [confirmCancel, setConfirmCancel] = useState(false)

  const today = useQuery({
    queryKey: ['partner-today', storeId],
    queryFn: () => partnerApi.getToday(storeId),
  })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['partner-today', storeId] })

  const setQuantity = useMutation({
    mutationFn: (quantity: number) => partnerApi.setQuantity(today.data!.offer!.id, quantity),
    onSuccess: invalidate,
  })
  const cancel = useMutation({
    mutationFn: () => partnerApi.cancelOffer(today.data!.offer!.id),
    onSuccess: () => {
      setConfirmCancel(false)
      invalidate()
    },
  })

  if (today.isPending) {
    return <p className="text-sm text-neutral-500">{bs.common.loading}</p>
  }

  const offer = today.data?.offer ?? null
  if (!offer) {
    return (
      <p className="rounded-xl bg-white p-4 text-sm text-neutral-500 ring-1 ring-neutral-200">
        {bs.partner.today.noOffer}
      </p>
    )
  }

  const reservations = today.data?.reservations ?? []
  const pickedUp = reservations.filter((r) => r.status === 'picked_up').length
  const cancelled = offer.status === 'cancelled'
  const belowReserved =
    setQuantity.error instanceof ApiRequestError && setQuantity.error.code === 'below_reserved'

  return (
    <div className="space-y-4">
      <input
        type="text"
        disabled
        placeholder={bs.partner.today.codePlaceholder}
        className="w-full rounded-xl border border-dashed border-neutral-300 bg-white px-4 py-3 text-center text-neutral-400"
      />

      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <p className="text-sm text-neutral-500">{offer.bag_description}</p>
        <p className="mt-1 text-sm text-neutral-500">
          {bs.partner.today.pickupWindow}: {timeOf(offer.pickup_start)}–{timeOf(offer.pickup_end)}
        </p>
        <p className="mt-1 text-sm">
          {formatKm(offer.price)}{' '}
          <span className="text-neutral-400 line-through">{formatKm(offer.original_value)}</span>
        </p>

        <div className="mt-4 grid grid-cols-3 gap-2 text-center">
          <Stat label={bs.partner.today.offered} value={offer.quantity_total} />
          <Stat label={bs.partner.today.reserved} value={offer.quantity_reserved} />
          <Stat label={bs.partner.today.pickedUp} value={pickedUp} />
        </div>
      </section>

      {!cancelled && (
        <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
          <p className="mb-2 text-sm text-neutral-600">{bs.partner.today.quantity}</p>
          <div className="flex items-center justify-center gap-6">
            <button
              type="button"
              onClick={() => setQuantity.mutate(offer.quantity_total - 1)}
              disabled={setQuantity.isPending || offer.quantity_total <= offer.quantity_reserved}
              className="h-14 w-14 rounded-full bg-neutral-900 text-2xl text-white disabled:opacity-30"
            >
              −
            </button>
            <span className="min-w-10 text-center text-3xl font-semibold">
              {offer.quantity_total}
            </span>
            <button
              type="button"
              onClick={() => setQuantity.mutate(offer.quantity_total + 1)}
              disabled={setQuantity.isPending}
              className="h-14 w-14 rounded-full bg-neutral-900 text-2xl text-white disabled:opacity-30"
            >
              +
            </button>
          </div>
          {belowReserved && (
            <p className="mt-2 text-center text-sm text-red-600">
              {bs.partner.today.belowReserved}
            </p>
          )}
        </section>
      )}

      {cancelled ? (
        <p className="rounded-xl bg-amber-50 p-4 text-center text-sm text-amber-700 ring-1 ring-amber-200">
          {bs.partner.today.cancelled}
        </p>
      ) : confirmCancel ? (
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setConfirmCancel(false)}
            className="rounded-xl border border-neutral-300 py-3 text-sm hover:bg-neutral-100"
          >
            {bs.partner.today.cancelBack}
          </button>
          <button
            type="button"
            onClick={() => cancel.mutate()}
            disabled={cancel.isPending}
            className="rounded-xl bg-red-600 py-3 text-sm font-medium text-white disabled:opacity-50"
          >
            {bs.partner.today.cancelConfirm}
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setConfirmCancel(true)}
          className="w-full rounded-xl border border-red-300 py-3 text-sm text-red-600 hover:bg-red-50"
        >
          {bs.partner.today.cancelToday}
        </button>
      )}

      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <h2 className="mb-2 font-semibold">{bs.partner.today.reservations}</h2>
        {reservations.length === 0 ? (
          <p className="text-sm text-neutral-500">{bs.partner.today.noReservations}</p>
        ) : (
          <ul className="divide-y divide-neutral-100">
            {reservations.map((r) => (
              <li key={r.id} className="flex items-center justify-between py-2 text-sm">
                <span>
                  <span className="font-mono tracking-widest">{r.pickup_code}</span>
                  {r.name && <span className="ml-2 text-neutral-500">{r.name}</span>}
                </span>
                <span className="text-neutral-500">×{r.quantity}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-neutral-50 py-2">
      <div className="text-2xl font-semibold">{value}</div>
      <div className="text-xs text-neutral-500">{label}</div>
    </div>
  )
}

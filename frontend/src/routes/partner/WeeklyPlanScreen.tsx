import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { partnerApi, type WeeklyPlanRow } from '../../api/partner'
import { ApiRequestError } from '../../api/client'
import bs from '../../i18n/bs.json'
import { toHm } from '../../lib/format'

const dayLabels = bs.partner.days as Record<string, string>

function defaultRow(weekday: number): WeeklyPlanRow {
  return {
    weekday,
    quantity: 5,
    price: 400,
    original_value: 1200,
    pickup_start: '18:00',
    pickup_end: '20:00',
    bag_description: 'Mix',
    active: false,
  }
}

function sevenRows(existing: WeeklyPlanRow[]): WeeklyPlanRow[] {
  const byDay = new Map(existing.map((r) => [r.weekday, r]))
  return Array.from({ length: 7 }, (_, wd) => {
    const row = byDay.get(wd)
    return row
      ? { ...row, pickup_start: toHm(row.pickup_start), pickup_end: toHm(row.pickup_end) }
      : defaultRow(wd)
  })
}

export default function WeeklyPlanScreen({ storeId }: { storeId: string }) {
  const queryClient = useQueryClient()
  const [rows, setRows] = useState<WeeklyPlanRow[] | null>(null)
  const [seededFrom, setSeededFrom] = useState<WeeklyPlanRow[] | null>(null)

  const plan = useQuery({
    queryKey: ['partner-weekly-plan', storeId],
    queryFn: () => partnerApi.getWeeklyPlan(storeId),
  })

  // Seed the editable rows the first time this store's plan loads (and on reload),
  // guarded by the fetched data's identity so it does not loop.
  if (plan.data && plan.data !== seededFrom) {
    setSeededFrom(plan.data)
    setRows(sevenRows(plan.data))
  }

  const save = useMutation({
    mutationFn: (payload: WeeklyPlanRow[]) => partnerApi.putWeeklyPlan(storeId, payload),
    onSuccess: (data) => {
      setRows(sevenRows(data))
      queryClient.invalidateQueries({ queryKey: ['partner-weekly-plan', storeId] })
    },
  })

  if (plan.isPending || rows === null) {
    return <p className="text-sm text-neutral-500">{bs.common.loading}</p>
  }

  const update = (wd: number, patch: Partial<WeeklyPlanRow>) =>
    setRows((rs) => rs!.map((r) => (r.weekday === wd ? { ...r, ...patch } : r)))

  const copyToAll = () =>
    setRows((rs) => {
      const first = rs![0]
      return rs!.map((r) => ({
        ...r,
        quantity: first.quantity,
        price: first.price,
        original_value: first.original_value,
        pickup_start: first.pickup_start,
        pickup_end: first.pickup_end,
        bag_description: first.bag_description,
        active: first.active,
      }))
    })

  const invalid = save.error instanceof ApiRequestError && save.error.code === 'invalid_plan'

  return (
    <div className="space-y-3">
      {rows.map((row) => (
        <section
          key={row.weekday}
          className={`rounded-xl p-4 shadow-sm ring-1 ${
            row.active ? 'bg-white ring-neutral-200' : 'bg-neutral-50 ring-neutral-100'
          }`}
        >
          <label className="flex items-center justify-between">
            <span className="font-semibold">{dayLabels[String(row.weekday)]}</span>
            <input
              type="checkbox"
              checked={row.active}
              onChange={(e) => update(row.weekday, { active: e.target.checked })}
              className="h-5 w-5"
            />
          </label>

          {row.active && (
            <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
              <NumField
                label={bs.partner.weekly.quantity}
                value={row.quantity}
                onChange={(n) => update(row.weekday, { quantity: n })}
              />
              <NumField
                label={bs.partner.weekly.price}
                value={row.price}
                onChange={(n) => update(row.weekday, { price: n })}
              />
              <NumField
                label={bs.partner.weekly.originalValue}
                value={row.original_value}
                onChange={(n) => update(row.weekday, { original_value: n })}
              />
              <div className="grid grid-cols-2 gap-2">
                <TimeField
                  label={bs.partner.weekly.pickupStart}
                  value={row.pickup_start}
                  onChange={(v) => update(row.weekday, { pickup_start: v })}
                />
                <TimeField
                  label={bs.partner.weekly.pickupEnd}
                  value={row.pickup_end}
                  onChange={(v) => update(row.weekday, { pickup_end: v })}
                />
              </div>
              <label className="col-span-2 block">
                <span className="text-neutral-600">{bs.partner.weekly.bagDescription}</span>
                <input
                  type="text"
                  value={row.bag_description}
                  onChange={(e) => update(row.weekday, { bag_description: e.target.value })}
                  className="mt-1 w-full rounded border border-neutral-300 px-3 py-2"
                />
              </label>
            </div>
          )}
        </section>
      ))}

      <button
        type="button"
        onClick={copyToAll}
        className="w-full rounded-xl border border-neutral-300 py-2 text-sm hover:bg-neutral-100"
      >
        {bs.partner.weekly.copyToAll}
      </button>

      {invalid && <p className="text-sm text-red-600">{bs.partner.weekly.invalid}</p>}
      {save.isSuccess && !save.isPending && (
        <p className="text-sm text-green-700">{bs.partner.weekly.saved}</p>
      )}

      <button
        type="button"
        onClick={() => save.mutate(rows)}
        disabled={save.isPending}
        className="w-full rounded-xl bg-neutral-900 py-3 text-sm font-medium text-white disabled:opacity-50"
      >
        {bs.partner.weekly.save}
      </button>
    </div>
  )
}

function NumField({
  label,
  value,
  onChange,
}: {
  label: string
  value: number
  onChange: (n: number) => void
}) {
  return (
    <label className="block">
      <span className="text-neutral-600">{label}</span>
      <input
        type="number"
        value={String(value)}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-1 w-full rounded border border-neutral-300 px-3 py-2"
      />
    </label>
  )
}

function TimeField({
  label,
  value,
  onChange,
}: {
  label: string
  value: string
  onChange: (v: string) => void
}) {
  return (
    <label className="block">
      <span className="text-neutral-600">{label}</span>
      <input
        type="time"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded border border-neutral-300 px-2 py-2"
      />
    </label>
  )
}

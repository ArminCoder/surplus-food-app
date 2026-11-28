import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { adminApi } from '../../api/admin'
import { PrimaryButton, SelectField, TextField } from '../../components/form'
import bs from '../../i18n/bs.json'

const CATEGORIES = ['bakery', 'pastry', 'restaurant', 'grocery', 'hotel', 'other'] as const

const EMPTY = {
  partner_id: '',
  name: '',
  address: '',
  municipality: '',
  lat: '',
  lng: '',
  category: '',
}

export default function StoresPanel() {
  const queryClient = useQueryClient()
  const stores = useQuery({ queryKey: ['admin-stores'], queryFn: adminApi.listStores })
  const partners = useQuery({ queryKey: ['admin-partners'], queryFn: adminApi.listPartners })
  const [form, setForm] = useState(EMPTY)

  const create = useMutation({
    mutationFn: () =>
      adminApi.createStore({
        partner_id: form.partner_id,
        name: form.name,
        address: form.address,
        municipality: form.municipality,
        lat: Number(form.lat),
        lng: Number(form.lng),
        category: form.category,
      }),
    onSuccess: () => {
      setForm(EMPTY)
      queryClient.invalidateQueries({ queryKey: ['admin-stores'] })
    },
  })

  const set = (key: keyof typeof EMPTY) => (value: string) =>
    setForm((f) => ({ ...f, [key]: value }))

  const partnerOptions = (partners.data ?? []).map((p) => ({ value: p.id, label: p.name }))
  const categoryOptions = CATEGORIES.map((c) => ({ value: c, label: bs.admin.categories[c] }))
  const partnerName = (id: string) => partners.data?.find((p) => p.id === id)?.name ?? id

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <h2 className="mb-3 font-semibold">{bs.admin.stores.title}</h2>
        {stores.isPending ? (
          <p className="text-sm text-neutral-500">{bs.common.loading}</p>
        ) : stores.data && stores.data.length > 0 ? (
          <table className="w-full text-left text-sm">
            <thead className="text-neutral-500">
              <tr>
                <th className="py-1 pr-3">{bs.admin.stores.name}</th>
                <th className="py-1 pr-3">{bs.admin.stores.partner}</th>
                <th className="py-1 pr-3">{bs.admin.stores.municipality}</th>
                <th className="py-1 pr-3">{bs.admin.stores.category}</th>
              </tr>
            </thead>
            <tbody>
              {stores.data.map((s) => (
                <tr key={s.id} className="border-t border-neutral-100">
                  <td className="py-1 pr-3">{s.name}</td>
                  <td className="py-1 pr-3">{partnerName(s.partner_id)}</td>
                  <td className="py-1 pr-3">{s.municipality}</td>
                  <td className="py-1 pr-3">{s.category}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-neutral-500">{bs.common.empty}</p>
        )}
      </section>

      <form
        onSubmit={onSubmit}
        className="space-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200"
      >
        <h2 className="font-semibold">{bs.admin.stores.create}</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <SelectField
            label={bs.admin.stores.partner}
            value={form.partner_id}
            onChange={set('partner_id')}
            options={partnerOptions}
            required
          />
          <TextField label={bs.admin.stores.name} value={form.name} onChange={set('name')} required />
          <TextField
            label={bs.admin.stores.address}
            value={form.address}
            onChange={set('address')}
            required
          />
          <TextField
            label={bs.admin.stores.municipality}
            value={form.municipality}
            onChange={set('municipality')}
            required
          />
          <TextField
            label={bs.admin.stores.lat}
            value={form.lat}
            onChange={set('lat')}
            type="number"
            step="any"
            required
          />
          <TextField
            label={bs.admin.stores.lng}
            value={form.lng}
            onChange={set('lng')}
            type="number"
            step="any"
            required
          />
          <SelectField
            label={bs.admin.stores.category}
            value={form.category}
            onChange={set('category')}
            options={categoryOptions}
            required
          />
        </div>
        {create.isError && <p className="text-sm text-red-600">{bs.common.error}</p>}
        <PrimaryButton disabled={create.isPending}>{bs.admin.stores.create}</PrimaryButton>
      </form>
    </div>
  )
}

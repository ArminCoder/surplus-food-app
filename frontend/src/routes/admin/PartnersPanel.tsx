import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { adminApi } from '../../api/admin'
import { PrimaryButton, TextField } from '../../components/form'
import bs from '../../i18n/bs.json'

const EMPTY = {
  name: '',
  contact_name: '',
  contact_phone: '',
  contact_email: '',
  fee_per_bag: '100',
}

export default function PartnersPanel() {
  const queryClient = useQueryClient()
  const partners = useQuery({ queryKey: ['admin-partners'], queryFn: adminApi.listPartners })
  const [form, setForm] = useState(EMPTY)

  const create = useMutation({
    mutationFn: () =>
      adminApi.createPartner({
        name: form.name,
        contact_name: form.contact_name,
        contact_phone: form.contact_phone,
        contact_email: form.contact_email,
        fee_per_bag: Number(form.fee_per_bag),
      }),
    onSuccess: () => {
      setForm(EMPTY)
      queryClient.invalidateQueries({ queryKey: ['admin-partners'] })
    },
  })

  const set = (key: keyof typeof EMPTY) => (value: string) =>
    setForm((f) => ({ ...f, [key]: value }))

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <h2 className="mb-3 font-semibold">{bs.admin.partners.title}</h2>
        {partners.isPending ? (
          <p className="text-sm text-neutral-500">{bs.common.loading}</p>
        ) : partners.data && partners.data.length > 0 ? (
          <table className="w-full text-left text-sm">
            <thead className="text-neutral-500">
              <tr>
                <th className="py-1 pr-3">{bs.admin.partners.name}</th>
                <th className="py-1 pr-3">{bs.admin.partners.contactEmail}</th>
                <th className="py-1 pr-3">{bs.admin.partners.feePerBag}</th>
                <th className="py-1 pr-3">{bs.admin.partners.freeUntil}</th>
              </tr>
            </thead>
            <tbody>
              {partners.data.map((p) => (
                <tr key={p.id} className="border-t border-neutral-100">
                  <td className="py-1 pr-3">{p.name}</td>
                  <td className="py-1 pr-3">{p.contact_email}</td>
                  <td className="py-1 pr-3">{p.fee_per_bag}</td>
                  <td className="py-1 pr-3">{p.free_until}</td>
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
        <h2 className="font-semibold">{bs.admin.partners.create}</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <TextField label={bs.admin.partners.name} value={form.name} onChange={set('name')} required />
          <TextField
            label={bs.admin.partners.contactName}
            value={form.contact_name}
            onChange={set('contact_name')}
            required
          />
          <TextField
            label={bs.admin.partners.contactPhone}
            value={form.contact_phone}
            onChange={set('contact_phone')}
            required
          />
          <TextField
            label={bs.admin.partners.contactEmail}
            value={form.contact_email}
            onChange={set('contact_email')}
            type="email"
            required
          />
          <TextField
            label={bs.admin.partners.feePerBag}
            value={form.fee_per_bag}
            onChange={set('fee_per_bag')}
            type="number"
          />
        </div>
        {create.isError && <p className="text-sm text-red-600">{bs.common.error}</p>}
        <PrimaryButton disabled={create.isPending}>{bs.admin.partners.create}</PrimaryButton>
      </form>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { adminApi } from '../../api/admin'
import { PrimaryButton, SelectField, TextField } from '../../components/form'
import bs from '../../i18n/bs.json'

const EMPTY = { partner_id: '', email: '', password: '', name: '' }

export default function StaffPanel() {
  const queryClient = useQueryClient()
  const staff = useQuery({ queryKey: ['admin-staff'], queryFn: adminApi.listStaff })
  const partners = useQuery({ queryKey: ['admin-partners'], queryFn: adminApi.listPartners })
  const [form, setForm] = useState(EMPTY)

  const create = useMutation({
    mutationFn: () => adminApi.createStaff(form),
    onSuccess: () => {
      setForm(EMPTY)
      queryClient.invalidateQueries({ queryKey: ['admin-staff'] })
    },
  })

  const set = (key: keyof typeof EMPTY) => (value: string) =>
    setForm((f) => ({ ...f, [key]: value }))

  const partnerOptions = (partners.data ?? []).map((p) => ({ value: p.id, label: p.name }))
  const partnerName = (id: string) => partners.data?.find((p) => p.id === id)?.name ?? id

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <h2 className="mb-3 font-semibold">{bs.admin.staff.title}</h2>
        {staff.isPending ? (
          <p className="text-sm text-neutral-500">{bs.common.loading}</p>
        ) : staff.data && staff.data.length > 0 ? (
          <table className="w-full text-left text-sm">
            <thead className="text-neutral-500">
              <tr>
                <th className="py-1 pr-3">{bs.admin.staff.email}</th>
                <th className="py-1 pr-3">{bs.admin.staff.name}</th>
                <th className="py-1 pr-3">{bs.admin.staff.partner}</th>
                <th className="py-1 pr-3">{bs.common.active}</th>
              </tr>
            </thead>
            <tbody>
              {staff.data.map((s) => (
                <tr key={s.id} className="border-t border-neutral-100">
                  <td className="py-1 pr-3">{s.email}</td>
                  <td className="py-1 pr-3">{s.name}</td>
                  <td className="py-1 pr-3">{partnerName(s.partner_id)}</td>
                  <td className="py-1 pr-3">{s.active ? bs.common.yes : bs.common.no}</td>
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
        <h2 className="font-semibold">{bs.admin.staff.create}</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <SelectField
            label={bs.admin.staff.partner}
            value={form.partner_id}
            onChange={set('partner_id')}
            options={partnerOptions}
            required
          />
          <TextField label={bs.admin.staff.name} value={form.name} onChange={set('name')} required />
          <TextField
            label={bs.admin.staff.email}
            value={form.email}
            onChange={set('email')}
            type="email"
            required
          />
          <TextField
            label={bs.admin.staff.password}
            value={form.password}
            onChange={set('password')}
            type="password"
            required
          />
        </div>
        {create.isError && <p className="text-sm text-red-600">{bs.common.error}</p>}
        <PrimaryButton disabled={create.isPending}>{bs.admin.staff.create}</PrimaryButton>
      </form>
    </div>
  )
}

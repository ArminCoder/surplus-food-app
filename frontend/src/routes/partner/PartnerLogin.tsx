import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { partnerApi } from '../../api/partner'
import { PrimaryButton, TextField } from '../../components/form'
import bs from '../../i18n/bs.json'

export default function PartnerLogin() {
  const queryClient = useQueryClient()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const login = useMutation({
    mutationFn: () => partnerApi.login(email, password),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['partner-me'] }),
  })

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    login.mutate()
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-100 p-6">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-sm space-y-4 rounded-xl bg-white p-6 shadow-sm ring-1 ring-neutral-200"
      >
        <h1 className="text-lg font-semibold">{bs.partner.login.title}</h1>
        <TextField
          label={bs.partner.login.email}
          value={email}
          onChange={setEmail}
          type="email"
          required
        />
        <TextField
          label={bs.partner.login.password}
          value={password}
          onChange={setPassword}
          type="password"
          required
        />
        {login.isError && <p className="text-sm text-red-600">{bs.partner.login.error}</p>}
        <PrimaryButton disabled={login.isPending}>{bs.partner.login.submit}</PrimaryButton>
      </form>
    </div>
  )
}

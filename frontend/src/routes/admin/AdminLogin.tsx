import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { adminApi } from '../../api/admin'
import { PrimaryButton, TextField } from '../../components/form'
import bs from '../../i18n/bs.json'

export default function AdminLogin() {
  const queryClient = useQueryClient()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const login = useMutation({
    mutationFn: () => adminApi.login(email, password),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin-me'] }),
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
        <h1 className="text-lg font-semibold">{bs.admin.login.title}</h1>
        <TextField label={bs.admin.login.email} value={email} onChange={setEmail} type="email" required />
        <TextField
          label={bs.admin.login.password}
          value={password}
          onChange={setPassword}
          type="password"
          required
        />
        {login.isError && <p className="text-sm text-red-600">{bs.admin.login.error}</p>}
        <PrimaryButton disabled={login.isPending}>{bs.admin.login.submit}</PrimaryButton>
      </form>
    </div>
  )
}

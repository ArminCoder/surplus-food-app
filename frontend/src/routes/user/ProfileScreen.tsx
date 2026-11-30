import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import { errorText } from '../../lib/errors'
import { useUser } from './UserContext'

export default function ProfileScreen() {
  const { authed, openLogin } = useUser()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  const me = useQuery({ queryKey: ['user-me'], queryFn: userApi.me, retry: false })

  // Seed the name field once, from the loaded profile (render-phase guard).
  const [name, setName] = useState('')
  const [seededId, setSeededId] = useState<string | null>(null)
  if (me.data && me.data.id !== seededId) {
    setSeededId(me.data.id)
    setName(me.data.name ?? '')
  }

  const [confirmDelete, setConfirmDelete] = useState(false)

  const save = useMutation({
    mutationFn: () => userApi.updateMe(name.trim()),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['user-me'] }),
  })

  const logout = useMutation({
    mutationFn: userApi.logout,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['user-me'] })
      navigate('/')
    },
  })

  const del = useMutation({
    mutationFn: userApi.deleteMe,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['user-me'] })
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
      navigate('/')
    },
  })

  if (!authed) {
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-semibold">{bs.user.profile.title}</h1>
        <p className="text-sm text-neutral-500">{bs.user.profile.loginPrompt}</p>
        <button
          type="button"
          onClick={openLogin}
          className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-medium text-white"
        >
          {bs.user.profile.login}
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">{bs.user.profile.title}</h1>

      <section className="space-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
        <label className="block text-sm">
          <span className="text-neutral-600">{bs.user.profile.nameLabel}</span>
          <input
            type="text"
            value={name}
            placeholder={bs.user.profile.namePlaceholder}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full rounded border border-neutral-300 px-3 py-2"
          />
        </label>
        {me.data?.phone && <p className="text-xs text-neutral-400">{me.data.phone}</p>}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => save.mutate()}
            disabled={save.isPending}
            className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {bs.user.profile.save}
          </button>
          {save.isSuccess && <span className="text-sm text-emerald-700">{bs.user.profile.saved}</span>}
          {save.isError && <span className="text-sm text-red-600">{errorText(save.error)}</span>}
        </div>
      </section>

      <section className="rounded-xl bg-white p-4 text-sm shadow-sm ring-1 ring-neutral-200">
        <h2 className="mb-2 font-medium text-neutral-700">{bs.user.profile.legal}</h2>
        <div className="flex flex-col gap-2">
          <Link to="/uslovi" className="text-emerald-700">
            {bs.user.profile.terms}
          </Link>
          <Link to="/privatnost" className="text-emerald-700">
            {bs.user.profile.privacy}
          </Link>
        </div>
      </section>

      <button
        type="button"
        onClick={() => logout.mutate()}
        disabled={logout.isPending}
        className="w-full rounded-xl border border-neutral-300 py-3 text-sm disabled:opacity-50"
      >
        {bs.user.profile.logout}
      </button>

      <section className="space-y-3 rounded-xl border border-red-200 bg-red-50 p-4">
        <h2 className="text-sm font-medium text-red-700">{bs.user.profile.dangerZone}</h2>
        {!confirmDelete ? (
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="w-full rounded-xl border border-red-300 py-3 text-sm text-red-700 hover:bg-red-100"
          >
            {bs.user.profile.delete}
          </button>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-red-700">{bs.user.profile.deleteQuestion}</p>
            {del.isError && <p className="text-sm text-red-700">{errorText(del.error)}</p>}
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="flex-1 rounded-xl border border-neutral-300 bg-white py-3 text-sm"
              >
                {bs.user.profile.deleteCancel}
              </button>
              <button
                type="button"
                onClick={() => del.mutate()}
                disabled={del.isPending}
                className="flex-1 rounded-xl bg-red-600 py-3 text-sm font-medium text-white disabled:opacity-50"
              >
                {del.isPending ? bs.user.profile.deleting : bs.user.profile.deleteConfirm}
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

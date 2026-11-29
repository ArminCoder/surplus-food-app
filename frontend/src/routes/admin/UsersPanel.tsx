import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { adminApi, type UserAdmin } from '../../api/admin'
import bs from '../../i18n/bs.json'

function isBlocked(user: UserAdmin): boolean {
  return user.blocked_until != null && new Date(user.blocked_until) > new Date()
}

export default function UsersPanel() {
  const queryClient = useQueryClient()
  const users = useQuery({ queryKey: ['admin-users'], queryFn: adminApi.listUsers })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['admin-users'] })
  const block = useMutation({ mutationFn: (id: string) => adminApi.blockUser(id), onSuccess: invalidate })
  const unblock = useMutation({ mutationFn: (id: string) => adminApi.unblockUser(id), onSuccess: invalidate })
  const busy = block.isPending || unblock.isPending

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
      <h2 className="mb-3 font-semibold">{bs.admin.users.title}</h2>
      {users.isPending ? (
        <p className="text-sm text-neutral-500">{bs.common.loading}</p>
      ) : users.data && users.data.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-neutral-500">
            <tr>
              <th className="py-1 pr-3">{bs.admin.users.phone}</th>
              <th className="py-1 pr-3">{bs.admin.users.name}</th>
              <th className="py-1 pr-3">{bs.admin.users.status}</th>
              <th className="py-1 pr-3">{bs.admin.users.source}</th>
              <th className="py-1 pr-3" />
            </tr>
          </thead>
          <tbody>
            {users.data.map((u) => {
              const blocked = isBlocked(u)
              return (
                <tr key={u.id} className="border-t border-neutral-100">
                  <td className="py-1 pr-3">{u.phone ?? '—'}</td>
                  <td className="py-1 pr-3">{u.name ?? '—'}</td>
                  <td className="py-1 pr-3">
                    {blocked ? (
                      <span className="text-red-600">
                        {bs.admin.users.blocked}
                        {u.blocked_until && ` (${new Date(u.blocked_until).toLocaleDateString('bs-BA')})`}
                      </span>
                    ) : (
                      bs.admin.users.active
                    )}
                  </td>
                  <td className="py-1 pr-3 text-neutral-500">{u.block_source ?? '—'}</td>
                  <td className="py-1 pr-3 text-right">
                    {blocked ? (
                      <button
                        type="button"
                        onClick={() => unblock.mutate(u.id)}
                        disabled={busy}
                        className="rounded border border-neutral-300 px-3 py-1 text-xs disabled:opacity-40"
                      >
                        {bs.admin.users.unblock}
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => block.mutate(u.id)}
                        disabled={busy}
                        className="rounded border border-red-300 px-3 py-1 text-xs text-red-600 disabled:opacity-40"
                      >
                        {bs.admin.users.block}
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      ) : (
        <p className="text-sm text-neutral-500">{bs.common.empty}</p>
      )}
    </section>
  )
}

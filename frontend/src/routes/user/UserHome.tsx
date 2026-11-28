import { useQuery } from '@tanstack/react-query'
import { fetchHealth } from '../../api/client'
import bs from '../../i18n/bs.json'

const appName = import.meta.env.VITE_APP_NAME ?? 'Surplus Food'

export default function UserHome() {
  const health = useQuery({ queryKey: ['health'], queryFn: fetchHealth })

  const statusText = health.isPending
    ? bs.health.checking
    : health.isSuccess && health.data.status === 'ok'
      ? bs.health.ok
      : bs.health.error

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-6 text-neutral-900">
      <main className="w-full max-w-sm rounded-2xl bg-white p-6 text-center shadow-sm ring-1 ring-neutral-200">
        <h1 className="text-2xl font-semibold">{appName}</h1>
        <p className="mt-2 text-sm text-neutral-500">{bs.app.tagline}</p>
        <div className="mt-6 rounded-xl bg-neutral-100 p-4">
          <p className="text-xs tracking-wide text-neutral-400 uppercase">{bs.health.label}</p>
          <p className="mt-1 text-base font-medium">{statusText}</p>
        </div>
      </main>
    </div>
  )
}

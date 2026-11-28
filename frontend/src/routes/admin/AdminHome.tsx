import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../../api/admin'
import bs from '../../i18n/bs.json'
import AdminDashboard from './AdminDashboard'
import AdminLogin from './AdminLogin'

export default function AdminHome() {
  const me = useQuery({ queryKey: ['admin-me'], queryFn: adminApi.me, retry: false })

  if (me.isPending) {
    return <div className="p-6 text-neutral-500">{bs.common.loading}</div>
  }
  if (me.isError) {
    return <AdminLogin />
  }
  return <AdminDashboard email={me.data.email} />
}

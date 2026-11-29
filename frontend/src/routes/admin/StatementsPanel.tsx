import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { adminApi } from '../../api/admin'
import bs from '../../i18n/bs.json'
import { formatKm } from '../../lib/format'

function currentMonth(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

export default function StatementsPanel() {
  const [month, setMonth] = useState(currentMonth)
  const statements = useQuery({
    queryKey: ['admin-statements', month],
    queryFn: () => adminApi.statements(month),
  })

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-neutral-200">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold">{bs.admin.statements.title}</h2>
        <div className="flex items-center gap-2">
          <label className="text-sm text-neutral-600">
            {bs.admin.statements.month}{' '}
            <input
              type="month"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              className="rounded border border-neutral-300 px-2 py-1"
            />
          </label>
          <a
            href={adminApi.statementsCsvUrl(month)}
            className="rounded border border-neutral-300 px-3 py-1.5 text-sm hover:bg-neutral-100"
          >
            {bs.admin.statements.downloadCsv}
          </a>
        </div>
      </div>

      {statements.isPending ? (
        <p className="text-sm text-neutral-500">{bs.common.loading}</p>
      ) : statements.data && statements.data.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-neutral-500">
            <tr>
              <th className="py-1 pr-3">{bs.admin.statements.partner}</th>
              <th className="py-1 pr-3 text-right">{bs.admin.statements.pickedUp}</th>
              <th className="py-1 pr-3 text-right">{bs.admin.statements.fee}</th>
            </tr>
          </thead>
          <tbody>
            {statements.data.map((row) => (
              <tr key={row.partner_id} className="border-t border-neutral-100">
                <td className="py-1 pr-3">{row.partner_name}</td>
                <td className="py-1 pr-3 text-right">{row.bags_picked_up}</td>
                <td className="py-1 pr-3 text-right">{formatKm(row.fee_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-sm text-neutral-500">{bs.common.empty}</p>
      )}
    </section>
  )
}

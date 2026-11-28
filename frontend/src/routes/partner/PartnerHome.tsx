import bs from '../../i18n/bs.json'

export default function PartnerHome() {
  return (
    <div className="min-h-screen bg-neutral-50 p-6 text-neutral-900">
      <h1 className="text-xl font-semibold">{bs.partner.title}</h1>
      <p className="mt-2 text-sm text-neutral-500">{bs.common.comingSoon}</p>
    </div>
  )
}

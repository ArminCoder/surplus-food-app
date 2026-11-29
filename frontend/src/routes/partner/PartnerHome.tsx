import { useQuery } from '@tanstack/react-query'
import { partnerApi } from '../../api/partner'
import bs from '../../i18n/bs.json'
import PartnerApp from './PartnerApp'
import PartnerLogin from './PartnerLogin'

export default function PartnerHome() {
  const me = useQuery({ queryKey: ['partner-me'], queryFn: partnerApi.me, retry: false })

  if (me.isPending) {
    return <div className="p-6 text-neutral-500">{bs.common.loading}</div>
  }
  if (me.isError) {
    return <PartnerLogin />
  }
  return <PartnerApp staff={me.data} />
}

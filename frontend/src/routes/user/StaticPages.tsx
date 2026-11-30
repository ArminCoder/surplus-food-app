import { Link } from 'react-router-dom'
import bs from '../../i18n/bs.json'

function StaticPage({ title, body }: { title: string; body: string }) {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="text-sm leading-relaxed text-neutral-600">{body}</p>
      <Link to="/profil" className="inline-block text-sm text-emerald-700">
        {bs.user.pages.back}
      </Link>
    </div>
  )
}

export function TermsPage() {
  return <StaticPage title={bs.user.pages.termsTitle} body={bs.user.pages.termsBody} />
}

export function PrivacyPage() {
  return <StaticPage title={bs.user.pages.privacyTitle} body={bs.user.pages.privacyBody} />
}

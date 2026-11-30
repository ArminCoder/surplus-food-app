import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { type Coords, userApi } from '../../api/user'
import bs from '../../i18n/bs.json'
import LoginSheet from './LoginSheet'
import MapView from './MapView'
import MyReservations from './MyReservations'
import OfferDetail from './OfferDetail'
import OffersList from './OffersList'
import ProfileScreen from './ProfileScreen'
import ReservationView from './ReservationView'
import { PrivacyPage, TermsPage } from './StaticPages'
import { UserContext } from './UserContext'

export default function UserApp() {
  const [coords, setCoords] = useState<Coords | null>(null)
  const [loginOpen, setLoginOpen] = useState(false)

  const me = useQuery({ queryKey: ['user-me'], queryFn: userApi.me, retry: false })

  useEffect(() => {
    if (!navigator.geolocation) return
    navigator.geolocation.getCurrentPosition(
      (pos) => setCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      () => setCoords(null), // refused: fall back to Sarajevo centre in the views
      { timeout: 8000 },
    )
  }, [])

  const navItems = [
    { to: '/', label: bs.user.nav.offers, end: true },
    { to: '/mapa', label: bs.user.nav.map, end: false },
    { to: '/moje', label: bs.user.nav.mine, end: false },
    { to: '/profil', label: bs.user.nav.profile, end: false },
  ]

  return (
    <UserContext.Provider
      value={{ authed: me.isSuccess, coords, openLogin: () => setLoginOpen(true) }}
    >
      <div className="mx-auto flex min-h-screen max-w-xl flex-col bg-neutral-50">
        <main className="flex-1 p-4 pb-24">
          <Routes>
            <Route index element={<OffersList />} />
            <Route path="mapa" element={<MapView />} />
            <Route path="moje" element={<MyReservations />} />
            <Route path="profil" element={<ProfileScreen />} />
            <Route path="uslovi" element={<TermsPage />} />
            <Route path="privatnost" element={<PrivacyPage />} />
            <Route path="ponuda/:id" element={<OfferDetail />} />
            <Route path="rezervacija/:id" element={<ReservationView />} />
          </Routes>
        </main>

        <nav className="fixed inset-x-0 bottom-0 mx-auto flex max-w-xl border-t border-neutral-200 bg-white">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex-1 py-3 text-center text-sm ${
                  isActive ? 'font-semibold text-emerald-700' : 'text-neutral-500'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        {loginOpen && <LoginSheet onClose={() => setLoginOpen(false)} />}
      </div>
    </UserContext.Provider>
  )
}

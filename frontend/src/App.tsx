import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import bs from './i18n/bs.json'
import UserHome from './routes/user/UserHome'

// Partner and admin areas are loaded lazily (BRIEF section 3).
const PartnerHome = lazy(() => import('./routes/partner/PartnerHome'))
const AdminHome = lazy(() => import('./routes/admin/AdminHome'))

function App() {
  return (
    <Suspense
      fallback={<div className="p-6 text-center text-neutral-500">{bs.app.loading}</div>}
    >
      <Routes>
        <Route path="/" element={<UserHome />} />
        <Route path="/partner/*" element={<PartnerHome />} />
        <Route path="/admin/*" element={<AdminHome />} />
      </Routes>
    </Suspense>
  )
}

export default App

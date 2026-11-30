import { apiFetch } from './client'

export interface UserMe {
  id: string
  phone: string | null
  name: string | null
}

export interface StoreSummary {
  id: string
  name: string
  category: string
  address: string
  municipality: string
  lat: number
  lng: number
  photo_url: string | null
  description: string | null
}

export interface OfferSummary {
  id: string
  date: string
  price: number
  original_value: number
  pickup_start: string
  pickup_end: string
  bag_description: string
  status: string
}

export interface OfferListItem {
  offer: OfferSummary
  store: StoreSummary
  bags_left: number
  distance_km: number | null
}

export interface Rating {
  stars: number
  comment: string | null
}

export interface Reservation {
  id: string
  status: string
  quantity: number
  pickup_code: string
  price_snapshot: number
  created_at: string
  cancelled_at: string | null
  can_cancel: boolean
  can_rate: boolean
  rating: Rating | null
  offer: OfferSummary
  store: StoreSummary
}

export interface Coords {
  lat: number
  lng: number
}

function post<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export const userApi = {
  me: () => apiFetch<UserMe>('/api/v1/me'),
  updateMe: (name: string) =>
    apiFetch<UserMe>('/api/v1/me', { method: 'PATCH', body: JSON.stringify({ name }) }),
  deleteMe: () => apiFetch<void>('/api/v1/me', { method: 'DELETE' }),
  requestOtp: (phone: string) => post<{ status: string }>('/api/v1/auth/otp/request', { phone }),
  verifyOtp: (phone: string, code: string) =>
    post<UserMe>('/api/v1/auth/otp/verify', { phone, code }),
  logout: () => post<{ status: string }>('/api/v1/auth/logout', {}),

  listOffers: (coords: Coords | null) => {
    const q = coords ? `?lat=${coords.lat}&lng=${coords.lng}` : ''
    return apiFetch<OfferListItem[]>(`/api/v1/offers${q}`)
  },
  getOffer: (id: string) => apiFetch<OfferListItem>(`/api/v1/offers/${id}`),

  reserve: (offerId: string, quantity: number) =>
    post<Reservation>(`/api/v1/offers/${offerId}/reservations`, { quantity }),
  listReservations: () => apiFetch<Reservation[]>('/api/v1/reservations'),
  cancel: (reservationId: string) =>
    post<Reservation>(`/api/v1/reservations/${reservationId}/cancel`, {}),
  rate: (reservationId: string, stars: number, comment: string | null) =>
    post<Reservation>(`/api/v1/reservations/${reservationId}/rating`, { stars, comment }),
}

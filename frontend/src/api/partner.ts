import { apiFetch } from './client'

export interface StaffMe {
  id: string
  partner_id: string
  email: string
  name: string
}

export interface PartnerStore {
  id: string
  partner_id: string
  name: string
  address: string
  municipality: string
  lat: number
  lng: number
  category: string
  photo_url: string | null
  description: string | null
  active: boolean
}

export interface WeeklyPlanRow {
  weekday: number
  quantity: number
  price: number
  original_value: number
  pickup_start: string // "HH:MM" or "HH:MM:SS"
  pickup_end: string
  bag_description: string
  active: boolean
}

export interface Offer {
  id: string
  store_id: string
  date: string
  quantity_total: number
  quantity_reserved: number
  price: number
  original_value: number
  pickup_start: string
  pickup_end: string
  bag_description: string
  status: string
}

export interface ReservationRow {
  id: string
  name: string | null
  quantity: number
  pickup_code: string
  status: string
  picked_up_at: string | null
  fee_snapshot: number | null
  created_at: string
}

export interface Today {
  offer: Offer | null
  reservations: ReservationRow[]
}

export interface PartnerStats {
  bags_offered: number
  bags_sold: number
  bags_picked_up: number
  bags_no_show: number
  money_earned: number
  fee: number
}

function post<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export const partnerApi = {
  me: () => apiFetch<StaffMe>('/api/v1/partner/me'),
  login: (email: string, password: string) =>
    post<StaffMe>('/api/v1/partner/auth/login', { email, password }),
  logout: () => post<{ status: string }>('/api/v1/partner/auth/logout', {}),

  listStores: () => apiFetch<PartnerStore[]>('/api/v1/partner/stores'),

  getWeeklyPlan: (storeId: string) =>
    apiFetch<WeeklyPlanRow[]>(`/api/v1/partner/stores/${storeId}/weekly-plan`),
  putWeeklyPlan: (storeId: string, rows: WeeklyPlanRow[]) =>
    apiFetch<WeeklyPlanRow[]>(`/api/v1/partner/stores/${storeId}/weekly-plan`, {
      method: 'PUT',
      body: JSON.stringify({ rows }),
    }),

  getToday: (storeId: string) => apiFetch<Today>(`/api/v1/partner/stores/${storeId}/today`),
  setQuantity: (offerId: string, quantity: number) =>
    apiFetch<Offer>(`/api/v1/partner/offers/${offerId}`, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }),
  cancelOffer: (offerId: string) => post<Offer>(`/api/v1/partner/offers/${offerId}/cancel`, {}),

  pickup: (reservationId: string) =>
    post<ReservationRow>(`/api/v1/partner/reservations/${reservationId}/pickup`, {}),
  pickupByCode: (storeId: string, code: string) =>
    post<ReservationRow>('/api/v1/partner/reservations/pickup-by-code', {
      store_id: storeId,
      code,
    }),
  noShow: (reservationId: string) =>
    post<ReservationRow>(`/api/v1/partner/reservations/${reservationId}/no-show`, {}),
  undo: (reservationId: string) =>
    post<ReservationRow>(`/api/v1/partner/reservations/${reservationId}/undo`, {}),

  stats: (month: string) => apiFetch<PartnerStats>(`/api/v1/partner/stats?month=${month}`),
}

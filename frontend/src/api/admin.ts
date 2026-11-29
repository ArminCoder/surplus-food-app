import { apiFetch } from './client'

export interface Admin {
  id: string
  email: string
}

export interface Partner {
  id: string
  name: string
  legal_name: string | null
  contact_name: string
  contact_phone: string
  contact_email: string
  fee_per_bag: number
  free_until: string
  active: boolean
  created_at: string
}

export interface Store {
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

export interface Staff {
  id: string
  partner_id: string
  email: string
  name: string
  active: boolean
}

export interface UserAdmin {
  id: string
  phone: string | null
  name: string | null
  blocked_until: string | null
  block_reason: string | null
  block_source: string | null
  created_at: string
}

export interface DashboardData {
  active_offers: number
  bags_offered: number
  bags_reserved: number
  bags_picked_up: number
  bags_no_show: number
  no_show_rate: number
}

export interface StatementRow {
  partner_id: string
  partner_name: string
  bags_picked_up: number
  fee_total: number
}

export interface PartnerCreate {
  name: string
  legal_name?: string | null
  contact_name: string
  contact_phone: string
  contact_email: string
  fee_per_bag?: number
}

export interface StoreCreate {
  partner_id: string
  name: string
  address: string
  municipality: string
  lat: number
  lng: number
  category: string
}

export interface StaffCreate {
  partner_id: string
  email: string
  password: string
  name: string
}

function post<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export const adminApi = {
  me: () => apiFetch<Admin>('/api/v1/admin/me'),
  login: (email: string, password: string) =>
    post<Admin>('/api/v1/admin/auth/login', { email, password }),
  logout: () => post<{ status: string }>('/api/v1/admin/auth/logout', {}),

  listPartners: () => apiFetch<Partner[]>('/api/v1/admin/partners'),
  createPartner: (body: PartnerCreate) => post<Partner>('/api/v1/admin/partners', body),

  listStores: () => apiFetch<Store[]>('/api/v1/admin/stores'),
  createStore: (body: StoreCreate) => post<Store>('/api/v1/admin/stores', body),

  listStaff: () => apiFetch<Staff[]>('/api/v1/admin/staff'),
  createStaff: (body: StaffCreate) => post<Staff>('/api/v1/admin/staff', body),

  listUsers: () => apiFetch<UserAdmin[]>('/api/v1/admin/users'),
  blockUser: (id: string, reason?: string) =>
    post<UserAdmin>(`/api/v1/admin/users/${id}/block`, { reason: reason ?? null }),
  unblockUser: (id: string) => post<UserAdmin>(`/api/v1/admin/users/${id}/unblock`, {}),

  dashboard: () => apiFetch<DashboardData>('/api/v1/admin/dashboard'),
  statements: (month: string) =>
    apiFetch<StatementRow[]>(`/api/v1/admin/statements?month=${month}`),
  statementsCsvUrl: (month: string) => `/api/v1/admin/statements.csv?month=${month}`,
}

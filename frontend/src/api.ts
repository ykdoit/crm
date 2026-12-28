const API_BASE = '/api/v1'
const TOKEN_KEY = 'crm_access_token'

export type Row = Record<string, any>

export interface OptionItem {
  label: string
  value: string
}

export interface PageResult<T = Row> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface UserInfo {
  id: number
  username: string
  name: string
  phone?: string | null
  status: string
  role_id?: number | null
  role_code: string
  role_name: string
  permissions: string[]
  data_scope: string
  last_login_at?: string | null
}

export interface LoginResult {
  access_token: string
  token_type: string
  user: UserInfo
}

export interface MetaData {
  owners: { id: number; name: string; username: string }[]
  dicts: Record<string, OptionItem[]>
  lead_statuses: OptionItem[]
  opportunity_stages: OptionItem[]
  contract_statuses: OptionItem[]
  customer_levels: OptionItem[]
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

function qs(params: Record<string, unknown> = {}): string {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    search.append(key, String(value))
  })
  const text = search.toString()
  return text ? `?${text}` : ''
}

async function request<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (options.body && typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  let payload: any = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  if (response.status === 401 && path !== '/auth/login') {
    setToken('')
    window.dispatchEvent(new Event('crm-auth-expired'))
  }
  if (!response.ok || !payload || payload.code !== 'OK') {
    const message = payload?.message || `请求失败（${response.status}）`
    throw new Error(message)
  }
  return payload.data as T
}

export const api = {
  login: (account: string, password: string) =>
    request<LoginResult>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ account, password }),
    }),
  me: () => request<UserInfo>('/auth/me'),
  logout: () => request('/auth/logout', { method: 'POST' }),
  meta: () => request<MetaData>('/crm/meta'),

  // 线索
  leads: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/leads' + qs(params)),
  createLead: (body: Row) =>
    request<Row>('/crm/leads', { method: 'POST', body: JSON.stringify(body) }),
  updateLead: (id: number, body: Row) =>
    request<Row>(`/crm/leads/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  assignLead: (id: number, ownerId: number) =>
    request<Row>(`/crm/leads/${id}/assign`, { method: 'POST', body: JSON.stringify({ owner_id: ownerId }) }),
  convertLead: (id: number) =>
    request<{ lead: Row; customer: Row }>(`/crm/leads/${id}/convert`, { method: 'POST' }),
  deleteLead: (id: number) => request(`/crm/leads/${id}`, { method: 'DELETE' }),

  // 客户
  customers: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/customers' + qs(params)),
  createCustomer: (body: Row) =>
    request<Row>('/crm/customers', { method: 'POST', body: JSON.stringify(body) }),
  updateCustomer: (id: number, body: Row) =>
    request<Row>(`/crm/customers/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  transferCustomer: (id: number, ownerId: number) =>
    request<Row>(`/crm/customers/${id}/transfer`, { method: 'POST', body: JSON.stringify({ owner_id: ownerId }) }),
  deleteCustomer: (id: number) => request(`/crm/customers/${id}`, { method: 'DELETE' }),
  customerDetail: (id: number) => request<Row>(`/crm/customers/${id}/detail`),
  checkDuplicateCustomer: (name: string) =>
    request<{ items: Row[] }>('/crm/customers/check-duplicate' + qs({ name })),

  // 联系人
  contacts: (customerId: number) =>
    request<{ items: Row[] }>(`/crm/customers/${customerId}/contacts`),
  createContact: (customerId: number, body: Row) =>
    request<Row>(`/crm/customers/${customerId}/contacts`, { method: 'POST', body: JSON.stringify(body) }),
  updateContact: (id: number, body: Row) =>
    request<Row>(`/crm/contacts/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteContact: (id: number) => request(`/crm/contacts/${id}`, { method: 'DELETE' }),

  // 跟进
  followUps: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/follow-ups' + qs(params)),
  createFollowUp: (body: Row) =>
    request<Row>('/crm/follow-ups', { method: 'POST', body: JSON.stringify(body) }),
  updateFollowUp: (id: number, body: Row) =>
    request<Row>(`/crm/follow-ups/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteFollowUp: (id: number) => request(`/crm/follow-ups/${id}`, { method: 'DELETE' }),

  // 商机
  opportunities: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/opportunities' + qs(params)),
  createOpportunity: (body: Row) =>
    request<Row>('/crm/opportunities', { method: 'POST', body: JSON.stringify(body) }),
  updateOpportunity: (id: number, body: Row) =>
    request<Row>(`/crm/opportunities/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteOpportunity: (id: number) => request(`/crm/opportunities/${id}`, { method: 'DELETE' }),

  // 合同与回款
  contracts: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/contracts' + qs(params)),
  createContract: (body: Row) =>
    request<Row>('/crm/contracts', { method: 'POST', body: JSON.stringify(body) }),
  updateContract: (id: number, body: Row) =>
    request<Row>(`/crm/contracts/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteContract: (id: number) => request(`/crm/contracts/${id}`, { method: 'DELETE' }),
  payments: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/crm/payments' + qs(params)),
  createPayment: (body: Row) =>
    request<Row>('/crm/payments', { method: 'POST', body: JSON.stringify(body) }),
  updatePayment: (id: number, body: Row) =>
    request<Row>(`/crm/payments/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deletePayment: (id: number) => request(`/crm/payments/${id}`, { method: 'DELETE' }),

  // 报表
  reportSummary: () => request<Row>('/crm/reports/summary'),
  downloadReport: async (type: string, format: 'csv' | 'xlsx') => {
    const token = getToken()
    const response = await fetch(`${API_BASE}/crm/reports/export?type=${encodeURIComponent(type)}&format=${format}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      let message = `导出失败（${response.status}）`
      try {
        const body = await response.json()
        if (body?.message) message = body.message
      } catch {
        // ignore
      }
      if (response.status === 401) {
        setToken('')
        window.dispatchEvent(new Event('crm-auth-expired'))
      }
      throw new Error(message)
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `crm_${type}.${format}`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },

  // 系统管理
  users: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/admin/users' + qs(params)),
  createUser: (body: Row) => request<Row>('/admin/users', { method: 'POST', body: JSON.stringify(body) }),
  updateUser: (id: number, body: Row) =>
    request<Row>(`/admin/users/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteUser: (id: number) => request(`/admin/users/${id}`, { method: 'DELETE' }),
  roles: () => request<{ items: Row[]; total: number }>('/admin/roles'),
  createRole: (body: Row) => request<Row>('/admin/roles', { method: 'POST', body: JSON.stringify(body) }),
  updateRole: (id: number, body: Row) =>
    request<Row>(`/admin/roles/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteRole: (id: number) => request(`/admin/roles/${id}`, { method: 'DELETE' }),
  permissions: () => request<{ items: { code: string; name: string }[] }>('/admin/permissions'),
  dicts: (params: Record<string, unknown> = {}) =>
    request<{ items: Row[]; total: number; categories: string[] }>('/admin/dicts' + qs(params)),
  createDict: (body: Row) => request<Row>('/admin/dicts', { method: 'POST', body: JSON.stringify(body) }),
  updateDict: (id: number, body: Row) =>
    request<Row>(`/admin/dicts/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteDict: (id: number) => request(`/admin/dicts/${id}`, { method: 'DELETE' }),
  logs: (params: Record<string, unknown> = {}) =>
    request<PageResult>('/admin/logs' + qs(params)),
}

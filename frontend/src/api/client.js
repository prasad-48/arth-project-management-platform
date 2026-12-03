export function resolveApiBaseUrl(env = import.meta.env) {
  return env?.VITE_API_BASE_URL || '/api'
}

const API_BASE_URL = resolveApiBaseUrl()

function getToken() {
  return typeof localStorage === 'undefined' ? null : localStorage.getItem('arth_access_token')
}

export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')

  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json') ? await response.json() : null

  if (!response.ok) {
    let detail = 'Request failed'
    if (typeof body?.detail === 'string') detail = body.detail
    if (Array.isArray(body?.detail)) detail = body.detail.map((item) => item.msg).join(', ')
    const error = new Error(detail)
    error.status = response.status
    throw error
  }

  return body
}

export const authApi = {
  register: (payload) => apiRequest('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => apiRequest('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => apiRequest('/auth/me'),
  logout: () => apiRequest('/auth/logout', { method: 'POST' }),
}

export const projectApi = {
  list: () => apiRequest('/projects'),
  create: (payload) => apiRequest('/projects', { method: 'POST', body: JSON.stringify(payload) }),
  detail: (projectId) => apiRequest(`/projects/${projectId}`),
  update: (projectId, payload) => apiRequest(`/projects/${projectId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  remove: (projectId) => apiRequest(`/projects/${projectId}`, { method: 'DELETE' }),
  addMember: (projectId, userId) => apiRequest(`/projects/${projectId}/members`, {
    method: 'POST',
    body: JSON.stringify({ user_id: userId }),
  }),
  removeMember: (projectId, userId) => apiRequest(`/projects/${projectId}/members/${userId}`, { method: 'DELETE' }),
}

export const taskApi = {
  list: (projectId, params = {}) => {
    const query = new URLSearchParams()
    Object.entries(params).forEach(([key, value]) => {
      if (value !== '' && value !== null && value !== undefined) query.set(key, value)
    })
    const suffix = query.toString() ? `?${query}` : ''
    return apiRequest(`/projects/${projectId}/tasks${suffix}`)
  },
  create: (projectId, payload) => apiRequest(`/projects/${projectId}/tasks`, {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
  update: (taskId, payload) => apiRequest(`/tasks/${taskId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  }),
  remove: (taskId) => apiRequest(`/tasks/${taskId}`, { method: 'DELETE' }),
}

export const dashboardApi = {
  stats: () => apiRequest('/dashboard/stats'),
}

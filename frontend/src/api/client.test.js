import test from 'node:test'
import assert from 'node:assert/strict'
import { apiRequest, dashboardApi, resolveApiBaseUrl, taskApi } from './client.js'

test('apiRequest includes JSON body and exposes response data', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (_url, options) => ({
    ok: true,
    headers: { get: () => 'application/json' },
    json: async () => ({ received: options.body }),
  })

  try {
    const result = await apiRequest('/test', { method: 'POST', body: JSON.stringify({ name: 'ARTH' }) })
    assert.deepEqual(result, { received: '{"name":"ARTH"}' })
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('apiRequest throws the backend detail message', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => ({
    ok: false,
    status: 403,
    headers: { get: () => 'application/json' },
    json: async () => ({ detail: 'Forbidden' }),
  })

  try {
    await assert.rejects(() => apiRequest('/forbidden'), (error) => error.status === 403 && error.message === 'Forbidden')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('taskApi.list adds non-empty filter and pagination parameters', async () => {
  const originalFetch = globalThis.fetch
  let requestedUrl = ''
  globalThis.fetch = async (url) => {
    requestedUrl = url
    return {
      ok: true,
      headers: { get: () => 'application/json' },
      json: async () => ({ items: [] }),
    }
  }

  try {
    await taskApi.list(7, { search: 'ARTH', status: 'Todo', priority: '', page: 2, page_size: 10 })
    assert.equal(requestedUrl, '/api/projects/7/tasks?search=ARTH&status=Todo&page=2&page_size=10')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('dashboardApi.stats returns backend statistics', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url) => {
    assert.equal(url, '/api/dashboard/stats')
    return {
      ok: true,
      headers: { get: () => 'application/json' },
      json: async () => ({
        total_projects: 4,
        active_projects: 2,
        total_tasks: 12,
        completed_tasks: 7,
        pending_tasks: 5,
      }),
    }
  }

  try {
    const stats = await dashboardApi.stats()
    assert.deepEqual(stats, {
      total_projects: 4,
      active_projects: 2,
      total_tasks: 12,
      completed_tasks: 7,
      pending_tasks: 5,
    })
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('dashboardApi.stats exposes API failures', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => ({
    ok: false,
    status: 503,
    headers: { get: () => 'application/json' },
    json: async () => ({ detail: 'Dashboard unavailable' }),
  })

  try {
    await assert.rejects(
      () => dashboardApi.stats(),
      (error) => error.status === 503 && error.message === 'Dashboard unavailable',
    )
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('taskApi.create and update send due-date values and null clearing', async () => {
  const originalFetch = globalThis.fetch
  const requests = []
  globalThis.fetch = async (url, options) => {
    requests.push({ url, body: options.body ? JSON.parse(options.body) : null })
    return {
      ok: true,
      headers: { get: () => 'application/json' },
      json: async () => ({ id: 12, due_date: requests.at(-1).body.due_date }),
    }
  }

  try {
    await taskApi.create(7, {
      title: 'Due date task',
      due_date: '2026-12-31T10:30:00.000Z',
    })
    await taskApi.update(12, { due_date: null })

    assert.equal(requests[0].url, '/api/projects/7/tasks')
    assert.equal(requests[0].body.due_date, '2026-12-31T10:30:00.000Z')
    assert.equal(requests[1].url, '/api/tasks/12')
    assert.equal(requests[1].body.due_date, null)
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('resolveApiBaseUrl uses Vite environment or local fallback', () => {
  assert.equal(
    resolveApiBaseUrl({ VITE_API_BASE_URL: 'https://api.example.com/api' }),
    'https://api.example.com/api',
  )
  assert.equal(resolveApiBaseUrl({}), '/api')
})

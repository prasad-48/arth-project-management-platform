import test from 'node:test'
import assert from 'node:assert/strict'
import { apiRequest, taskApi } from './client.js'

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

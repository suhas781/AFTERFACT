import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiFetch, formatApiError } from './client'

describe('apiFetch', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('returns JSON on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        text: async () => JSON.stringify({ events: [] }),
      }),
    )
    const data = await apiFetch<{ events: unknown[] }>('/api/v1/timeline')
    expect(data.events).toEqual([])
  })

  it('throws ApiError on failure', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        text: async () => JSON.stringify({ detail: 'decision not found' }),
      }),
    )
    await expect(apiFetch('/api/v1/decisions/x')).rejects.toBeInstanceOf(ApiError)
  })

  it('formats errors', () => {
    expect(formatApiError(new ApiError('nope', 400, 'bad'))).toBe('bad')
    expect(formatApiError(new Error('x'))).toBe('x')
  })
})

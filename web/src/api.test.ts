import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, fetchDashboard, fetchHealth, fetchPersonas, resetDemo, scorePayment, sendFeedback, TIMEOUT_MS, type ScoreRequest } from './api'

const fetchMock = vi.fn()
const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status })

beforeEach(() => vi.stubGlobal('fetch', fetchMock))
afterEach(() => {
  fetchMock.mockReset()
  vi.useRealTimers()
})

const request: ScoreRequest = {
  payer_id: 'p', payee_id: 'q', amount_inr: 5, request_type: 'pay',
  timestamp: '2026-12-23T19:00:00+05:30', active_call: false, call_minutes: 0, lang: 'en',
}

describe('API client', () => {
  it('posts feedback with the contract body', async () => {
    fetchMock.mockResolvedValue(reply(200, { status: 'ok' }))
    expect(await sendFeedback('id-1', 'cancelled')).toBe('ok')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toMatch(/\/v1\/feedback$/)
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ request_id: 'id-1', outcome: 'cancelled' })
  })

  it.each([[404, 'not_found'], [409, 'conflict']])('turns feedback status %i into %s', async (status, result) => {
    fetchMock.mockResolvedValue(reply(status, { detail: 'x' }))
    expect(await sendFeedback('id-1', 'continued')).toBe(result)
  })

  it('passes already_recorded through', async () => {
    fetchMock.mockResolvedValue(reply(200, { status: 'already_recorded' }))
    expect(await sendFeedback('id-1', 'continued')).toBe('already_recorded')
  })

  it.each([
    ['a network failure', () => fetchMock.mockRejectedValue(new TypeError('Failed to fetch')), 'unreachable'],
    ['a server error', () => fetchMock.mockResolvedValue(reply(503)), 'unreachable'],
    ['a validation error', () => fetchMock.mockResolvedValue(reply(422)), 'rejected'],
    ['an unreadable reply', () => fetchMock.mockResolvedValue(new Response('<html>')), 'unreachable'],
  ])('classifies %s', async (_, arrange, kind) => {
    arrange()
    const error = await scorePayment(request).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).kind).toBe(kind)
  })

  it.each([
    ['personas', 6000, () => fetchPersonas()],
    ['score', 6000, () => scorePayment(request)],
    ['feedback', 6000, () => sendFeedback('id-1', 'cancelled')],
    ['health', 240_000, () => fetchHealth()],
  ] as [string, number, () => Promise<unknown>][])('gives up on %s after %i ms, not before', async (_name, limit, send) => {
    vi.useFakeTimers()
    expect(TIMEOUT_MS).toBe(6000)
    fetchMock.mockImplementation((_, init: RequestInit) => new Promise((_, reject) => {
      init.signal!.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
    }))
    let failure: unknown
    const pending = send().catch((e: unknown) => (failure = e))
    await vi.advanceTimersByTimeAsync(limit - 1)
    expect(failure).toBeUndefined()
    await vi.advanceTimersByTimeAsync(1)
    await pending
    expect((failure as ApiError).kind).toBe('unreachable')
  })

  it('checks health with a plain GET', async () => {
    fetchMock.mockResolvedValue(reply(200, { status: 'ok', scorer: 'stub' }))
    expect(await fetchHealth()).toBe('stub') // the only extra thing read from health
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/v1\/health$/)
    expect(fetchMock.mock.calls[0][1].method).toBe('GET')
    expect(fetchMock.mock.calls[0][1].body).toBeUndefined()
  })

  it('builds the dashboard from the contract endpoints and drops the payee kind', async () => {
    const summary = { payments_scored: 1 }
    const replies: Record<string, unknown> = {
      '/v1/dashboard/summary?window_hours=24': summary,
      '/v1/dashboard/holds?limit=50': { holds: [] },
      '/v1/dashboard/payees/flagged': { payees: [] },
      '/v1/demo/personas': { personas: [{ payer_id: 'p', name: 'A', payees: [{ payee_id: 'q', label: 'Q', kind: 'mule' }] }] },
    }
    fetchMock.mockImplementation(async (url: string) => reply(200, replies[url.slice(url.indexOf('/v1'))]))
    expect(await fetchDashboard()).toEqual({ summary, holds: [], payees: [], labels: { q: 'Q' } })
  })

  it('resets with a POST and no body', async () => {
    fetchMock.mockResolvedValue(reply(200, { status: 'ok' }))
    await resetDemo()
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: 'POST' })
    expect(fetchMock.mock.calls[0][1].body).toBeUndefined()
  })

  it('never logs request payloads', async () => {
    const spies = (['log', 'info', 'warn', 'error', 'debug'] as const).map((m) => vi.spyOn(console, m))
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    await scorePayment(request).catch(() => undefined)
    for (const spy of spies) expect(spy).not.toHaveBeenCalled()
  })
})

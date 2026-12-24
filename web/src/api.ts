// Types copied from docs/API_CONTRACT.md (contract v1.2). Request payloads are never logged.

export type Lang = 'en' | 'hi' | 'te'
export type Tier = 'allow' | 'nudge' | 'hold' | 'block'
export type RequestType = 'pay' | 'pull' | 'link' | 'qr'
export type Outcome = 'cancelled' | 'continued' | 'reported'

export interface Payee {
  payee_id: string
  label: string
  kind: 'honest' | 'new' | 'mule'
}

export interface Persona {
  payer_id: string
  name: string
  payees: Payee[]
}

export interface ScoreRequest {
  payer_id: string
  payee_id: string
  amount_inr: number
  request_type: RequestType
  timestamp: string
  active_call: boolean
  call_minutes: number
  lang: Lang
}

export interface ScoreResponse {
  request_id: string
  risk: number
  tier: Tier
  hold_seconds: number
  reasons: { code: string; text: string }[]
  safe_action: 'proceed' | 'cancel' | 'call_bank'
  latency_ms: number
}

export interface Summary {
  payments_scored: number
  tiers: Record<Tier, number>
  cancelled: number
  continued: number
  reported: number
  avg_latency_ms: number
  p95_latency_ms: number
}

export interface Hold {
  request_id: string
  timestamp: string
  payer_id: string
  payee_id: string
  amount_inr: number
  risk: number
  tier: 'hold' | 'block'
  reason_codes: string[]
  outcome: null | 'cancelled' | 'continued'
  reported: boolean
}

export interface FlaggedPayee {
  payee_id: string
  reports_30d: number
  risk_band: 0 | 1 | 2 | 3
  confirmed_scam: boolean
}

export interface Dashboard {
  summary: Summary
  holds: Hold[]
  payees: FlaggedPayee[]
  labels: Record<string, string>
}

/** not_found is a 404 and conflict is a 409: expected answers, not failures. */
export type FeedbackResult = 'ok' | 'already_recorded' | 'not_found' | 'conflict'

export class ApiError extends Error {
  constructor(public kind: 'unreachable' | 'rejected', public status?: number) {
    super(kind)
  }
}

export const TIMEOUT_MS = 6000
export const WAKE_TIMEOUT_MS = 240_000 // health only: a sleeping server also has to load the model
const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '')

async function call<T>(
  path: string,
  body?: unknown,
  { method = body ? 'POST' : 'GET', timeout = TIMEOUT_MS } = {},
): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  try {
    const response = await fetch(BASE + path, {
      method,
      signal: controller.signal,
      ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}),
    })
    if (!response.ok) {
      throw new ApiError(response.status >= 500 ? 'unreachable' : 'rejected', response.status)
    }
    return (await response.json()) as T
  } catch (error) {
    // Network failure, timeout or an unreadable reply all mean the service cannot be used.
    throw error instanceof ApiError ? error : new ApiError('unreachable')
  } finally {
    clearTimeout(timer)
  }
}

/** Returns the scorer name. The contract makes it an optional field, so it can be missing. */
export const fetchHealth = async (timeout = WAKE_TIMEOUT_MS): Promise<string | void> =>
  (await call<{ status: string; scorer?: string }>('/v1/health', undefined, { timeout })).scorer

export const fetchPersonas = async () =>
  (await call<{ personas: Persona[] }>('/v1/demo/personas')).personas

export const scorePayment = (request: ScoreRequest) => call<ScoreResponse>('/v1/score', request)

export async function sendFeedback(request_id: string, outcome: Outcome): Promise<FeedbackResult> {
  try {
    return (await call<{ status: 'ok' | 'already_recorded' }>('/v1/feedback', { request_id, outcome })).status
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return 'not_found'
    if (error instanceof ApiError && error.status === 409) return 'conflict'
    throw error
  }
}

export const resetDemo = () => call<{ status: 'ok' }>('/v1/demo/reset', undefined, { method: 'POST' })

/** The dashboard endpoints return only payee ids, so the labels come from the persona list. */
export async function fetchDashboard(): Promise<Dashboard> {
  const [summary, { holds }, { payees }, personas] = await Promise.all([
    call<Summary>('/v1/dashboard/summary?window_hours=24'),
    call<{ holds: Hold[] }>('/v1/dashboard/holds?limit=50'),
    call<{ payees: FlaggedPayee[] }>('/v1/dashboard/payees/flagged'),
    fetchPersonas(),
  ])
  const labels = Object.fromEntries(personas.flatMap((p) => p.payees.map((q) => [q.payee_id, q.label])))
  return { summary, holds, payees, labels }
}

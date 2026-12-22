import type { Payee, Persona, RequestType, Tier } from './api'

export interface Form {
  payeeId: string
  amount: string
  requestType: RequestType
  onCall: boolean
  callMinutes: string
}

export const REQUEST_TYPES: RequestType[] = ['pay', 'pull', 'link', 'qr']

export const emptyForm = (persona: Persona): Form => ({
  payeeId: persona.payees[0]?.payee_id ?? '',
  amount: '',
  requestType: 'pay',
  onCall: false,
  callMinutes: '10',
})

/** A positive rupee amount with at most two decimals, or null. */
export function parseAmount(text: string): number | null {
  const clean = text.trim()
  const value = /^\d{1,12}(\.\d{1,2})?$/.test(clean) ? Number(clean) : 0
  return value > 0 ? value : null
}

/** Whole or part minutes from 0 to 60, or null. */
export function parseMinutes(text: string): number | null {
  const clean = text.trim()
  const value = /^\d{1,2}(\.\d+)?$/.test(clean) ? Number(clean) : NaN
  return value <= 60 ? value : null
}

/** The current time written with the Indian offset, for example 2026-12-23T19:05:00+05:30. */
export const istTimestamp = (now = Date.now()) =>
  new Date(now + 5.5 * 3600_000).toISOString().slice(0, 19) + '+05:30'

export const rupees = (amount: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2, minimumFractionDigits: 0 }).format(amount)

export type ResultScreen = 'pin' | 'pin-with-nudge' | 'hold' | 'block'

const SCREEN: Record<Tier, ResultScreen> = {
  allow: 'pin',
  nudge: 'pin-with-nudge',
  hold: 'hold',
  block: 'block',
}

/** An unknown tier is treated as a hold, never as an allowed payment. */
export const screenForTier = (tier: Tier): ResultScreen => SCREEN[tier] ?? 'hold'

// Typical amounts for each persona's first sample payee in api/seed/demo_seed.json.
const TYPICAL_AMOUNT: Record<string, string> = {
  payer_demo_1: '700',
  payer_demo_2: '85',
  payer_demo_3: '5500',
  payer_demo_4: '475',
  payer_demo_5: '500',
  payer_demo_6: '195',
}

export type Shortcut = 'honest' | 'pull' | 'impersonation' | 'reported'
export const SHORTCUTS: Shortcut[] = ['honest', 'pull', 'impersonation', 'reported']

export function shortcutForm(shortcut: Shortcut, persona: Persona): Form {
  const pick = (kind: Payee['kind']) => persona.payees.find((p) => p.kind === kind)?.payee_id ?? ''
  const base = emptyForm(persona)
  switch (shortcut) {
    case 'honest':
      return { ...base, payeeId: pick('honest'), amount: TYPICAL_AMOUNT[persona.payer_id] ?? '100' }
    case 'pull':
      return { ...base, payeeId: pick('new'), amount: '25000', requestType: 'pull' }
    case 'impersonation':
      return { ...base, payeeId: pick('new'), amount: '49000', onCall: true, callMinutes: '15' }
    case 'reported':
      return { ...base, payeeId: pick('mule'), amount: '2000' }
  }
}

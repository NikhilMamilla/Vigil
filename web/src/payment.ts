import type { Persona, RequestType, Tier } from './api'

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

/** The UPI limit for one person-to-person payment, in rupees. */
const UPI_LIMIT = 100_000

/**
 * A positive rupee amount with at most two decimals, or null. Commas may group digits the Indian
 * way (1,00,000) or in thousands (100,000). "1,5" is refused, because it could mean 1.5 or 15.
 */
export function parseAmount(text: string): number | null {
  const clean = text.trim()
  const value = /^(\d{1,12}|\d{1,3}(,\d{2,3}){0,4},\d{3})(\.\d{1,2})?$/.test(clean) ? Number(clean.replaceAll(',', '')) : 0
  return value > 0 ? value : null
}

/** The message for an amount that cannot be sent, or null when it is fine. */
export function amountProblem(text: string): 'amountError' | 'amountLimit' | null {
  const value = parseAmount(text)
  if (value === null) return 'amountError'
  return value > UPI_LIMIT ? 'amountLimit' : null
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

/** An API timestamp shown in Indian time, for example "24 Dec 2026, 07:05 pm IST". */
export const istTime = (iso: string) =>
  new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata' }).format(new Date(iso)) + ' IST'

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

// Payee ids and amounts from api/seed/demo_seed.json. Shortcuts never depend on a payee's label.
const NEW_PAYEE = 'payee_new_1'
const REPORTED_PAYEE = 'payee_mule_1'
const USUAL_PAYMENT: Record<string, { payeeId: string; amount: string }> = {
  payer_demo_1: { payeeId: 'payee_grocer_1', amount: '700' },
  payer_demo_2: { payeeId: 'payee_canteen_1', amount: '85' },
  payer_demo_3: { payeeId: 'payee_wholesale_1', amount: '5500' },
  payer_demo_4: { payeeId: 'payee_pharmacy_1', amount: '475' },
  payer_demo_5: { payeeId: 'payee_metro_1', amount: '500' },
  payer_demo_6: { payeeId: 'payee_books_1', amount: '195' },
}

export type Shortcut = 'honest' | 'pull' | 'impersonation' | 'reported'
export const SHORTCUTS: Shortcut[] = ['honest', 'pull', 'impersonation', 'reported']

export function shortcutForm(shortcut: Shortcut, persona: Persona): Form {
  const base = emptyForm(persona)
  switch (shortcut) {
    case 'honest':
      return { ...base, ...USUAL_PAYMENT[persona.payer_id] }
    case 'pull':
      return { ...base, payeeId: NEW_PAYEE, amount: '25000', requestType: 'pull' }
    case 'impersonation':
      return { ...base, payeeId: NEW_PAYEE, amount: '49000', onCall: true, callMinutes: '15' }
    case 'reported':
      return { ...base, payeeId: REPORTED_PAYEE, amount: '2000' }
  }
}

import { describe, expect, it } from 'vitest'
import type { Persona, Tier } from './api'
import { LANGUAGES, STRINGS, translate, type Key } from './i18n'
import { istTimestamp, parseAmount, parseMinutes, screenForTier, shortcutForm } from './payment'

const persona: Persona = {
  payer_id: 'payer_demo_1', name: 'Asha',
  payees: [
    { payee_id: 'payee_grocer_1', label: 'Shop', kind: 'honest' },
    { payee_id: 'payee_new_1', label: 'New contact', kind: 'new' },
    { payee_id: 'payee_mule_1', label: 'Any name at all', kind: 'mule' },
  ],
}

describe('payment rules', () => {
  it.each([
    ['allow', 'pin'], ['nudge', 'pin-with-nudge'], ['hold', 'hold'], ['block', 'block'],
  ] as const)('maps tier %s to screen %s', (tier, screen) => expect(screenForTier(tier)).toBe(screen))

  it('treats an unknown tier as a hold', () => expect(screenForTier('later' as Tier)).toBe('hold'))

  it.each([['1', 1], [' 25000 ', 25000], ['99.50', 99.5], ['0.01', 0.01]])('accepts amount "%s"', (text, value) =>
    expect(parseAmount(text)).toBe(value))

  it.each(['', '0', '0.00', '-5', '1e5', '10.999', '1,000', 'abc', 'Infinity'])('rejects amount "%s"', (text) =>
    expect(parseAmount(text)).toBeNull())

  it.each([['0', 0], ['60', 60], ['61', null], ['60.5', null], ['-1', null], ['', null]])('reads minutes "%s"', (text, value) =>
    expect(parseMinutes(text)).toBe(value))

  it('writes the same instant with the Indian offset', () => {
    const now = Date.UTC(2026, 11, 22, 20, 15, 30)
    expect(istTimestamp(now)).toBe('2026-12-23T01:45:30+05:30')
    expect(Date.parse(istTimestamp(now))).toBe(now)
  })

  it('fills the four demo shortcuts by payee id', () => {
    expect(shortcutForm('honest', persona)).toMatchObject({ payeeId: 'payee_grocer_1', amount: '700', requestType: 'pay', onCall: false })
    expect(shortcutForm('pull', persona)).toMatchObject({ payeeId: 'payee_new_1', requestType: 'pull', onCall: false })
    expect(Number(shortcutForm('pull', persona).amount)).toBeGreaterThan(10000)
    expect(shortcutForm('impersonation', persona)).toMatchObject({ payeeId: 'payee_new_1', requestType: 'pay', onCall: true })
    expect(shortcutForm('reported', persona)).toMatchObject({ payeeId: 'payee_mule_1' })
  })
})

describe('translations', () => {
  const keys = Object.keys(STRINGS.en) as Key[]

  it('has the same keys everywhere, and full English and Hindi', () => {
    for (const { code } of LANGUAGES) expect(Object.keys(STRINGS[code]).sort()).toEqual([...keys].sort())
    for (const key of keys) {
      expect(STRINGS.en[key]).not.toBe('')
      expect(STRINGS.hi[key]).not.toBe('')
    }
  })

  it('keeps the same placeholders in Hindi', () => {
    const names = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const key of keys) expect(names(STRINGS.hi[key])).toEqual(names(STRINGS.en[key]))
  })

  it('falls back to English for an empty Telugu key only', () => {
    expect(translate('te', 'cancelPayment')).toBe('Cancel payment')
    const original = STRINGS.te.cancelPayment
    STRINGS.te.cancelPayment = 'filled'
    expect(translate('te', 'cancelPayment')).toBe('filled')
    STRINGS.te.cancelPayment = original
  })
})

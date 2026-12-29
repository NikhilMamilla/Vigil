import { describe, expect, it } from 'vitest'
import contract from '../../contracts/reason_codes.json'
import type { Persona, Tier } from './api'
import { LANGUAGES, STRINGS, translate, type Key } from './i18n'
import { amountProblem, istTimestamp, parseAmount, parseMinutes, screenForTier, shortcutForm } from './payment'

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

  it.each([['1', 1], [' 25000 ', 25000], ['99.50', 99.5], ['0.01', 0.01],
    ['10,000', 10000], ['1,00,000', 100000], ['100,000', 100000], [' 12,34,567.50 ', 1234567.5]])('accepts amount "%s"', (text, value) =>
    expect(parseAmount(text)).toBe(value))

  it.each(['', '0', '0.00', '-5', '1e5', '10.999', '1,5', '1,00', ',100', '1,,000', '1000,', '1,000,00', '1,000.5,0', 'abc', 'Infinity'])('rejects amount "%s"', (text) =>
    expect(parseAmount(text)).toBeNull())

  it.each([
    ['1,00,000', null], ['100000.00', null], ['1,00,000.01', 'amountLimit'], ['1,00,001', 'amountLimit'], ['200000', 'amountLimit'],
    ['0', 'amountError'], ['', 'amountError'], ['1,5', 'amountError'],
  ])('checks amount "%s" against the UPI limit', (text, problem) => expect(amountProblem(text)).toBe(problem))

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

  it('has the same keys everywhere, and no empty string', () => {
    for (const { code } of LANGUAGES) expect(Object.keys(STRINGS[code]).sort()).toEqual([...keys].sort())
    for (const key of keys) {
      for (const { code } of LANGUAGES) expect(STRINGS[code][key], `${code}.${key}`).not.toBe('')
    }
  })

  it('keeps the same placeholders in Hindi and Telugu', () => {
    const names = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const key of keys)
      for (const lang of ['hi', 'te'] as const) expect(names(STRINGS[lang][key]), `${lang}.${key}`).toEqual(names(STRINGS.en[key]))
  })

  it('falls back to English for an empty key only', () => {
    const original = STRINGS.te.cancelPayment
    expect(translate('te', 'cancelPayment')).toBe(original)
    STRINGS.te.cancelPayment = ''
    expect(translate('te', 'cancelPayment')).toBe('Cancel payment')
    STRINGS.te.cancelPayment = original
  })

  it('has every reason in every language', () => {
    for (const reason of contract.codes)
      for (const { code } of LANGUAGES) expect(reason[code], `${reason.code}.${code}`).not.toBe('')
  })
})

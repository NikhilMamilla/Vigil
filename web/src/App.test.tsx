import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from './api'
import { App } from './App'
import en from './i18n/en.json'
import hi from './i18n/hi.json'
import te from './i18n/te.json'

vi.mock('./api', async (original) => ({
  ...(await original<typeof api>()),
  fetchHealth: vi.fn(),
  fetchPersonas: vi.fn(),
  scorePayment: vi.fn(),
  sendFeedback: vi.fn(),
  resetDemo: vi.fn(),
  fetchDashboard: vi.fn(),
}))
const mocked = vi.mocked(api)

const PERSONA: api.Persona = {
  payer_id: 'payer_demo_1', name: 'Asha',
  payees: [
    { payee_id: 'payee_grocer_1', label: 'Fresh Basket Grocers', kind: 'honest' },
    { payee_id: 'payee_new_1', label: 'New contact', kind: 'new' },
    { payee_id: 'payee_mule_1', label: 'Quick Refund Desk', kind: 'mule' },
  ],
}

const result = (tier: api.Tier, reasons = ['Reason one', 'Reason two', 'Reason three']): api.ScoreResponse => ({
  request_id: 'req-1', risk: 0.5, tier, hold_seconds: tier === 'hold' ? 60 : 0,
  reasons: reasons.map((text, i) => ({ code: `R0${i + 1}`, text })), safe_action: 'cancel', latency_ms: 5,
})

const unreachable = () => new api.ApiError('unreachable')
const button = (name: string) => screen.getByRole<HTMLButtonElement>('button', { name })
const maybeButton = (name: string) => screen.queryByRole('button', { name })
const heading = () => screen.getByRole('heading', { level: 1 })
const click = (name: string) => act(async () => void fireEvent.click(button(name)))
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const outcomes = () => mocked.sendFeedback.mock.calls

async function openPay() {
  await act(async () => void render(<App />))
  await click('Asha')
}

async function payTo(score: api.ScoreResponse) {
  mocked.scorePayment.mockResolvedValue(score)
  await openPay()
  type(en.amount, '700')
  await click(en.payButton)
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.resetAllMocks()
  localStorage.clear()
  window.history.replaceState(null, '', '/')
  mocked.fetchHealth.mockResolvedValue()
  mocked.fetchPersonas.mockResolvedValue([PERSONA])
  mocked.sendFeedback.mockResolvedValue('ok')
  mocked.resetDemo.mockResolvedValue({ status: 'ok' })
})
afterEach(() => vi.useRealTimers())

describe('pay form', () => {
  it('sends the contract request', async () => {
    mocked.scorePayment.mockResolvedValue(result('allow', []))
    await openPay()
    fireEvent.click(screen.getByRole('radio', { name: /New contact/ }))
    type(en.amount, '25000')
    fireEvent.click(screen.getByRole('radio', { name: en.type_pull }))
    fireEvent.click(screen.getByRole('switch', { name: en.callSwitch }))
    type(en.callMinutes, '12')
    await click(en.payButton)
    expect(mocked.scorePayment).toHaveBeenCalledExactlyOnceWith({
      payer_id: 'payer_demo_1', payee_id: 'payee_new_1', amount_inr: 25000, request_type: 'pull',
      timestamp: expect.stringMatching(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+05:30$/),
      active_call: true, call_minutes: 12, lang: 'en',
    })
  })

  it('shows only payee labels in the picker, and kinds only in the demo drawer', async () => {
    await openPay()
    const picker = screen.getByRole('group', { name: en.payee })
    expect(within(picker).getAllByRole('radio').map((r) => r.closest('label')!.textContent))
      .toEqual(PERSONA.payees.map((p) => p.label))
    const drawer = screen.getByText(en.shortcutsTitle).closest('details')!
    expect(drawer.open).toBe(false)
    expect(within(drawer).getByText(en.shortcutsHelp).textContent).toMatch(/demo tooling/i)
    for (const { kind } of PERSONA.payees) {
      expect(screen.getAllByText(kind)).toHaveLength(1)
      expect(drawer.contains(screen.getByText(kind))).toBe(true)
    }
  })

  it('blocks a bad amount, explains it and focuses the field', async () => {
    await openPay()
    type(en.amount, '0')
    await click(en.payButton)
    expect(mocked.scorePayment).not.toHaveBeenCalled()
    expect(screen.getByText(en.amountError)).toBeTruthy()
    expect(document.activeElement).toBe(screen.getByLabelText(en.amount))
  })

  it('sends an amount typed with commas as a plain number', async () => {
    mocked.scorePayment.mockResolvedValue(result('allow', []))
    await openPay()
    type(en.amount, '10,000')
    await click(en.payButton)
    expect(mocked.scorePayment.mock.calls[0][0].amount_inr).toBe(10000)
  })

  it.each([['en', en], ['hi', hi], ['te', te]] as const)('stops an amount over the UPI limit in %s', async (lang, strings) => {
    mocked.scorePayment.mockResolvedValue(result('allow', []))
    await openPay()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: lang } })
    type(strings.amount, '1,00,001')
    await click(strings.payButton)
    expect(screen.getByText(strings.amountLimit)).toBeTruthy()
    expect(document.activeElement).toBe(screen.getByLabelText(strings.amount))
    expect(mocked.scorePayment).not.toHaveBeenCalled()
    type(strings.amount, '1,00,000')
    expect(screen.queryByText(strings.amountLimit)).toBeNull()
    await click(strings.payButton)
    expect(mocked.scorePayment.mock.calls[0][0].amount_inr).toBe(100000)
  })

  it('checks minutes only while the call simulation is on', async () => {
    mocked.scorePayment.mockResolvedValue(result('allow', []))
    await openPay()
    type(en.amount, '700')
    const onCall = () => screen.getByRole('switch', { name: en.callSwitch })
    fireEvent.click(onCall())
    type(en.callMinutes, '61')
    await click(en.payButton)
    expect(screen.getByText(en.minutesError)).toBeTruthy()
    expect(mocked.scorePayment).not.toHaveBeenCalled()
    fireEvent.click(onCall())
    await click(en.payButton)
    expect(mocked.scorePayment.mock.calls[0][0]).toMatchObject({ active_call: false, call_minutes: 0 })
  })

  it('shows a loading state while scoring and prevents a second submit', async () => {
    mocked.scorePayment.mockReturnValue(new Promise(() => undefined))
    await openPay()
    type(en.amount, '700')
    await click(en.payButton)
    expect(button(en.checking).disabled).toBe(true)
  })

  it('shows a friendly notice when the API rejects the details', async () => {
    mocked.scorePayment.mockRejectedValue(new api.ApiError('rejected', 422))
    await openPay()
    type(en.amount, '700')
    await click(en.payButton)
    expect(screen.getByText(en.rejected)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/422|rejected\b/)
  })

  it('fills the form from a shortcut without submitting, and resets demo data', async () => {
    await openPay()
    fireEvent.click(screen.getByText(en.shortcutsTitle))
    await click(en.shortcut_impersonation)
    expect(screen.getByLabelText<HTMLInputElement>(en.amount).value).toBe('49000')
    expect(screen.getByRole<HTMLInputElement>('switch').checked).toBe(true)
    expect(mocked.scorePayment).not.toHaveBeenCalled()
    await click(en.resetDemo)
    expect(mocked.resetDemo).toHaveBeenCalledOnce()
    expect(screen.getByText(en.resetDone)).toBeTruthy()
  })
})

describe('neutral wording', () => {
  const BANNED = /mule|scam|fraud|report|risk|honest|suspicious|धोखा|ठग|शिकायत|जोखिम|ईमानदार|संदिग्ध|మోస|ఫిర్యాదు|నకిలీ|రిస్క్|అనుమానాస్పద/i

  it.each([['en', en], ['hi', hi], ['te', te]] as const)('shows no telling words on the Pay screen in %s', async (lang, strings) => {
    mocked.scorePayment.mockRejectedValue(new api.ApiError('rejected', 422))
    await openPay()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: lang } })
    const visible = () => {
      const page = document.body.cloneNode(true) as HTMLElement
      const drawer = page.querySelector('details')!
      expect(drawer.textContent).toMatch(BANNED) // control: the scan does find these words
      drawer.remove()
      return page.textContent
    }
    fireEvent.click(screen.getByRole('switch'))
    type(strings.callMinutes, '99')
    await click(strings.payButton)
    expect(visible()).toContain(strings.amountError)
    expect(visible()).toContain(strings.minutesError)
    expect(visible()).not.toMatch(BANNED)
    type(strings.callMinutes, '5')
    type(strings.amount, '700')
    await click(strings.payButton)
    expect(visible()).toContain(strings.rejected)
    expect(visible()).not.toMatch(BANNED)
    for (const text of [strings.checking, strings.resetDone, strings.amountLimit]) expect(text).not.toMatch(BANNED)
  })
})

describe('waking the service', () => {
  const never = (timeout = 240_000) =>
    new Promise<void>((_, reject) => setTimeout(() => reject(unreachable()), timeout))
  const start = () => act(async () => void render(<App />))
  const setVisibility = (state: DocumentVisibilityState) => {
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state)
    fireEvent(document, new Event('visibilitychange'))
  }
  afterEach(() => void vi.restoreAllMocks())

  it('shows the wake screen while health is pending, then the personas', async () => {
    let wake!: () => void
    mocked.fetchHealth.mockReturnValue(new Promise((resolve) => (wake = resolve)))
    await start()
    expect(heading().textContent).toBe('Waking the Vigil service')
    expect(screen.getByText('The demo server sleeps when idle. This can take a few minutes.')).toBeTruthy()
    expect(document.activeElement).toBe(heading())
    await pass(40_000)
    expect(heading().textContent).toBe(en.wakeTitle)
    expect(mocked.fetchPersonas).not.toHaveBeenCalled()
    await act(async () => wake())
    expect(heading().textContent).toBe(en.personaTitle)
  })

  it('counts every second but announces every 10', async () => {
    mocked.fetchHealth.mockImplementation(never)
    await start()
    const spoken = screen.getByTestId('elapsed-spoken')
    expect(spoken.getAttribute('aria-live')).toBe('polite')
    const heard = new Set<string>()
    const seen = new Set<string>()
    for (let i = 0; i < 35; i++) {
      heard.add(spoken.textContent!)
      seen.add(screen.getByTestId('elapsed').textContent!)
      await pass(1_000)
    }
    expect([...heard]).toEqual(['', '10 seconds so far', '20 seconds so far', '30 seconds so far'])
    expect(seen.size).toBe(35)
  })

  it.each([
    ['never answers', never],
    ['refuses at once', () => Promise.reject(unreachable())],
  ])('gives up after 240 seconds when the server %s', async (_, health) => {
    mocked.fetchHealth.mockImplementation(health)
    await start()
    await pass(239_000)
    expect(heading().textContent).toBe(en.wakeTitle)
    await pass(1_000)
    expect(heading().textContent).toBe(en.unreachableTitle)
  })

  it('keeps trying when the first answers are quick failures', async () => {
    mocked.fetchHealth.mockRejectedValueOnce(unreachable()).mockRejectedValueOnce(unreachable())
    await start()
    expect(heading().textContent).toBe(en.wakeTitle)
    await pass(6_000)
    expect(heading().textContent).toBe(en.personaTitle)
  })

  it('Retry starts the wake flow again from zero', async () => {
    mocked.fetchHealth.mockImplementation(never)
    await start()
    await pass(240_000)
    await click(en.retry)
    expect(heading().textContent).toBe(en.wakeTitle)
    expect(screen.getByTestId('elapsed').textContent).toBe('0 seconds so far')
    await pass(239_000)
    expect(heading().textContent).toBe(en.wakeTitle)
    await pass(1_000)
    expect(heading().textContent).toBe(en.unreachableTitle)
  })

  it('wakes the service before repeating an action that failed', async () => {
    mocked.scorePayment.mockRejectedValueOnce(unreachable()).mockResolvedValueOnce(result('hold'))
    await openPay()
    type(en.amount, '700')
    await click(en.payButton)
    mocked.fetchHealth.mockImplementation(() => new Promise((resolve) => setTimeout(resolve, 20_000)))
    await click(en.retry)
    expect(heading().textContent).toBe(en.wakeTitle)
    expect(mocked.scorePayment).toHaveBeenCalledTimes(1)
    await pass(20_000)
    expect(heading().textContent).toBe(en.holdTitle)
    expect(screen.getByTestId('countdown').textContent).toBe('60 seconds left')
  })

  it('does not mention the stub scorer', async () => {
    await start()
    expect(document.body.textContent).not.toMatch(/stub/i)
  })

  it('keeps the server awake every 10 minutes, only while the tab is visible', async () => {
    const minutes = (n: number) => pass(n * 60_000)
    setVisibility('visible')
    await openPay()
    mocked.fetchHealth.mockClear()
    await minutes(9)
    expect(mocked.fetchHealth).not.toHaveBeenCalled()
    await minutes(1)
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(1)
    await minutes(10)
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(2)
    setVisibility('hidden')
    await minutes(60)
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(2)
    setVisibility('visible')
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(3)
  })

  it('is not postponed by frequent tab switching', async () => {
    setVisibility('visible')
    await openPay()
    mocked.fetchHealth.mockClear()
    for (let i = 0; i < 10; i++) {
      setVisibility('hidden')
      await pass(30_000)
      setVisibility('visible')
      await pass(30_000)
    }
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(1)
  })

  it('sends no keep-alive before the service is awake, and ignores a failed one', async () => {
    setVisibility('visible')
    mocked.fetchHealth.mockImplementation(never)
    await start()
    await pass(240_000)
    mocked.fetchHealth.mockClear()
    await pass(30 * 60_000)
    expect(mocked.fetchHealth).not.toHaveBeenCalled()
    mocked.fetchHealth.mockResolvedValueOnce()
    await click(en.retry)
    expect(heading().textContent).toBe(en.personaTitle)
    mocked.fetchHealth.mockClear()
    mocked.fetchHealth.mockRejectedValue(unreachable())
    await pass(10 * 60_000)
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(1)
    expect(heading().textContent).toBe(en.personaTitle)
  })
})

describe('allow and nudge', () => {
  it('allow goes straight to the simulated PIN step and records continued', async () => {
    await payTo(result('allow', []))
    expect(heading().textContent).toBe(en.pinTitle)
    expect(screen.getByText(en.pinNote)).toBeTruthy()
    expect(document.querySelectorAll('main input')).toHaveLength(0)
    expect(outcomes()).toEqual([])
    await click(en.confirmPayment)
    expect(outcomes()).toEqual([['req-1', 'continued']])
    expect(heading().textContent).toBe(en.done_success_title)
  })

  it('nudge shows one reason and waits for Continue', async () => {
    await payTo(result('nudge'))
    expect(screen.getByText('Reason one')).toBeTruthy()
    expect(screen.queryByText('Reason two')).toBeNull()
    expect(document.activeElement?.textContent).toContain('Reason one')
    expect(button(en.confirmPayment).disabled).toBe(true)
    await click(en.continue)
    expect(button(en.confirmPayment).disabled).toBe(false)
    await click(en.confirmPayment)
    expect(outcomes()).toEqual([['req-1', 'continued']])
  })

  it('nudge can be cancelled', async () => {
    await payTo(result('nudge'))
    await click(en.cancelPayment)
    expect(outcomes()).toEqual([['req-1', 'cancelled']])
    expect(heading().textContent).toBe(en.done_cancelled_title)
  })
})

describe('hold', () => {
  it('shows the tier, three reasons and moves focus to the heading', async () => {
    await payTo(result('hold'))
    expect(screen.getByText(en.tier_hold)).toBeTruthy()
    expect(within(screen.getByRole('list')).getAllByRole('listitem').map((li) => li.textContent))
      .toEqual(['Reason one', 'Reason two', 'Reason three'])
    expect(document.activeElement).toBe(heading())
  })

  it('keeps Continue anyway disabled until the countdown ends', async () => {
    await payTo(result('hold'))
    expect(button(en.continueAnyway).disabled).toBe(true)
    await pass(59_000)
    expect(button(en.continueAnyway).disabled).toBe(true)
    fireEvent.click(button(en.continueAnyway))
    expect(heading().textContent).toBe(en.holdTitle)
    await pass(1_000)
    expect(button(en.continueAnyway).disabled).toBe(false)
  })

  it('uses hold_seconds from the API', async () => {
    await payTo({ ...result('hold'), hold_seconds: 5 })
    await pass(4_000)
    expect(button(en.continueAnyway).disabled).toBe(true)
    await pass(1_000)
    expect(button(en.continueAnyway).disabled).toBe(false)
  })

  it('announces every 10 seconds, not every second', async () => {
    await payTo(result('hold'))
    const spoken = screen.getByTestId('countdown-spoken')
    expect(spoken.getAttribute('aria-live')).toBe('polite')
    const heard = new Set<string>()
    const seen = new Set<string>()
    for (let i = 0; i <= 60; i++) {
      heard.add(spoken.textContent!)
      seen.add(screen.getByTestId('countdown').textContent!)
      await pass(1_000)
    }
    expect([...heard]).toEqual([...[60, 50, 40, 30, 20, 10].map((n) => `${n} seconds left`), en.waitOver])
    expect(seen.size).toBe(61)
  })

  it('records continued once, when the payment is confirmed', async () => {
    await payTo(result('hold'))
    await pass(60_000)
    await click(en.continueAnyway)
    expect(heading().textContent).toBe(en.pinTitle)
    expect(outcomes()).toEqual([])
    await click(en.confirmPayment)
    expect(outcomes()).toEqual([['req-1', 'continued']])
  })
})

describe('block', () => {
  it('has no way to proceed, even after a long wait', async () => {
    await payTo(result('block'))
    expect(screen.getByText(en.tier_block)).toBeTruthy()
    expect(screen.getByText(en.callBank)).toBeTruthy()
    expect(document.activeElement).toBe(heading())
    await pass(600_000)
    const main = within(screen.getByRole('main'))
    expect(main.getAllByRole('button').map((b) => b.textContent)).toEqual([en.cancelPayment, en.reportPayee])
    expect(main.queryAllByRole('link')).toHaveLength(0)
    expect(maybeButton(en.continueAnyway)).toBeNull()
  })
})

describe('feedback', () => {
  it.each(['hold', 'block'] as const)('cancel on %s sends cancelled', async (tier) => {
    await payTo(result(tier))
    await click(en.cancelPayment)
    expect(outcomes()).toEqual([['req-1', 'cancelled']])
    expect(heading().textContent).toBe(en.done_cancelled_title)
  })

  it.each(['hold', 'block'] as const)('report on %s sends cancelled, then reported', async (tier) => {
    await payTo(result(tier))
    await click(en.reportPayee)
    expect(outcomes()).toEqual([['req-1', 'cancelled'], ['req-1', 'reported']])
    expect(heading().textContent).toBe(en.done_reported_title)
  })

  it.each([
    ['not_found', en.done_expired_title], ['conflict', en.done_conflict_title], ['already_recorded', en.done_success_title],
  ] as const)('handles %s calmly', async (answer, title) => {
    mocked.sendFeedback.mockResolvedValue(answer)
    await payTo(result('allow', []))
    await click(en.confirmPayment)
    expect(heading().textContent).toBe(title)
    expect(document.body.textContent).not.toMatch(/404|409|not_found|already_recorded/)
  })

  it('does not claim a cancellation when the report meets a conflict', async () => {
    mocked.sendFeedback.mockResolvedValueOnce('conflict').mockResolvedValueOnce('ok')
    await payTo(result('hold'))
    await click(en.reportPayee)
    expect(outcomes()).toHaveLength(2)
    expect(heading().textContent).toBe(en.done_conflict_title)
  })

  it('retries a report from the start after the service drops midway', async () => {
    mocked.sendFeedback.mockResolvedValueOnce('ok').mockRejectedValueOnce(unreachable())
      .mockResolvedValueOnce('already_recorded').mockResolvedValueOnce('ok')
    await payTo(result('hold'))
    await click(en.reportPayee)
    expect(heading().textContent).toBe(en.unreachableTitle)
    await click(en.retry)
    expect(outcomes().map((c) => c[1])).toEqual(['cancelled', 'reported', 'cancelled', 'reported'])
    expect(heading().textContent).toBe(en.done_reported_title)
  })
})

describe('service and language', () => {
  it('shows the retry screen when the API is unreachable, then recovers', async () => {
    mocked.fetchPersonas.mockRejectedValueOnce(unreachable())
    await act(async () => void render(<App />))
    expect(heading().textContent).toBe(en.unreachableTitle)
    await click(en.retry)
    expect(heading().textContent).toBe(en.personaTitle)
  })

  it('retries scoring with the same form', async () => {
    mocked.scorePayment.mockRejectedValueOnce(unreachable()).mockResolvedValueOnce(result('allow', []))
    await openPay()
    type(en.amount, '700')
    await click(en.payButton)
    expect(heading().textContent).toBe(en.unreachableTitle)
    await click(en.retry)
    expect(heading().textContent).toBe(en.pinTitle)
    expect(mocked.scorePayment.mock.calls[1][0].amount_inr).toBe(700)
  })

  it.each([['hi', hi], ['te', te]] as const)('switches to %s and asks the API for its reasons', async (lang, strings) => {
    mocked.scorePayment.mockResolvedValue(result('block'))
    await openPay()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: lang } })
    expect(heading().textContent).toBe(strings.payTitle)
    expect(document.documentElement.lang).toBe(lang)
    type(strings.amount, '700')
    await click(strings.payButton)
    expect(mocked.scorePayment.mock.calls[0][0].lang).toBe(lang)
    expect(heading().textContent).toBe(strings.blockTitle)
  })

  it('keeps the language after a page load, and ignores an unknown saved one', async () => {
    await openPay()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: 'hi' } })
    cleanup()
    await openPay()
    expect(heading().textContent).toBe(hi.payTitle)
    cleanup()
    localStorage.setItem('vigil-lang', 'xx')
    await openPay()
    expect(heading().textContent).toBe(en.payTitle)
  })

  it('changes the reasons too when the language changes on the hold screen', async () => {
    const reasons = [{ code: 'R01', text: 'As returned' }, { code: 'R99', text: 'Unknown code' }]
    await payTo({ ...result('hold'), reasons })
    const shown = () => within(screen.getAllByRole('list')[0]).getAllByRole('listitem').map((li) => li.textContent)
    const choose = (lang: string) => fireEvent.change(screen.getByRole('combobox'), { target: { value: lang } })
    await pass(20_000)
    choose('te')
    expect(shown()).toEqual(['మీరు ఈ వ్యక్తికి మొదటిసారి డబ్బు పంపుతున్నారు.', 'Unknown code'])
    expect(screen.getByTestId('countdown').textContent).toBe('40 సెకన్లు మిగిలాయి') // the wait does not restart
    choose('en')
    expect(shown()).toEqual(['As returned', 'Unknown code'])
  })
})

const HOLD: api.Hold = {
  request_id: 'req-1', timestamp: '2026-12-22T21:15:00+05:30', payer_id: 'payer_demo_1', payee_id: 'payee_new_1',
  amount_inr: 25000, risk: 0.82, tier: 'hold', reason_codes: ['R02', 'R01'], outcome: null, reported: false,
}
const DASHBOARD: api.Dashboard = {
  summary: {
    payments_scored: 120, tiers: { allow: 90, nudge: 15, hold: 12, block: 3 },
    cancelled: 9, continued: 80, reported: 2, avg_latency_ms: 38.5, p95_latency_ms: 71,
  },
  holds: [
    HOLD,
    { ...HOLD, request_id: 'req-2', payee_id: 'payee_mule_1', amount_inr: 2000, tier: 'block', reason_codes: [], outcome: 'cancelled', reported: true },
    { ...HOLD, request_id: 'req-3', payee_id: 'payee_mule_9', outcome: 'continued' },
  ],
  payees: [{ payee_id: 'payee_mule_1', reports_30d: 4, risk_band: 2, confirmed_scam: true }],
  labels: Object.fromEntries(PERSONA.payees.map((p) => [p.payee_id, p.label])),
}
const PULL_AND_NEW = 'This asks you to pay money, not receive it.You are paying this payee for the first time.'
const EMPTY: api.Dashboard = {
  summary: {
    payments_scored: 0, tiers: { allow: 0, nudge: 0, hold: 0, block: 0 },
    cancelled: 0, continued: 0, reported: 0, avg_latency_ms: 0, p95_latency_ms: 0,
  },
  holds: [], payees: [], labels: {},
}

describe('dashboard', () => {
  async function openDashboard() {
    window.history.replaceState(null, '', '/dashboard')
    await act(async () => void render(<App />))
  }
  const rowsOf = (name: string) =>
    within(screen.getByRole('table', { name })).getAllByRole('row').slice(1)
      .map((row) => within(row).getAllByRole('cell').map((cell) => cell.lastElementChild!.textContent))
  const figure = (name: string) =>
    screen.getAllByRole('term').find((term) => term.textContent === name)!.nextElementSibling!.textContent

  beforeEach(() => void mocked.fetchDashboard.mockResolvedValue(DASHBOARD))

  it('shows the summary, labelled as demo data', async () => {
    await openDashboard()
    expect(heading().textContent).toBe(en.dashTitle)
    expect(screen.getByText(en.dashDemo).textContent).toMatch(/^Demo data/)
    expect([en.dashScored, en.tier_allow, en.tier_nudge, en.tier_hold, en.tier_block].map(figure))
      .toEqual(['120', '90', '15', '12', '3'])
    expect([en.outcome_cancelled, en.outcome_continued, en.dashReported, en.dashAvgLatency, en.dashP95Latency].map(figure))
      .toEqual(['9', '80', '2', '38.5 ms', '71 ms'])
    expect(mocked.fetchPersonas).not.toHaveBeenCalled()
  })

  it('shows outcome and reported separately, in IST and rupees', async () => {
    await openDashboard()
    const rows = rowsOf(en.dashHolds)
    expect(rows[0][0]).toMatch(/^22 Dec 2026, 0?9:15.pm IST$/i)
    expect(rows.map((r) => r.slice(1))).toEqual([
      ['New contact', '₹25,000', en.tier_hold, PULL_AND_NEW, en.outcome_pending, 'No'],
      ['Quick Refund Desk', '₹2,000', en.tier_block, en.dashNone, en.outcome_cancelled, 'Yes'],
      [en.dashUnknownPayee, '₹25,000', en.tier_hold, PULL_AND_NEW, en.outcome_continued, 'No'],
    ])
    expect(rowsOf(en.dashFlagged)).toEqual([['Quick Refund Desk', '4', en.band_2, 'Yes']])
  })

  it.each([
    ['hi', 'आप कॉल पर हैं। ठग अक्सर लाइन पर रहकर भुगतान करवाते हैं।'],
    ['te', 'మీరు కాల్‌లో ఉన్నారు. మోసగాళ్లు తరచుగా లైన్‌లో ఉండి చెల్లింపు చేయిస్తారు.'],
  ])('shows reasons in %s, and an unknown code as it is', async (lang, text) => {
    mocked.fetchDashboard.mockResolvedValue({ ...DASHBOARD, holds: [{ ...HOLD, reason_codes: ['R05', 'R99'] }] })
    await openDashboard()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: lang } })
    const list = screen.getByText(text).closest('ul')!
    expect(within(list).getAllByRole('listitem')[1].textContent).toBe('R99')
  })

  it('never shows payee ids or internal kinds', async () => {
    await openDashboard()
    expect(document.body.innerHTML).not.toMatch(/mule|honest|payee_|payer_/i)
  })

  it('explains an empty dashboard', async () => {
    mocked.fetchDashboard.mockResolvedValue(EMPTY)
    await openDashboard()
    for (const text of [en.dashNoPayments, en.dashNoHolds, en.dashNoFlagged]) expect(screen.getByText(text)).toBeTruthy()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('waits for a sleeping service, then loads', async () => {
    let wake = () => {}
    mocked.fetchHealth.mockReturnValue(new Promise((resolve) => (wake = resolve)))
    let answer = (_: api.Dashboard) => {}
    mocked.fetchDashboard.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    await openDashboard()
    expect(heading().textContent).toBe(en.wakeTitle)
    expect(mocked.fetchDashboard).not.toHaveBeenCalled()
    await act(async () => wake())
    expect(screen.getByRole('status').textContent).toBe(en.loading)
    await act(async () => answer(DASHBOARD))
    expect(heading().textContent).toBe(en.dashTitle)
  })

  it('shows the error screen and recovers on retry', async () => {
    mocked.fetchDashboard.mockRejectedValueOnce(unreachable())
    await openDashboard()
    expect(heading().textContent).toBe(en.unreachableTitle)
    await click(en.retry)
    expect(heading().textContent).toBe(en.dashTitle)
    expect(mocked.fetchHealth).toHaveBeenCalledTimes(2)
  })

  it('refreshes only on request, ignoring a second press while loading', async () => {
    await openDashboard()
    await pass(60_000)
    expect(mocked.fetchDashboard).toHaveBeenCalledTimes(1)
    let answer = (_: api.Dashboard) => {}
    mocked.fetchDashboard.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    await click(en.refresh)
    await click(en.refresh)
    expect(mocked.fetchDashboard).toHaveBeenCalledTimes(2)
    expect(rowsOf(en.dashHolds)).toHaveLength(3) // old rows stay visible while loading
    await act(async () => answer({ ...DASHBOARD, holds: [HOLD] }))
    expect(rowsOf(en.dashHolds)).toHaveLength(1)
  })

  it('has Hindi text', async () => {
    await openDashboard()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: 'hi' } })
    expect(heading().textContent).toBe(hi.dashTitle)
    expect(rowsOf(hi.dashHolds)[0]).toContain(hi.outcome_pending)
  })
})

describe('design system', () => {
  const path = () => screen.getByRole('img').getAttribute('aria-label')
  const wideScreen = () =>
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  it('starts light and remembers the dark theme', async () => {
    await openPay()
    expect(document.documentElement.dataset.theme).toBe('light')
    await click(en.themeDark)
    expect(document.documentElement.dataset.theme).toBe('dark')
    cleanup()
    await openPay()
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(button(en.themeLight)).toBeTruthy()
  })

  it('still switches theme when storage is blocked', async () => {
    const blocked = () => {
      throw new Error('blocked')
    }
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(blocked)
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(blocked)
    await openPay()
    await click(en.themeDark)
    expect(document.documentElement.dataset.theme).toBe('dark')
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: 'hi' } })
    expect(heading().textContent).toBe(hi.payTitle)
  })

  it('draws the money path from the form as it is filled in', async () => {
    await openPay()
    expect(path()).toBe('No amount yet from you to Fresh Basket Grocers. Started as: Pay. Not checked yet.')
    type(en.amount, '25000')
    fireEvent.click(screen.getByRole('radio', { name: 'New contact' }))
    fireEvent.click(screen.getByRole('radio', { name: en.type_link }))
    expect(path()).toBe('₹25,000 from you to New contact. Started as: Payment link. Not checked yet.')
  })

  it.each(['allow', 'nudge', 'hold', 'block'] as const)('reads the %s decision out as a sentence', async (tier) => {
    await payTo(result(tier))
    expect(path()).toBe(`₹700 from you to Fresh Basket Grocers. Started as: Pay. ${en[`pathSay_${tier}`]}`)
  })

  it.each([false, true])('shows an unknown tier as a hold and never as allowed (wide: %s)', async (wide) => {
    if (wide) wideScreen()
    await payTo({ ...result('hold'), tier: 'new-tier' as api.Tier, safe_action: 'new-action' as 'cancel' })
    expect(path()).toContain(en.pathSay_hold)
    expect(heading().textContent).toBe(en.holdTitle)
    expect(screen.queryAllByText('new-tier')).toHaveLength(wide ? 1 : 0)
  })

  it('says why a disabled button is disabled', async () => {
    const why = (name: string) => document.getElementById(button(name).getAttribute('aria-describedby')!)
    await payTo(result('hold'))
    await pass(1_000)
    expect(why(en.continueAnyway)!.textContent).toBe('Available in 59 seconds')
    await pass(59_000)
    expect(why(en.continueAnyway)).toBeNull()
    cleanup()
    await payTo(result('nudge'))
    expect(why(en.confirmPayment)!.textContent).toBe(en.confirmWhy)
  })

  it('shows on a wide screen exactly what was sent and returned', async () => {
    wideScreen()
    mocked.fetchHealth.mockResolvedValue('stub')
    mocked.scorePayment.mockResolvedValue(result('hold', ['Reason one']))
    await openPay()
    const panel = () => within(screen.getByRole('complementary', { name: en.sawTitle }))
    expect(panel().getByText(en.sawEmpty)).toBeTruthy()
    expect(panel().queryByText('stub')).toBeNull()
    type(en.amount, '700')
    await click(en.payButton)
    const facts = () =>
      Object.fromEntries(panel().getAllByRole('term').map((dt) => [dt.textContent, dt.nextElementSibling!.textContent]))
    expect(facts()).toEqual({
      [en.sawAmount]: '₹700', [en.sawType]: en.type_pay, [en.sawOnCall]: en.no, [en.sawMinutes]: '0',
      [en.sawTime]: expect.stringMatching(/IST$/), [en.sawRisk]: '0.500', [en.sawTier]: en.tier_hold,
      [en.sawHoldSeconds]: '60', [en.sawSafe]: en.safe_cancel, [en.sawLatency]: '5 ms', [en.sawScorer]: 'stub',
      R01: 'Reason one',
    })
    await click(en.cancelPayment)
    expect(facts()[en.sawAmount]).toBe('₹700')
    await click(en.anotherPayment)
    expect(panel().getByText(en.sawEmpty)).toBeTruthy()
  })

  it('keeps the same facts behind Why? on a narrow screen', async () => {
    await payTo(result('hold'))
    const why = screen.getByText(en.why).closest('details')!
    expect(why.textContent).toBe(en.why)
    why.open = true
    await act(async () => void fireEvent(why, new Event('toggle')))
    expect(within(why).getByText(en.sawUnknown)).toBeTruthy() // health gave no scorer name
    expect(within(why).getByText('R01')).toBeTruthy()
  })

  it.each([['Hindi', hi], ['Telugu', te]])('has every string in %s', (_, strings) => {
    expect(Object.keys(strings)).toEqual(Object.keys(en))
    expect(Object.values(strings).every(Boolean)).toBe(true)
  })
})

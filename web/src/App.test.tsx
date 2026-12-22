import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from './api'
import { App } from './App'
import en from './i18n/en.json'
import hi from './i18n/hi.json'

vi.mock('./api', async (original) => ({
  ...(await original<typeof api>()),
  fetchHealth: vi.fn(),
  fetchPersonas: vi.fn(),
  scorePayment: vi.fn(),
  sendFeedback: vi.fn(),
  resetDemo: vi.fn(),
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
  const BANNED = /mule|scam|fraud|report|risk|honest|suspicious|धोखा|ठग|शिकायत|जोखिम|ईमानदार|संदिग्ध/i

  it.each([['en', en], ['hi', hi]] as const)('shows no telling words on the Pay screen in %s', async (lang, strings) => {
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
    for (const text of [strings.checking, strings.resetDone]) expect(text).not.toMatch(BANNED)
  })
})

describe('waking the service', () => {
  const never = (timeout = 90_000) =>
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
    expect(screen.getByText('The demo server sleeps when idle. This can take up to a minute.')).toBeTruthy()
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
  ])('gives up after 90 seconds when the server %s', async (_, health) => {
    mocked.fetchHealth.mockImplementation(health)
    await start()
    await pass(89_000)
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
    await pass(90_000)
    await click(en.retry)
    expect(heading().textContent).toBe(en.wakeTitle)
    expect(screen.getByTestId('elapsed').textContent).toBe('0 seconds so far')
    await pass(89_000)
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
    await pass(90_000)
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

describe('service, language and dashboard', () => {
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

  it('switches to Hindi and asks the API for Hindi reasons', async () => {
    mocked.scorePayment.mockResolvedValue(result('block'))
    await openPay()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: 'hi' } })
    expect(heading().textContent).toBe(hi.payTitle)
    expect(document.documentElement.lang).toBe('hi')
    type(hi.amount, '700')
    await click(hi.payButton)
    expect(mocked.scorePayment.mock.calls[0][0].lang).toBe('hi')
    expect(heading().textContent).toBe(hi.blockTitle)
  })

  it('shows English for Telugu while its strings are empty', async () => {
    await openPay()
    fireEvent.change(screen.getByRole('combobox', { name: en.language }), { target: { value: 'te' } })
    expect(heading().textContent).toBe(en.payTitle)
    expect(document.documentElement.lang).toBe('en')
  })

  it('serves a marked placeholder at /dashboard', async () => {
    window.history.replaceState(null, '', '/dashboard')
    await act(async () => void render(<App />))
    expect(heading().textContent).toBe('Dashboard: coming from the next task')
    expect(screen.getByRole('combobox', { name: en.language })).toBeTruthy()
    expect(mocked.fetchPersonas).not.toHaveBeenCalled()
  })
})

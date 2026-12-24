import { useEffect, useState, type ReactNode } from 'react'
import * as api from './api'
import { LangContext, LANGUAGES, STRINGS, translate, type Key } from './i18n'
import { emptyForm, istTimestamp, parseAmount, parseMinutes, rupees, screenForTier, type Form } from './payment'
import { DashboardScreen } from './screens/DashboardScreen'
import { DoneScreen, UnreachableScreen, type Ending } from './screens/MessageScreen'
import { PayScreen } from './screens/PayScreen'
import { PersonaScreen } from './screens/PersonaScreen'
import { PinScreen } from './screens/PinScreen'
import { BlockScreen, HoldScreen } from './screens/StopScreen'
import { WakeScreen } from './screens/WakeScreen'
import { useKeepAlive, wakeService } from './wake'

type Step =
  | { at: 'persona' }
  | { at: 'pay' }
  | { at: 'result'; result: api.ScoreResponse; heldFor: boolean }
  | { at: 'done'; ending: Ending }

const ENDING_FOR: Partial<Record<api.FeedbackResult, Ending>> = { not_found: 'expired', conflict: 'conflict' }

export function App() {
  const [lang, setLang] = useState<api.Lang>('en')
  const isDashboard = window.location.pathname.replace(/\/+$/, '') === '/dashboard'

  useEffect(() => {
    // While Telugu is empty the page text is English, so screen readers must read it as English.
    document.documentElement.lang = STRINGS[lang].payTitle ? lang : 'en'
  }, [lang])

  return (
    <LangContext.Provider value={lang}>
      <header>
        <span className="label">{translate(lang, 'appName')}</span>
        <label>
          {translate(lang, 'language')}{' '}
          <select value={lang} onChange={(e) => setLang(e.target.value as api.Lang)}>
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code} lang={l.code}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
      </header>
      <main>{isDashboard ? <DashboardScreen /> : <PaymentFlow lang={lang} />}</main>
      <footer>{translate(lang, 'demoNote')}</footer>
    </LangContext.Provider>
  )
}

function PaymentFlow({ lang }: { lang: api.Lang }) {
  const t = (key: Key, vars?: Record<string, string>) => translate(lang, key, vars)
  const [personas, setPersonas] = useState<api.Persona[] | null>(null)
  const [persona, setPersona] = useState<api.Persona | null>(null)
  const [form, setForm] = useState<Form | null>(null)
  const [step, setStep] = useState<Step>({ at: 'persona' })
  const [busy, setBusy] = useState(false)
  const [waking, setWaking] = useState(true)
  const [notice, setNotice] = useState<Key | null>(null)
  const [retry, setRetry] = useState<(() => void) | null>(null)

  useKeepAlive(!waking && !retry)

  /**
   * Runs one API action. If the service is unreachable, Retry wakes it first and then repeats
   * the same action, so a cancellation or report is not lost.
   */
  async function run(action: () => Promise<void>, wakeFirst = false) {
    setBusy(true)
    setNotice(null)
    setRetry(null)
    setWaking(wakeFirst)
    try {
      if (wakeFirst) await wakeService()
      await action()
    } catch (error) {
      if (error instanceof api.ApiError && error.kind === 'rejected') {
        setNotice('rejected')
      } else {
        setRetry(() => () => void run(action, true))
      }
    } finally {
      setWaking(false)
      setBusy(false)
    }
  }

  const loadPersonas = async () => setPersonas(await api.fetchPersonas())
  useEffect(() => void run(loadPersonas, true), []) // once, on start

  function choose(next: api.Persona) {
    setPersona(next)
    setForm(emptyForm(next))
    setStep({ at: 'pay' })
  }

  async function pay() {
    const result = await api.scorePayment({
      payer_id: persona!.payer_id,
      payee_id: form!.payeeId,
      amount_inr: parseAmount(form!.amount)!,
      request_type: form!.requestType,
      timestamp: istTimestamp(),
      active_call: form!.onCall,
      call_minutes: form!.onCall ? parseMinutes(form!.callMinutes)! : 0,
      lang,
    })
    setStep({ at: 'result', result, heldFor: false })
  }

  /** Sends the outcomes in order. An unknown request ends the flow; repeats count as saved. */
  async function finish(requestId: string, outcomes: api.Outcome[], ending: Ending) {
    let problem: Ending | undefined
    for (const outcome of outcomes) {
      const answer = await api.sendFeedback(requestId, outcome)
      problem ??= ENDING_FOR[answer]
      if (answer === 'not_found') break
    }
    setStep({ at: 'done', ending: problem ?? ending })
  }

  async function reset() {
    await api.resetDemo()
    setForm(emptyForm(persona!))
    setNotice('resetDone')
  }

  function screen(): ReactNode {
    if (waking) return <WakeScreen />
    if (retry) return <UnreachableScreen onRetry={retry} />
    if (!personas) return <p role="status">{t('loading')}</p>
    if (step.at === 'done') return <DoneScreen ending={step.ending} onAgain={() => choose(persona!)} />
    if (step.at === 'persona' || !persona || !form) return <PersonaScreen personas={personas} onChoose={choose} />
    if (step.at === 'pay') {
      return (
        <PayScreen
          persona={persona}
          form={form}
          busy={busy}
          onChange={(next) => {
            setForm(next)
            setNotice(null)
          }}
          onPay={() => void run(pay)}
          onReset={() => void run(reset)}
          onChangePerson={() => {
            setNotice(null)
            setStep({ at: 'persona' })
          }}
        />
      )
    }

    const { result, heldFor } = step
    const id = result.request_id
    const payee = persona.payees.find((p) => p.payee_id === form.payeeId)?.label ?? form.payeeId
    const common = {
      summary: t('summary', { amount: rupees(parseAmount(form.amount) ?? 0), payee }),
      busy,
      onCancel: () => void run(() => finish(id, ['cancelled'], 'cancelled')),
    }
    const onReport = () => void run(() => finish(id, ['cancelled', 'reported'], 'reported'))
    const onConfirm = () => void run(() => finish(id, ['continued'], 'success'))
    const target = heldFor ? 'pin' : screenForTier(result.tier)
    if (target === 'block') return <BlockScreen {...common} result={result} onReport={onReport} />
    if (target === 'hold') {
      return (
        <HoldScreen
          {...common}
          result={result}
          onReport={onReport}
          onContinue={() => setStep({ at: 'result', result, heldFor: true })}
        />
      )
    }
    const nudge = target === 'pin-with-nudge' ? (result.reasons[0]?.text ?? t('nudgeFallback')) : undefined
    return <PinScreen {...common} nudge={nudge} onConfirm={onConfirm} />
  }

  return (
    <>
      <p role="status" className={notice ? 'notice' : 'visually-hidden'}>
        {notice ? t(notice) : busy && step.at === 'pay' ? t('checking') : ''}
      </p>
      {screen()}
    </>
  )
}

import { useRef, useState, type FormEvent } from 'react'
import type { Persona } from '../api'
import { useT } from '../i18n'
import { Icon } from '../Icons'
import { MoneyPath } from '../MoneyPath'
import { amountProblem, parseAmount, parseMinutes, REQUEST_TYPES, type Form } from '../payment'
import { DemoShortcuts } from './DemoShortcuts'
import { Heading } from './Heading'

interface Props {
  persona: Persona
  form: Form
  busy: boolean
  onChange: (form: Form) => void
  onPay: () => void
  onReset: () => void
  onChangePerson: () => void
}

export function PayScreen({ persona, form, busy, onChange, onPay, onReset, onChangePerson }: Props) {
  const t = useT()
  const [showErrors, setShowErrors] = useState(false)
  const amountRef = useRef<HTMLInputElement>(null)
  const minutesRef = useRef<HTMLInputElement>(null)
  const set = (change: Partial<Form>) => onChange({ ...form, ...change })
  const badAmount = amountProblem(form.amount)
  const badMinutes = form.onCall && parseMinutes(form.callMinutes) === null

  function submit(event: FormEvent) {
    event.preventDefault()
    setShowErrors(true)
    if (badAmount) amountRef.current?.focus()
    else if (badMinutes) minutesRef.current?.focus()
    else onPay()
  }

  return (
    <>
      <Heading>{t('payTitle')}</Heading>
      <div className="row">
        <span>
          {t('payingAs', { name: persona.name })}
          {busy && <span className="help"> {t('busyNote')}</span>}
        </span>
        <button className="compact" onClick={onChangePerson} disabled={busy}>
          <Icon name="arrow-left" />
          {t('changePerson')}
        </button>
      </div>

      <form onSubmit={submit} noValidate>
        <fieldset>
          <legend>{t('payee')}</legend>
          {persona.payees.map((p) => (
            <label className="choice" key={p.payee_id}>
              <input
                type="radio"
                name="payee"
                checked={form.payeeId === p.payee_id}
                onChange={() => set({ payeeId: p.payee_id })}
              />
              <span>{p.label}</span>
            </label>
          ))}
        </fieldset>

        <div className="field">
          <label htmlFor="amount">{t('amount')}</label>
          <div className="amount-box">
            <span aria-hidden="true">₹</span>
            <input
              id="amount"
              ref={amountRef}
              inputMode="decimal"
              autoComplete="off"
              value={form.amount}
              onChange={(e) => set({ amount: e.target.value })}
              aria-invalid={showErrors && badAmount !== null}
              aria-describedby="amount-error"
            />
          </div>
          <ErrorText id="amount-error" text={showErrors && badAmount ? t(badAmount) : ''} />
        </div>

        <fieldset>
          <legend>{t('requestType')}</legend>
          <div className="segments">
            {REQUEST_TYPES.map((type) => (
              <label key={type}>
                <input
                  type="radio"
                  name="request-type"
                  checked={form.requestType === type}
                  onChange={() => set({ requestType: type })}
                />
                <span>{t(`type_${type}`)}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="field call">
          <label className="choice">
            <input
              type="checkbox"
              role="switch"
              checked={form.onCall}
              onChange={(e) => set({ onCall: e.target.checked })}
              aria-describedby="call-help"
            />
            <span>{t('callSwitch')}</span>
          </label>
          <p id="call-help" className="help">
            <Icon name="info" /> {t('callHelp')}
          </p>
          {form.onCall && (
            <>
              <label htmlFor="minutes">{t('callMinutes')}</label>
              <input
                id="minutes"
                ref={minutesRef}
                inputMode="decimal"
                autoComplete="off"
                value={form.callMinutes}
                onChange={(e) => set({ callMinutes: e.target.value })}
                aria-invalid={showErrors && badMinutes}
                aria-describedby="minutes-error"
              />
              <ErrorText id="minutes-error" text={showErrors && badMinutes ? t('minutesError') : ''} />
            </>
          )}
        </div>

        <MoneyPath
          payee={persona.payees.find((p) => p.payee_id === form.payeeId)?.label ?? form.payeeId}
          amount={parseAmount(form.amount)}
          type={form.requestType}
          state={busy ? 'checking' : 'idle'}
        />
        <button className="primary" type="submit" disabled={busy}>
          {busy ? t('checking') : t('payButton')}
        </button>
        {busy && <p className="help">{t('busyNote')}</p>}
      </form>

      <DemoShortcuts persona={persona} busy={busy} onFill={onChange} onReset={onReset} />
    </>
  )
}

function ErrorText({ id, text }: { id: string; text: string }) {
  return (
    <p id={id} role="alert" className="error">
      {text && <Icon name="triangle-alert" />}
      {text}
    </p>
  )
}

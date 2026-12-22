import { useRef, useState, type FormEvent } from 'react'
import type { Persona } from '../api'
import { useT } from '../i18n'
import { parseAmount, parseMinutes, REQUEST_TYPES, type Form } from '../payment'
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
  const badAmount = parseAmount(form.amount) === null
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
        <span>{t('payingAs', { name: persona.name })}</span>
        <button className="link" onClick={onChangePerson} disabled={busy}>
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
              <span className="grow">{p.label}</span>
              <span className="tag">{p.kind}</span>
            </label>
          ))}
        </fieldset>

        <div className="field">
          <label htmlFor="amount">{t('amount')}</label>
          <input
            id="amount"
            ref={amountRef}
            inputMode="decimal"
            autoComplete="off"
            value={form.amount}
            onChange={(e) => set({ amount: e.target.value })}
            aria-invalid={showErrors && badAmount}
            aria-describedby="amount-error"
          />
          <p id="amount-error" role="alert" className="error">
            {showErrors && badAmount ? t('amountError') : ''}
          </p>
        </div>

        <fieldset>
          <legend>{t('requestType')}</legend>
          {REQUEST_TYPES.map((type) => (
            <label className="choice" key={type}>
              <input
                type="radio"
                name="request-type"
                checked={form.requestType === type}
                onChange={() => set({ requestType: type })}
              />
              <span>{t(`type_${type}`)}</span>
            </label>
          ))}
        </fieldset>

        <div className="field">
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
          <p id="call-help">{t('callHelp')}</p>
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
              <p id="minutes-error" role="alert" className="error">
                {showErrors && badMinutes ? t('minutesError') : ''}
              </p>
            </>
          )}
        </div>

        <button className="primary" type="submit" disabled={busy}>
          {busy ? t('checking') : t('payButton')}
        </button>
      </form>

      <DemoShortcuts persona={persona} busy={busy} onFill={onChange} onReset={onReset} />
    </>
  )
}

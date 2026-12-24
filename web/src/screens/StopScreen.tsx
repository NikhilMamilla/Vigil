import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import type { ScoreResponse } from '../api'
import { useT } from '../i18n'
import { Icon } from '../Icons'
import { Heading } from './Heading'

interface StopProps {
  result: ScoreResponse
  path: ReactNode
  busy: boolean
  onCancel: () => void
  onReport: () => void
}

/** With keyFirst, the top reason is the key box of the screen. */
function Reasons({ reasons, keyFirst = false }: Pick<ScoreResponse, 'reasons'> & { keyFirst?: boolean }) {
  const t = useT()
  if (!reasons.length) return null
  return (
    <section>
      <h2>{t('reasonsTitle')}</h2>
      <ol className={keyFirst ? 'ruled reasons key-first' : 'ruled reasons'}>
        {reasons.slice(0, 3).map((r) => (
          <li key={r.code}>{r.text}</li>
        ))}
      </ol>
    </section>
  )
}

/** Seconds left, measured against the clock so a background tab stays correct. */
function useCountdown(seconds: number): number {
  const [deadline] = useState(() => Date.now() + seconds * 1000)
  const [left, setLeft] = useState(seconds)
  useEffect(() => {
    const timer = setInterval(() => {
      const next = Math.max(0, Math.ceil((deadline - Date.now()) / 1000))
      setLeft(next)
      if (next === 0) clearInterval(timer)
    }, 250)
    return () => clearInterval(timer)
  }, [deadline])
  return left
}

export function HoldScreen({ result, path, busy, onCancel, onReport, onContinue }: StopProps & { onContinue: () => void }) {
  const t = useT()
  const left = useCountdown(result.hold_seconds)
  const spoken = Math.ceil(left / 10) * 10 // changes only every 10 seconds
  return (
    <>
      <div className="decision hold">
        <Icon name="clock" size={20} />
        <Heading>{t('holdTitle')}</Heading>
        <p>{t('holdText')}</p>
      </div>
      {path}
      <Reasons reasons={result.reasons} keyFirst />
      <div className="countdown" aria-hidden="true">
        <p data-testid="countdown">
          {left > 0
            ? t('secondsLeft', { n: left })
                .split(/(\d+)/)
                .map((part, i) => (i % 2 ? <span key={i} className="big-number">{part}</span> : part))
            : t('waitOver')}
        </p>
        <span
          className="countdown-line"
          style={{ '--left': result.hold_seconds ? left / result.hold_seconds : 0 } as CSSProperties}
        />
      </div>
      <p className="visually-hidden" aria-live="polite" data-testid="countdown-spoken">
        {left > 0 ? t('secondsLeft', { n: spoken }) : t('waitOver')}
      </p>
      <div className="stack">
        <button className="primary" disabled={busy} onClick={onCancel}>
          {t('cancelPayment')}
        </button>
        <button disabled={busy} onClick={onReport}>
          {t('reportPayee')}
        </button>
        <button disabled={busy || left > 0} onClick={onContinue} aria-describedby="continue-why">
          {t('continueAnyway')}
        </button>
        {(busy || left > 0) && (
          <p id="continue-why" className="help">
            {busy ? t('busyNote') : t('availableIn', { n: left })}
          </p>
        )}
      </div>
    </>
  )
}

/** There is deliberately no way to proceed from here. */
export function BlockScreen({ result, path, busy, onCancel, onReport }: StopProps) {
  const t = useT()
  return (
    <>
      <div className="decision block">
        <Icon name="octagon-alert" size={20} />
        <Heading>{t('blockTitle')}</Heading>
        <p>{t('blockText')}</p>
      </div>
      {path}
      <Reasons reasons={result.reasons} />
      <p className="key-box reason">{t('callBank')}</p>
      <div className="stack">
        <button className="primary" disabled={busy} onClick={onCancel}>
          {t('cancelPayment')}
        </button>
        <button disabled={busy} onClick={onReport}>
          {t('reportPayee')}
        </button>
        {busy && <p className="help">{t('busyNote')}</p>}
      </div>
    </>
  )
}

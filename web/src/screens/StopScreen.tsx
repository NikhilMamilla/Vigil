import { useEffect, useState } from 'react'
import type { ScoreResponse } from '../api'
import { useT } from '../i18n'
import { Heading } from './Heading'

interface StopProps {
  result: ScoreResponse
  summary: string
  busy: boolean
  onCancel: () => void
  onReport: () => void
}

function Reasons({ reasons }: Pick<ScoreResponse, 'reasons'>) {
  const t = useT()
  if (!reasons.length) return null
  return (
    <section>
      <h2>{t('reasonsTitle')}</h2>
      <ul className="reasons plain">
        {reasons.slice(0, 3).map((r) => (
          <li key={r.code}>{r.text}</li>
        ))}
      </ul>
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

export function HoldScreen({ result, summary, busy, onCancel, onReport, onContinue }: StopProps & { onContinue: () => void }) {
  const t = useT()
  const left = useCountdown(result.hold_seconds)
  const spoken = Math.ceil(left / 10) * 10 // changes only every 10 seconds
  return (
    <>
      <p className="tier">{t('tier_hold')}</p>
      <Heading>{t('holdTitle')}</Heading>
      <p>{summary}</p>
      <Reasons reasons={result.reasons} />
      <p className="countdown" aria-hidden="true" data-testid="countdown">
        {left > 0 ? t('secondsLeft', { n: left }) : t('waitOver')}
      </p>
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
        <button disabled={busy || left > 0} onClick={onContinue}>
          {t('continueAnyway')}
        </button>
      </div>
    </>
  )
}

/** There is deliberately no way to proceed from here. */
export function BlockScreen({ result, summary, busy, onCancel, onReport }: StopProps) {
  const t = useT()
  return (
    <>
      <p className="tier">{t('tier_block')}</p>
      <Heading>{t('blockTitle')}</Heading>
      <p>{summary}</p>
      <Reasons reasons={result.reasons} />
      <p className="advice">{t('callBank')}</p>
      <div className="stack">
        <button className="primary" disabled={busy} onClick={onCancel}>
          {t('cancelPayment')}
        </button>
        <button disabled={busy} onClick={onReport}>
          {t('reportPayee')}
        </button>
      </div>
    </>
  )
}

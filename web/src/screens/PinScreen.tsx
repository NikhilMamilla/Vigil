import { useEffect, useRef, useState } from 'react'
import { useT } from '../i18n'
import { Heading } from './Heading'

interface Props {
  summary: string
  /** The nudge reason. Confirm stays disabled until the person chooses Continue. */
  nudge?: string
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
}

/** A simulated PIN step. It must never contain an input for a PIN or password. */
export function PinScreen({ summary, nudge, busy, onConfirm, onCancel }: Props) {
  const t = useT()
  const [waiting, setWaiting] = useState(nudge !== undefined)
  const banner = useRef<HTMLElement>(null)
  // The reason comes first, so a screen reader hears it before the confirm step.
  useEffect(() => banner.current?.focus(), [])
  return (
    <>
      {nudge !== undefined && (
        <section className="banner" ref={banner} tabIndex={-1} aria-label={t('tier_nudge')}>
          <p>
            <strong>{nudge}</strong>
          </p>
          {waiting && (
            <div className="row">
              <button onClick={() => setWaiting(false)}>{t('continue')}</button>
              <button disabled={busy} onClick={onCancel}>
                {t('cancelPayment')}
              </button>
            </div>
          )}
        </section>
      )}
      <Heading focus={nudge === undefined}>{t('pinTitle')}</Heading>
      <p className="amount">{summary}</p>
      <p>{t('pinNote')}</p>
      <div className="stack">
        <button className="primary" disabled={busy || waiting} onClick={onConfirm}>
          {t('confirmPayment')}
        </button>
        {!waiting && (
          <button disabled={busy} onClick={onCancel}>
            {t('cancelPayment')}
          </button>
        )}
      </div>
    </>
  )
}

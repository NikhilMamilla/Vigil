import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useT } from '../i18n'
import { Heading } from './Heading'

interface Props {
  path: ReactNode
  summary: string
  /** The nudge reason. Confirm stays disabled until the person chooses Continue. */
  nudge?: string
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
}

/** A simulated PIN step. It must never contain an input for a PIN or password. */
export function PinScreen({ path, summary, nudge, busy, onConfirm, onCancel }: Props) {
  const t = useT()
  const [waiting, setWaiting] = useState(nudge !== undefined)
  const banner = useRef<HTMLElement>(null)
  // The reason comes first, so a screen reader hears it before the confirm step.
  useEffect(() => banner.current?.focus(), [])
  return (
    <>
      {path}
      {nudge !== undefined && (
        <section className="nudge" ref={banner} tabIndex={-1} aria-label={t('tier_nudge')}>
          <p className="key-box reason">{nudge}</p>
          {waiting && (
            <div className="pair">
              <button className="primary" onClick={() => setWaiting(false)}>
                {t('continue')}
              </button>
              <button disabled={busy} onClick={onCancel}>
                {t('cancelPayment')}
              </button>
            </div>
          )}
        </section>
      )}
      <Heading focus={nudge === undefined}>{t('pinTitle')}</Heading>
      <p className="key-figure">{summary}</p>
      <p>{t('pinNote')}</p>
      <div className="stack">
        <button
          className={waiting ? undefined : 'primary'}
          disabled={busy || waiting}
          onClick={onConfirm}
          aria-describedby="confirm-why"
        >
          {t('confirmPayment')}
        </button>
        {(waiting || busy) && (
          <p id="confirm-why" className="help">
            {t(waiting ? 'confirmWhy' : 'busyNote')}
          </p>
        )}
        {!waiting && (
          <button disabled={busy} onClick={onCancel}>
            {t('cancelPayment')}
          </button>
        )}
      </div>
    </>
  )
}

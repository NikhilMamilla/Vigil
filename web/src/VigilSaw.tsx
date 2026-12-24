import { useEffect, useState, type ReactNode } from 'react'
import type { ScoreRequest, ScoreResponse } from './api'
import { TierBadge } from './Badge'
import { useT, type Key } from './i18n'
import { Icon } from './Icons'
import { istTime, rupees } from './payment'

export interface Seen {
  request: ScoreRequest
  result: ScoreResponse
}
interface Props {
  seen: Seen
  /** From /v1/health. The field is optional in the contract. */
  scorer?: string
}

const SAFE: Record<ScoreResponse['safe_action'], Key> = {
  proceed: 'safe_proceed',
  cancel: 'safe_cancel',
  call_bank: 'safe_call_bank',
}
const WIDE = '(min-width: 1000px)'

/** True when there is room for the panel beside the payment. */
export function useWide(): boolean {
  const [wide, setWide] = useState(() => Boolean(window.matchMedia?.(WIDE).matches))
  useEffect(() => {
    const query = window.matchMedia?.(WIDE)
    if (!query) return
    const update = () => setWide(query.matches)
    update()
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  return wide
}

/** Only what was sent to the API and what it returned. Nothing here is worked out by the app. */
function Facts({ seen: { request, result }, scorer }: Props) {
  const t = useT()
  return (
    <>
      <div className="facts">
        <section>
          <h3 className="mono-label">{t('sawSent')}</h3>
          <dl>
            <Fact name={t('sawAmount')}>{rupees(request.amount_inr)}</Fact>
            <Fact name={t('sawType')}>{t(`type_${request.request_type}`)}</Fact>
            <Fact name={t('sawOnCall')}>{t(request.active_call ? 'yes' : 'no')}</Fact>
            <Fact name={t('sawMinutes')}>{request.call_minutes}</Fact>
            <Fact name={t('sawTime')}>{istTime(request.timestamp)}</Fact>
          </dl>
        </section>
        <section>
          <h3 className="mono-label">{t('sawAnswer')}</h3>
          <dl>
            <Fact name={t('sawRisk')}>{result.risk.toFixed(3)}</Fact>
            <Fact name={t('sawTier')}>
              <TierBadge tier={result.tier} />
            </Fact>
            <Fact name={t('sawHoldSeconds')}>{result.hold_seconds}</Fact>
            <Fact name={t('sawSafe')}>{result.safe_action in SAFE ? t(SAFE[result.safe_action]) : result.safe_action}</Fact>
            <Fact name={t('sawLatency')}>{result.latency_ms} ms</Fact>
            <Fact name={t('sawScorer')}>{scorer ?? t('sawUnknown')}</Fact>
          </dl>
        </section>
      </div>
      <section>
        <h3 className="mono-label">{t('sawReasons')}</h3>
        {result.reasons.length === 0 ? (
          <p>{t('sawNoReasons')}</p>
        ) : (
          <dl className="codes">
            {result.reasons.map((r) => (
              <div key={r.code}>
                <dt>{r.code}</dt>
                <dd>{r.text}</dd>
              </div>
            ))}
          </dl>
        )}
      </section>
    </>
  )
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}

export function SawPanel({ seen, scorer }: { seen: Seen | null; scorer?: string }) {
  const t = useT()
  return (
    <aside className="saw" aria-labelledby="saw-title">
      <h2 id="saw-title">{t('sawTitle')}</h2>
      {seen ? <Facts seen={seen} scorer={scorer} /> : <p>{t('sawEmpty')}</p>}
    </aside>
  )
}

/** The same facts on a narrow screen. They are added only while open, so a closed one stays silent. */
export function WhyDisclosure(props: Props) {
  const t = useT()
  const [open, setOpen] = useState(false)
  return (
    <details className="why" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>
        {t('why')}
        <Icon name="chevron-down" size={20} />
      </summary>
      {open && (
        <div className="saw">
          <h2>{t('sawTitle')}</h2>
          <Facts {...props} />
        </div>
      )}
    </details>
  )
}

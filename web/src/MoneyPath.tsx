import type { RequestType } from './api'
import { useT, type Key } from './i18n'
import { Icon, type IconName } from './Icons'
import { rupees } from './payment'

/** released: the wait on a hold has ended and the person chose to continue. */
export type PathState = 'idle' | 'checking' | 'allow' | 'nudge' | 'hold' | 'released' | 'block'

const WORD: Record<PathState, Key> = {
  idle: 'path_idle',
  checking: 'checking',
  allow: 'tier_allow',
  nudge: 'tier_nudge',
  hold: 'tier_hold',
  released: 'path_released',
  block: 'path_block',
}
const ICON: Partial<Record<PathState, IconName>> = {
  checking: 'loader',
  allow: 'check',
  nudge: 'triangle-alert',
  hold: 'clock',
  released: 'clock',
  block: 'octagon-alert',
}

interface Props {
  payee: string
  amount: number | null
  type: RequestType
  state: PathState
}

/** The payment drawn as a line from the payer to the payee. It is read out as one sentence. */
export function MoneyPath({ payee, amount, type, state }: Props) {
  const t = useT()
  const icon = ICON[state]
  const money = amount === null ? t('pathNoAmount') : rupees(amount)
  const start = t(`type_${type}`)
  const label = t('pathSentence', { amount: money, payee, type: start, state: t(`pathSay_${state}`) })
  return (
    <div className={`path ${state}`} role="img" aria-label={label}>
      <p className="path-money">
        <span className="money">{money}</span>
        <span className="mono-label">{start}</span>
      </p>
      <div className="path-line">
        <span className="node" />
        <span className="line" />
        {state === 'hold' && <span className="bars" />}
        {state === 'block' && <span className="cut" />}
        {(state === 'nudge' || state === 'allow') && icon && <Icon name={icon} size={20} />}
        {state !== 'hold' && state !== 'allow' && <span className="line" />}
        <span className="node end" />
      </div>
      <div className="path-ends">
        <span>{t('pathYou')}</span>
        <span className="path-state">
          {icon && state !== 'nudge' && state !== 'allow' && <Icon name={icon} />}
          {t(WORD[state])}
        </span>
        <span className="path-payee">{payee}</span>
      </div>
    </div>
  )
}

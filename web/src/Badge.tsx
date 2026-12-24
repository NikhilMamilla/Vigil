import type { ReactNode } from 'react'
import type { Tier } from './api'
import { useT } from './i18n'
import { Icon, type IconName } from './Icons'

export type Tone = 'plain' | 'pass' | 'warn' | 'stop'

export function Badge({ icon, tone = 'plain', children }: { icon: IconName; tone?: Tone; children: ReactNode }) {
  return (
    <span className={`badge ${tone}`}>
      <Icon name={icon} />
      {children}
    </span>
  )
}

const TIER_LOOK: Record<Tier, { icon: IconName; tone: Tone }> = {
  allow: { icon: 'check', tone: 'pass' },
  nudge: { icon: 'triangle-alert', tone: 'plain' },
  hold: { icon: 'clock', tone: 'warn' },
  block: { icon: 'octagon-alert', tone: 'stop' },
}

/** A tier this app does not know is shown by its own name, looking like a hold. */
export function TierBadge({ tier }: { tier: Tier }) {
  const t = useT()
  if (!(tier in TIER_LOOK)) return <Badge {...TIER_LOOK.hold}>{tier}</Badge>
  return <Badge {...TIER_LOOK[tier]}>{t(`tier_${tier}`)}</Badge>
}

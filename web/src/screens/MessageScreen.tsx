import { useT } from '../i18n'
import { Icon, type IconName } from '../Icons'
import { Heading } from './Heading'

export type Ending = 'success' | 'cancelled' | 'reported' | 'expired' | 'conflict'

const ICON: Record<Ending, IconName> = {
  success: 'check',
  cancelled: 'x',
  reported: 'shield-check',
  expired: 'info',
  conflict: 'info',
}

export function DoneScreen({ ending, onAgain }: { ending: Ending; onAgain: () => void }) {
  const t = useT()
  return (
    <>
      <Heading>{t(`done_${ending}_title`)}</Heading>
      <p className="with-icon">
        <Icon name={ICON[ending]} size={20} />
        {t(`done_${ending}_text`)}
      </p>
      {ending === 'success' && <p className="help">{t('pinNote')}</p>}
      <button className="primary" onClick={onAgain}>
        {t('anotherPayment')}
      </button>
    </>
  )
}

export function UnreachableScreen({ onRetry }: { onRetry: () => void }) {
  const t = useT()
  return (
    <>
      <Heading>{t('unreachableTitle')}</Heading>
      <p>{t('unreachableText')}</p>
      <button className="primary" onClick={onRetry}>
        {t('retry')}
      </button>
    </>
  )
}

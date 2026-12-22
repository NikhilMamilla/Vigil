import { useT } from '../i18n'
import { Heading } from './Heading'

export type Ending = 'success' | 'cancelled' | 'reported' | 'expired' | 'conflict'

export function DoneScreen({ ending, onAgain }: { ending: Ending; onAgain: () => void }) {
  const t = useT()
  return (
    <>
      <Heading>{t(`done_${ending}_title`)}</Heading>
      <p>{t(`done_${ending}_text`)}</p>
      <button className="primary" onClick={onAgain}>
        {t('anotherPayment')}
      </button>
    </>
  )
}

export function UnreachableScreen({ busy, onRetry }: { busy: boolean; onRetry: () => void }) {
  const t = useT()
  return (
    <>
      <Heading>{t('unreachableTitle')}</Heading>
      <p>{t('unreachableText')}</p>
      <button className="primary" disabled={busy} onClick={onRetry}>
        {t('retry')}
      </button>
    </>
  )
}

export function DashboardPlaceholder() {
  const t = useT()
  return (
    <>
      <Heading focus={false}>{t('dashboardPlaceholder')}</Heading>
      <a href="/">{t('backToApp')}</a>
    </>
  )
}

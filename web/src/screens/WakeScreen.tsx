import { useEffect, useState } from 'react'
import { useT } from '../i18n'
import { Heading } from './Heading'

export function WakeScreen() {
  const t = useT()
  const [started] = useState(() => Date.now())
  const [elapsed, setElapsed] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 250)
    return () => clearInterval(timer)
  }, [started])
  const spoken = Math.floor(elapsed / 10) * 10 // changes only every 10 seconds
  return (
    <>
      <Heading>{t('wakeTitle')}</Heading>
      <p>{t('wakeText')}</p>
      <p className="key-figure" aria-hidden="true" data-testid="elapsed">
        {t('wakeElapsed', { n: elapsed })}
      </p>
      <p className="visually-hidden" aria-live="polite" data-testid="elapsed-spoken">
        {spoken > 0 ? t('wakeElapsed', { n: spoken }) : ''}
      </p>
    </>
  )
}

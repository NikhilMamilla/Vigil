import { useEffect, useRef } from 'react'
import { ApiError, fetchHealth, WAKE_TIMEOUT_MS } from './api'

const RETRY_DELAY_MS = 3000
const KEEP_ALIVE_MS = 10 * 60_000

/**
 * Waits for a sleeping API. A quick failure is tried again until WAKE_TIMEOUT_MS is used up.
 * Returns the scorer name, if the service reports it.
 */
export async function wakeService(): Promise<string | void> {
  const deadline = Date.now() + WAKE_TIMEOUT_MS
  for (;;) {
    try {
      return await fetchHealth(deadline - Date.now())
    } catch {
      const left = deadline - Date.now()
      if (left <= 0) throw new ApiError('unreachable')
      await new Promise((resolve) => setTimeout(resolve, Math.min(RETRY_DELAY_MS, left)))
      if (Date.now() >= deadline) throw new ApiError('unreachable')
    }
  }
}

/**
 * Stops the free server sleeping during a demo: one health call every 10 minutes while the tab
 * is visible. The time of the last call is kept, so switching tabs often does not postpone it.
 */
export function useKeepAlive(active: boolean) {
  const last = useRef(0)
  useEffect(() => {
    if (!active) return
    last.current = Date.now()
    const check = () => {
      if (document.visibilityState !== 'visible' || Date.now() - last.current < KEEP_ALIVE_MS) return
      last.current = Date.now()
      fetchHealth().catch(() => undefined) // a real action will show the problem
    }
    const timer = setInterval(check, 60_000)
    document.addEventListener('visibilitychange', check)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', check)
    }
  }, [active])
}

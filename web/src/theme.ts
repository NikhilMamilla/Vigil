import { useLayoutEffect, useState } from 'react'

export type Theme = 'light' | 'dark'
const STORE = 'vigil-theme'

// Storage can be blocked by the browser. The switch still works, it is just not remembered.
function saved(): Theme {
  try {
    return localStorage.getItem(STORE) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(saved)
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])
  function toggle() {
    const next = theme === 'light' ? 'dark' : 'light'
    setTheme(next)
    try {
      localStorage.setItem(STORE, next)
    } catch {
      // not remembered
    }
  }
  return { theme, toggle }
}

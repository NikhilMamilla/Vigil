import { useEffect, useRef, type ReactNode } from 'react'

/** The screen title. Takes focus when its screen opens, so the change is announced. */
export function Heading({ children, focus = true, className }: { children: ReactNode; focus?: boolean; className?: string }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (focus) ref.current?.focus()
  }, [focus])
  return (
    <h1 ref={ref} className={className} tabIndex={-1}>
      {children}
    </h1>
  )
}

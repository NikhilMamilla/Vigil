import type { Persona } from '../api'
import { useT } from '../i18n'
import { shortcutForm, SHORTCUTS, type Form } from '../payment'

interface Props {
  persona: Persona
  busy: boolean
  onFill: (form: Form) => void
  onReset: () => void
}

/** Demo tooling: fills the form, never submits it. */
export function DemoShortcuts({ persona, busy, onFill, onReset }: Props) {
  const t = useT()
  return (
    <details>
      <summary>{t('shortcutsTitle')}</summary>
      <p>{t('shortcutsHelp')}</p>
      <div className="stack">
        {SHORTCUTS.map((s) => (
          <button key={s} disabled={busy} onClick={() => onFill(shortcutForm(s, persona))}>
            {t(`shortcut_${s}`)}
          </button>
        ))}
        <button disabled={busy} onClick={onReset}>
          {t('resetDemo')}
        </button>
      </div>
    </details>
  )
}

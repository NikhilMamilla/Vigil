import type { Persona } from '../api'
import { Icon } from '../Icons'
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
      <summary>
        {t('shortcutsTitle')}
        <Icon name="chevron-down" size={20} />
      </summary>
      <p>{t('shortcutsHelp')}</p>
      <ol className="ruled contents">
        {SHORTCUTS.map((s) => (
          <li key={s}>
            <button disabled={busy} onClick={() => onFill(shortcutForm(s, persona))}>
              {t(`shortcut_${s}`)}
            </button>
          </li>
        ))}
      </ol>
      <button disabled={busy} onClick={onReset}>
        {t('resetDemo')}
      </button>
      {busy && <p className="help">{t('busyNote')}</p>}
      <h2>{t('shortcutsKinds')}</h2>
      <ul className="ruled kinds" data-testid="payee-kinds">
        {persona.payees.map((p) => (
          <li key={p.payee_id}>
            <span>{p.label}</span>
            <span className="mono-label">{p.kind}</span>
          </li>
        ))}
      </ul>
    </details>
  )
}

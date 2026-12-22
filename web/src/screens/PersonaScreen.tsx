import type { Persona } from '../api'
import { useT } from '../i18n'
import { Heading } from './Heading'

export function PersonaScreen({ personas, onChoose }: { personas: Persona[]; onChoose: (p: Persona) => void }) {
  const t = useT()
  return (
    <>
      <Heading focus={false}>{t('personaTitle')}</Heading>
      <p>{personas.length ? t('personaHelp') : t('personaEmpty')}</p>
      <ul className="stack plain">
        {personas.map((p) => (
          <li key={p.payer_id}>
            <button onClick={() => onChoose(p)}>{p.name}</button>
          </li>
        ))}
      </ul>
    </>
  )
}

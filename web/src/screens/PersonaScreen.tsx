import type { Persona } from '../api'
import { useT } from '../i18n'
import { Heading } from './Heading'

export function PersonaScreen({ personas, onChoose }: { personas: Persona[]; onChoose: (p: Persona) => void }) {
  const t = useT()
  return (
    <>
      <Heading>{t('personaTitle')}</Heading>
      <p>{personas.length ? t('personaHelp') : t('personaEmpty')}</p>
      <ol className="ruled contents">
        {personas.map((p) => (
          <li key={p.payer_id}>
            <button onClick={() => onChoose(p)}>{p.name}</button>
          </li>
        ))}
      </ol>
    </>
  )
}

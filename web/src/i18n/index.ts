// REVIEW NEEDED: a fluent reader must check the Hindi and Telugu strings before the demo.
// Telugu is still empty, so every Telugu key falls back to English.
import { createContext, useContext, useState } from 'react'
import type { Lang } from '../api'
import en from './en.json'
import hi from './hi.json'
import te from './te.json'

export type Key = keyof typeof en
type Vars = Record<string, string | number>

export const STRINGS: Record<Lang, Record<Key, string>> = { en, hi, te }

export const LANGUAGES: { code: Lang; name: string }[] = [
  { code: 'en', name: 'English' },
  { code: 'hi', name: 'हिन्दी' },
  { code: 'te', name: 'తెలుగు' },
]

export function translate(lang: Lang, key: Key, vars: Vars = {}): string {
  const text = STRINGS[lang][key] || en[key]
  return text.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? ''))
}

const STORE = 'vigil-lang'

// Like the theme: if the browser blocks storage, the choice works but is not remembered.
function saved(): Lang {
  try {
    return LANGUAGES.find((l) => l.code === localStorage.getItem(STORE))?.code ?? 'en'
  } catch {
    return 'en'
  }
}

export function useLang() {
  const [lang, setLang] = useState<Lang>(saved)
  function choose(next: Lang) {
    setLang(next)
    try {
      localStorage.setItem(STORE, next)
    } catch {
      // not remembered
    }
  }
  return [lang, choose] as const
}

export const LangContext = createContext<Lang>('en')

export function useT() {
  const lang = useContext(LangContext)
  return (key: Key, vars?: Vars) => translate(lang, key, vars)
}

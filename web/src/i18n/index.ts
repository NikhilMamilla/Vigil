// REVIEW NEEDED: a fluent reader must check the Hindi and Telugu strings before the demo.
// Telugu is still empty, so every Telugu key falls back to English.
import { createContext, useContext } from 'react'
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

export const LangContext = createContext<Lang>('en')

export function useT() {
  const lang = useContext(LangContext)
  return (key: Key, vars?: Vars) => translate(lang, key, vars)
}

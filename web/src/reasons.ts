import contract from '../../contracts/reason_codes.json'
import type { Lang, ScoreResponse } from './api'

const CODES = new Map(contract.codes.map((c) => [c.code, c]))

/** The contract's sentence for a code, or undefined for a code this build does not know. */
export function reasonText(code: string, lang: Lang): string | undefined {
  const entry = CODES.get(code)
  return entry && (entry[lang] || entry.en)
}

/** The API answers in the language of the request. This follows a language change made after that. */
export const inLanguage = (result: ScoreResponse, asked: Lang, lang: Lang): ScoreResponse =>
  asked === lang
    ? result
    : { ...result, reasons: result.reasons.map((r) => ({ ...r, text: reasonText(r.code, lang) ?? r.text })) }
